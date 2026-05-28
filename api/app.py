"""
Thread Family — FastAPI Backend
"""

import sys
import asyncio
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, AsyncGenerator

# ── path setup ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# ── FastAPI imports ─────────────────────────────────────────────────────────
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

# ── internal imports ────────────────────────────────────────────────────────
from src import storage
from src.fetcher import extract_tweet_id, extract_username, fetch_tweet_and_thread, setup_account
from src.reddit_fetcher import (
    is_reddit_url, fetch_reddit_post_async,
    extract_reddit_username, extract_reddit_subreddit,
)
from src.translator import translate_thread
from src.downloader import download_tweet_media, check_yt_dlp_available
from src.formatter import save_output
from src.monitor import check_all_accounts, start_scheduler, stop_scheduler, get_next_check_times
import config

# ── app ─────────────────────────────────────────────────────────────────────
app = FastAPI(title="Thread Family API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── WebSocket progress manager ───────────────────────────────────────────────
class ProgressManager:
    def __init__(self):
        self.connections: dict[str, WebSocket] = {}

    async def connect(self, session_id: str, ws: WebSocket):
        await ws.accept()
        self.connections[session_id] = ws

    def disconnect(self, session_id: str):
        self.connections.pop(session_id, None)

    async def send(self, session_id: str, data: dict):
        ws = self.connections.get(session_id)
        if ws:
            try:
                await ws.send_text(json.dumps(data, ensure_ascii=False))
            except Exception:
                self.disconnect(session_id)


progress = ProgressManager()


# ── Pydantic models ─────────────────────────────────────────────────────────
class TranslateRequest(BaseModel):
    url: str
    download_media: bool = True

class FollowRequest(BaseModel):
    url: str

class SetupRequest(BaseModel):
    username: str
    password: str
    email: str
    email_password: str

class SettingsUpdate(BaseModel):
    anthropic_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    ai_provider: Optional[str] = None
    ai_model: Optional[str] = None
    monitor_time_1: Optional[str] = None
    monitor_time_2: Optional[str] = None
    monitor_time_3: Optional[str] = None


# ── helpers ─────────────────────────────────────────────────────────────────
def _env_path() -> Path:
    return ROOT / ".env"

def _read_env() -> dict:
    env = {}
    p = _env_path()
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    return env

def _write_env(data: dict):
    lines = []
    p = _env_path()
    existing = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                k, _, v = stripped.partition("=")
                existing[k.strip()] = line
            else:
                lines.append(line)
    merged = {**existing}
    for k, v in data.items():
        merged[k] = f"{k}={v}"
    result = "\n".join(list(lines) + list(merged.values()))
    p.write_text(result, encoding="utf-8")


# ── health ───────────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    from src.fetcher import _has_active_accounts
    from src.translator import get_active_provider
    x_connected = await _has_active_accounts()
    ai = get_active_provider()
    return {
        "status": "ok",
        "ai_provider": ai.get("provider", "none"),
        "ai_model": ai.get("model", ""),
        "ai_ok": ai.get("ok", False),
        "api_key_set": ai.get("ok", False),   # keep backwards compat
        "yt_dlp": check_yt_dlp_available(),
        "x_connected": x_connected,
        "output_dir": str(config.OUTPUT_DIR),
        "download_dir": str(config.DOWNLOAD_DIR),
    }


# ── translate ─────────────────────────────────────────────────────────────────
@app.websocket("/ws/translate/{session_id}")
async def ws_translate(ws: WebSocket, session_id: str):
    await progress.connect(session_id, ws)
    try:
        raw = await ws.receive_text()
        payload = json.loads(raw)
        url = payload.get("url", "")
        download_media = payload.get("download_media", True)
        await _do_translate(session_id, url, download_media)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        await progress.send(session_id, {"status": "error", "message": str(e)})
    finally:
        progress.disconnect(session_id)


async def _do_translate(session_id: str, url: str, download_media: bool):
    send = lambda **kw: progress.send(session_id, kw)

    # ── Detect platform ────────────────────────────────────────────────────────
    reddit = is_reddit_url(url)
    platform = "reddit" if reddit else "x"

    if reddit:
        # ── Reddit flow ────────────────────────────────────────────────────────
        from src.reddit_fetcher import extract_reddit_post_id
        result = extract_reddit_post_id(url)
        if not result or not result[1]:
            await send(status="error", message="올바른 Reddit 링크가 아닙니다.\n예: https://reddit.com/r/sub/comments/abc123/...")
            return

        sub, post_id = result
        canonical_id = f"reddit_{post_id}"

        if storage.is_tweet_translated(canonical_id):
            await send(status="warning", message="이미 번역된 포스트입니다. 다시 번역합니다.")

        await send(status="fetching", message="Reddit 포스트 가져오는 중...", step=1, total=4)
        try:
            posts = await fetch_reddit_post_async(url)
        except Exception as e:
            await send(status="error", message=str(e))
            return

        if not posts:
            await send(status="error", message="포스트를 찾을 수 없습니다. 비공개 또는 삭제된 포스트일 수 있습니다.")
            return

        is_thread = len(posts) > 1
        await send(
            status="fetched",
            message=f"{'타래 ' + str(len(posts)) + '개' if is_thread else 'Reddit 포스트'} 로드 완료",
            author=posts[0].author_display_name,
            username=posts[0].author_username,
            tweet_count=len(posts),
            step=2, total=4
        )

        await send(status="translating", message="번역 중...", step=2, total=4)
        try:
            loop = asyncio.get_event_loop()
            translations = await loop.run_in_executor(
                None, lambda: translate_thread(posts, platform="reddit")
            )
        except Exception as e:
            await send(status="error", message=f"번역 실패: {e}")
            return

        # Download media
        media_paths = []
        if download_media and any(p.media_urls for p in posts):
            await send(status="downloading", message="미디어 다운로드 중...", step=3, total=4)
            for post in posts:
                if post.media_urls:
                    try:
                        paths = download_tweet_media(post.tweet_url, post.tweet_id, posts[0].author_username)
                        media_paths.extend(paths)
                    except Exception:
                        pass

        await send(status="saving", message="저장 중...", step=4, total=4)
        output_path = save_output(posts, translations, media_paths, source="manual")

        combined_original = "\n\n".join([p.text for p in posts])
        combined_translated = "\n\n".join(translations)
        storage.save_translation(
            tweet_id=canonical_id,
            author_username=posts[0].author_username,
            author_display_name=posts[0].author_display_name,
            original_text=combined_original,
            translated_text=combined_translated,
            tweet_url=posts[0].tweet_url,
            media_paths=media_paths,
            created_at=str(posts[0].created_at),
            source="manual",
        )

        thread_items = []
        for i, (p, tr) in enumerate(zip(posts, translations)):
            thread_items.append({
                "index": i + 1,
                "tweet_id": p.tweet_id,
                "original": p.text,
                "translated": tr,
                "tweet_url": p.tweet_url,
                "media_urls": p.media_urls,
            })

        await send(
            status="done",
            message="번역 완료!",
            data={
                "tweet_id": canonical_id,
                "author": posts[0].author_display_name,
                "username": posts[0].author_username,
                "is_thread": is_thread,
                "tweet_count": len(posts),
                "thread": thread_items,
                "media_paths": media_paths,
                "output_path": output_path,
                "tweet_url": posts[0].tweet_url,
                "platform": "reddit",
            }
        )
        return

    # ── X (Twitter) flow ───────────────────────────────────────────────────────
    tweet_id = extract_tweet_id(url)
    if not tweet_id:
        await send(status="error", message="올바른 X.com 또는 Reddit 링크가 아닙니다.")
        return

    # check duplicate
    if storage.is_tweet_translated(tweet_id):
        await send(status="warning", message="이미 번역된 트윗입니다. 다시 번역합니다.")

    # fetch
    from src.fetcher import _has_active_accounts
    has_accounts = await _has_active_accounts()
    await send(
        status="fetching",
        message="트윗 가져오는 중..." if has_accounts else "트윗 가져오는 중... (fxtwitter API 방식)",
        step=1, total=4
    )
    try:
        tweets = await fetch_tweet_and_thread(url)
    except Exception as e:
        await send(status="error", message=str(e))
        return

    if not tweets:
        await send(status="error", message="트윗을 찾을 수 없습니다. 링크를 다시 확인해주세요.")
        return

    is_thread = len(tweets) > 1
    await send(
        status="fetched",
        message=f"{'타래 ' + str(len(tweets)) + '개' if is_thread else '게시글'} 로드 완료",
        author=tweets[0].author_display_name,
        username=tweets[0].author_username,
        tweet_count=len(tweets),
        step=2, total=4
    )

    # translate
    await send(status="translating", message="번역 중...", step=2, total=4)
    try:
        loop = asyncio.get_event_loop()
        translations = await loop.run_in_executor(
            None, lambda: translate_thread(tweets, platform="x")
        )
    except Exception as e:
        await send(status="error", message=f"번역 실패: {e}")
        return

    # download media
    media_paths = []
    if download_media and any(t.media_urls for t in tweets):
        await send(status="downloading", message="미디어 다운로드 중...", step=3, total=4)
        for tweet in tweets:
            if tweet.media_urls:
                try:
                    paths = download_tweet_media(tweet.tweet_url, tweet.tweet_id, tweets[0].author_username)
                    media_paths.extend(paths)
                except Exception:
                    pass

    # save
    await send(status="saving", message="저장 중...", step=4, total=4)
    output_path = save_output(tweets, translations, media_paths)

    combined_original = "\n\n".join([t.text for t in tweets])
    combined_translated = "\n\n".join(translations)
    storage.save_translation(
        tweet_id=tweet_id,
        author_username=tweets[0].author_username,
        author_display_name=tweets[0].author_display_name,
        original_text=combined_original,
        translated_text=combined_translated,
        tweet_url=tweets[0].tweet_url,
        media_paths=media_paths,
        created_at=str(tweets[0].created_at),
    )

    # build result
    thread_items = []
    for i, (tw, tr) in enumerate(zip(tweets, translations)):
        thread_items.append({
            "index": i + 1,
            "tweet_id": tw.tweet_id,
            "original": tw.text,
            "translated": tr,
            "tweet_url": tw.tweet_url,
            "media_urls": tw.media_urls,
        })

    await send(
        status="done",
        message="번역 완료!",
        data={
            "tweet_id": tweet_id,
            "author": tweets[0].author_display_name,
            "username": tweets[0].author_username,
            "is_thread": is_thread,
            "tweet_count": len(tweets),
            "thread": thread_items,
            "media_paths": media_paths,
            "output_path": output_path,
            "tweet_url": tweets[0].tweet_url,
            "platform": "x",
        }
    )


# ── accounts ─────────────────────────────────────────────────────────────────
@app.get("/api/accounts")
async def list_accounts():
    return storage.get_monitored_accounts()


@app.post("/api/accounts")
async def add_account(req: FollowRequest):
    url = req.url.strip()

    # ── Reddit account/subreddit ───────────────────────────────────────────────
    if is_reddit_url(url):
        reddit_user = extract_reddit_username(url)
        reddit_sub = extract_reddit_subreddit(url)

        if reddit_user:
            handle = f"reddit:u/{reddit_user}"
            display_name = f"Reddit u/{reddit_user}"
        elif reddit_sub:
            handle = f"reddit:r/{reddit_sub}"
            display_name = f"Reddit r/{reddit_sub}"
        else:
            raise HTTPException(400, "올바른 Reddit URL이 아닙니다.\n예: https://reddit.com/user/username 또는 https://reddit.com/r/subreddit")

        ok = storage.add_monitored_account(handle, url, display_name)
        if not ok:
            raise HTTPException(409, f"{display_name}은 이미 팔로우 중입니다.")
        return {"ok": True, "username": handle, "display_name": display_name}

    # ── X account ─────────────────────────────────────────────────────────────
    username = extract_username(url)
    if not username:
        raise HTTPException(400, "올바른 X.com 또는 Reddit URL이 아닙니다.")

    display_name = username
    try:
        from src.fetcher import get_account_info
        info = await get_account_info(username)
        if info:
            display_name = info.get("display_name", username)
    except Exception:
        pass

    ok = storage.add_monitored_account(username, url, display_name)
    if not ok:
        raise HTTPException(409, f"@{username}은 이미 팔로우 중입니다.")
    return {"ok": True, "username": username, "display_name": display_name}


@app.delete("/api/accounts/{username}")
async def remove_account(username: str):
    ok = storage.remove_monitored_account(username)
    if not ok:
        raise HTTPException(404, f"@{username}을 찾을 수 없습니다.")
    return {"ok": True}


# ── monitor ───────────────────────────────────────────────────────────────────
@app.post("/api/check")
async def manual_check(background_tasks: BackgroundTasks):
    accounts = storage.get_monitored_accounts()
    if not accounts:
        return {"ok": True, "message": "팔로우 중인 계정이 없습니다.", "new_posts": 0}

    background_tasks.add_task(_run_check)
    return {"ok": True, "message": f"{len(accounts)}개 계정 확인 시작..."}


async def _run_check():
    await check_all_accounts()


@app.get("/api/monitor/status")
async def monitor_status():
    accounts = storage.get_monitored_accounts()
    next_times = get_next_check_times()
    return {
        "account_count": len(accounts),
        "schedule_times": config.MONITOR_TIMES,
        "next_runs": next_times,
        "scheduler_running": bool(next_times and len(next_times) > 0),
    }


# ── history ───────────────────────────────────────────────────────────────────
@app.get("/api/history")
async def get_history(limit: int = 50, offset: int = 0):
    all_items = storage.get_recent_translations(limit + offset)
    return all_items[offset:offset + limit]


@app.get("/api/history/{tweet_id}")
async def get_translation(tweet_id: str):
    all_items = storage.get_recent_translations(500)
    for item in all_items:
        if item.get("tweet_id") == tweet_id:
            return item
    raise HTTPException(404, "번역 기록을 찾을 수 없습니다.")


# ── settings ──────────────────────────────────────────────────────────────────
@app.get("/api/settings")
async def get_settings():
    from src.translator import get_active_provider
    env = _read_env()
    ai = get_active_provider()
    return {
        "anthropic_api_key_set": bool(env.get("ANTHROPIC_API_KEY", "").strip()),
        "gemini_key_set": bool(env.get("GEMINI_API_KEY", "").strip()),
        "openai_key_set": bool(env.get("OPENAI_API_KEY", "").strip()),
        "ai_provider": ai.get("provider", "none"),
        "ai_model": ai.get("model", ""),
        "x_username": env.get("X_USERNAME", ""),
        "x_email": env.get("X_EMAIL", ""),
        "monitor_time_1": env.get("MONITOR_TIME_1", "07:00"),
        "monitor_time_2": env.get("MONITOR_TIME_2", "15:00"),
        "monitor_time_3": env.get("MONITOR_TIME_3", "23:00"),
        "output_dir": str(config.OUTPUT_DIR),
        "download_dir": str(config.DOWNLOAD_DIR),
        "yt_dlp_available": check_yt_dlp_available(),
    }


@app.post("/api/settings")
async def update_settings(req: SettingsUpdate):
    updates = {}
    if req.anthropic_api_key:  updates["ANTHROPIC_API_KEY"] = req.anthropic_api_key
    if req.gemini_api_key:     updates["GEMINI_API_KEY"]    = req.gemini_api_key
    if req.openai_api_key:     updates["OPENAI_API_KEY"]    = req.openai_api_key
    if req.ai_provider:        updates["AI_PROVIDER"]       = req.ai_provider
    if req.ai_model:           updates["AI_MODEL"]          = req.ai_model
    if req.monitor_time_1:     updates["MONITOR_TIME_1"]    = req.monitor_time_1
    if req.monitor_time_2:     updates["MONITOR_TIME_2"]    = req.monitor_time_2
    if req.monitor_time_3:     updates["MONITOR_TIME_3"]    = req.monitor_time_3
    if updates:
        _write_env(updates)
    return {"ok": True, "updated": list(updates.keys())}


@app.post("/api/setup")
async def setup_x_account(req: SetupRequest):
    ok = await setup_account(req.username, req.password, req.email, req.email_password)
    if not ok:
        raise HTTPException(500, "X 계정 로그인 실패. 계정 정보를 확인하세요.")
    return {"ok": True, "username": req.username}


# ── static files (production build) ──────────────────────────────────────────
dist_dir = ROOT / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        index = dist_dir / "index.html"
        return FileResponse(str(index))


# ── startup ───────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def on_startup():
    # start scheduler in background
    try:
        start_scheduler()
    except Exception:
        pass
    print("[OK] Thread Family API server started")
    print("     API:  http://localhost:8000")
    print("     Docs: http://localhost:8000/docs")
