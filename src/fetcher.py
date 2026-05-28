"""Fetch tweets and threads from X.com.

Priority order:
  1. twscrape  — best quality + full thread, needs logged-in X account
  2. fxtwitter — public API (api.fxtwitter.com), no auth, great for single/threaded tweets
  3. yt-dlp    — last resort, video-only tweets
"""

import re
import json
import asyncio
import subprocess
import urllib.request
from datetime import datetime, timezone
from typing import Optional
from pathlib import Path
import config

try:
    from twscrape import API as TwAPI, gather
    from twscrape.models import Tweet as TwscrapeT
    TWSCRAPE_AVAILABLE = True
except ImportError:
    TWSCRAPE_AVAILABLE = False
    TwscrapeT = None


# ─── Data model ────────────────────────────────────────────────────────────────

class TweetData:
    def __init__(self, tweet_id: str, text: str, author_username: str,
                 author_display_name: str, created_at, media_urls: list,
                 tweet_url: str, lang: str = "en"):
        self.tweet_id = tweet_id
        self.text = text
        self.author_username = author_username
        self.author_display_name = author_display_name
        self.created_at = created_at
        self.media_urls = media_urls  # [{"url":..., "type":"photo"/"video"/"gif"}]
        self.tweet_url = tweet_url
        self.lang = lang

    def __repr__(self):
        return f"<TweetData id={self.tweet_id} @{self.author_username}>"


# ─── URL helpers ───────────────────────────────────────────────────────────────

def extract_tweet_id(url: str) -> Optional[str]:
    for pattern in [
        r'(?:twitter|x)\.com/\w+/status/(\d+)',
        r'(?:twitter|x)\.com/i/web/status/(\d+)',
    ]:
        m = re.search(pattern, url)
        if m:
            return m.group(1)
    return None


def extract_username(url: str) -> Optional[str]:
    excluded = {'home', 'explore', 'notifications', 'messages', 'i',
                'search', 'settings', 'compose', 'intent', 'share'}
    m = re.search(r'(?:twitter|x)\.com/([A-Za-z0-9_]+)(?:/.*)?$', url.rstrip('/'))
    if m and m.group(1).lower() not in excluded:
        return m.group(1)
    return None


# ─── fxtwitter (primary no-auth fallback) ─────────────────────────────────────

_FX_BASE = "https://api.fxtwitter.com/status/{tweet_id}"

def _http_get_json(url: str, timeout: int = 15) -> Optional[dict]:
    req = urllib.request.Request(url, headers={
        "User-Agent": "ThreadFamily/1.0 (bot)",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def _parse_fxtweet(tw: dict) -> Optional[TweetData]:
    """Convert a fxtwitter tweet dict → TweetData."""
    if not tw or not tw.get("id"):
        return None

    tweet_id = str(tw["id"])
    text = tw.get("text", "") or ""
    lang = tw.get("lang", "en") or "en"

    author = tw.get("author") or {}
    username = author.get("screen_name", "unknown")
    display_name = author.get("name", username)

    ts = tw.get("created_timestamp")
    created_at = (datetime.fromtimestamp(int(ts), tz=timezone.utc)
                  if ts else datetime.now(tz=timezone.utc))

    # media
    media_urls = []
    media_block = tw.get("media") or {}

    for photo in media_block.get("photos") or []:
        u = photo.get("url", "")
        if u:
            media_urls.append({"url": u, "type": "photo"})

    for video in media_block.get("videos") or []:
        # pick highest bitrate mp4
        formats = video.get("formats") or []
        mp4s = [f for f in formats if f.get("container") == "mp4" and f.get("bitrate")]
        if mp4s:
            best = max(mp4s, key=lambda f: f.get("bitrate", 0))
            media_urls.append({"url": best["url"], "type": "video"})
        elif video.get("url"):
            media_urls.append({"url": video["url"], "type": "video"})

    for gif in media_block.get("gifs") or []:
        if gif.get("url"):
            media_urls.append({"url": gif["url"], "type": "gif"})

    # fallback: use "all" list if photos/videos/gifs not present
    if not media_urls:
        for m in media_block.get("all") or []:
            mtype = m.get("type", "")
            if mtype == "photo":
                media_urls.append({"url": m.get("url", ""), "type": "photo"})
            elif mtype in ("video", "animated_gif"):
                formats = m.get("formats") or []
                mp4s = [f for f in formats if f.get("container") == "mp4" and f.get("bitrate")]
                if mp4s:
                    best = max(mp4s, key=lambda f: f.get("bitrate", 0))
                    media_urls.append({"url": best["url"], "type": "video" if mtype == "video" else "gif"})
                elif m.get("url"):
                    media_urls.append({"url": m["url"], "type": "video" if mtype == "video" else "gif"})

    canonical = f"https://x.com/{username}/status/{tweet_id}"
    return TweetData(
        tweet_id=tweet_id,
        text=text,
        author_username=username,
        author_display_name=display_name,
        created_at=created_at,
        media_urls=media_urls,
        tweet_url=canonical,
        lang=lang,
    )


def _fetch_fxtweet(tweet_id: str) -> Optional[TweetData]:
    """Fetch a single tweet via fxtwitter (no auth)."""
    data = _http_get_json(_FX_BASE.format(tweet_id=tweet_id))
    if not data or data.get("code") != 200:
        return None
    tw = data.get("tweet")
    return _parse_fxtweet(tw)


def _fetch_thread_fxtwitter(tweet_id: str) -> list[TweetData]:
    """
    Fetch a tweet + follow the reply chain upward (for threads).
    Also attempts to find forward replies (thread continuation).
    Returns list sorted oldest-first.
    """
    root = _fetch_fxtweet(tweet_id)
    if not root:
        return []

    chain: list[TweetData] = [root]
    author = root.author_username

    # Walk upward: follow replying_to_status if same author
    data = _http_get_json(_FX_BASE.format(tweet_id=tweet_id))
    current_tw = (data or {}).get("tweet", {})
    visited: set[str] = {tweet_id}

    for _ in range(50):  # max 50 hops
        parent_id = str(current_tw.get("replying_to_status") or "")
        if not parent_id or parent_id in visited:
            break
        visited.add(parent_id)
        parent_data = _http_get_json(_FX_BASE.format(tweet_id=parent_id))
        if not parent_data or parent_data.get("code") != 200:
            break
        parent_tw = parent_data.get("tweet", {})
        parent_author = (parent_tw.get("author") or {}).get("screen_name", "")
        if parent_author.lower() != author.lower():
            break  # different author → not part of same thread
        td = _parse_fxtweet(parent_tw)
        if td:
            chain.append(td)
        current_tw = parent_tw

    # Sort oldest → newest
    chain.sort(key=lambda x: x.created_at)
    return chain


# ─── yt-dlp (tertiary fallback, video tweets only) ────────────────────────────

def _fetch_ytdlp(url: str) -> Optional[TweetData]:
    try:
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-playlist", "--quiet", "--no-warnings", url],
            capture_output=True, text=True, timeout=30,
            encoding="utf-8", errors="replace"
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        data = json.loads(result.stdout.strip())
    except Exception:
        return None

    tweet_id = str(data.get("id", "") or extract_tweet_id(url) or "")
    if not tweet_id:
        return None

    username = (data.get("uploader_id") or "").lstrip("@") or "unknown"
    display_name = data.get("uploader") or username
    text = data.get("description") or data.get("title") or ""
    if text.startswith(f"{display_name}: "):
        text = text[len(f"{display_name}: "):]

    ts = data.get("timestamp")
    created_at = (datetime.fromtimestamp(ts, tz=timezone.utc)
                  if ts else datetime.now(tz=timezone.utc))

    media_urls = []
    for fmt in data.get("formats") or []:
        if fmt.get("vcodec") not in (None, "none") and fmt.get("ext") == "mp4":
            media_urls.append({"url": fmt.get("url", ""), "type": "video"})
            break
    for thumb in data.get("thumbnails") or []:
        if "pbs.twimg.com/media" in thumb.get("url", ""):
            media_urls.append({"url": thumb["url"], "type": "photo"})

    canonical = f"https://x.com/{username}/status/{tweet_id}"
    return TweetData(
        tweet_id=tweet_id, text=text,
        author_username=username, author_display_name=display_name,
        created_at=created_at, media_urls=media_urls,
        tweet_url=canonical, lang=data.get("language") or "en",
    )


# ─── twscrape helpers ─────────────────────────────────────────────────────────

def _get_api_db_path() -> str:
    p = config.BASE_DIR / "data" / "twscrape_accounts.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)


async def _has_active_accounts() -> bool:
    if not TWSCRAPE_AVAILABLE:
        return False
    try:
        api = TwAPI(pool=_get_api_db_path())
        accounts = await api.pool.get_all()
        return any(
            getattr(a, "active", False) or getattr(a, "logged_in", False)
            for a in accounts
        )
    except Exception:
        return False


async def _get_api() -> Optional["TwAPI"]:
    if not TWSCRAPE_AVAILABLE:
        return None
    return TwAPI(pool=_get_api_db_path())


def _twscrape_to_data(tweet: "TwscrapeT") -> TweetData:
    media_urls = []
    if hasattr(tweet, "media") and tweet.media:
        for m in tweet.media.photos or []:
            media_urls.append({"url": m.url, "type": "photo"})
        for m in tweet.media.videos or []:
            if m.variants:
                mp4s = [v for v in m.variants
                        if getattr(v, "contentType", "") == "video/mp4"]
                best = max(mp4s or m.variants,
                           key=lambda v: getattr(v, "bitrate", 0) or 0)
                media_urls.append({"url": best.url, "type": "video"})
        for m in tweet.media.animated or []:
            media_urls.append({"url": getattr(m, "videoUrl", ""), "type": "gif"})
    url = f"https://x.com/{tweet.user.username}/status/{tweet.id}"
    return TweetData(
        tweet_id=str(tweet.id),
        text=tweet.rawContent or getattr(tweet, "renderedContent", "") or "",
        author_username=tweet.user.username,
        author_display_name=tweet.user.displayName,
        created_at=tweet.date,
        media_urls=media_urls,
        tweet_url=url,
        lang=getattr(tweet, "lang", "en") or "en",
    )


# ─── Public API ───────────────────────────────────────────────────────────────

async def setup_account(username: str, password: str, email: str, email_password: str) -> bool:
    if not TWSCRAPE_AVAILABLE:
        return False
    try:
        api = TwAPI(pool=_get_api_db_path())
        await api.pool.add_account(username, password, email, email_password)
        await api.pool.login_all()
        return True
    except Exception as e:
        print(f"Account setup error: {e}")
        return False


async def fetch_tweet_and_thread(url: str) -> list[TweetData]:
    """
    Fetch tweet + full thread. Tries (in order):
      1. twscrape (if logged-in accounts exist)
      2. fxtwitter API (no auth, always available)
      3. yt-dlp (video tweets only)
    """
    tweet_id = extract_tweet_id(url)
    if not tweet_id:
        raise ValueError(f"올바른 X.com 링크가 아닙니다: {url}")

    # 1. twscrape
    if TWSCRAPE_AVAILABLE and await _has_active_accounts():
        try:
            result = await _twscrape_fetch(url, tweet_id)
            if result:
                return result
        except Exception as e:
            print(f"[twscrape] {e} — falling back to fxtwitter")

    # 2. fxtwitter (runs in thread pool since it's sync I/O)
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, _fetch_thread_fxtwitter, tweet_id)
    if result:
        return result

    # 3. yt-dlp
    ytdlp = await loop.run_in_executor(None, _fetch_ytdlp, url)
    if ytdlp:
        return [ytdlp]

    raise RuntimeError(
        "트윗을 가져올 수 없습니다.\n"
        "• 비공개 계정이거나 삭제된 트윗일 수 있습니다.\n"
        "• 링크가 올바른지 확인해주세요."
    )


async def _twscrape_fetch(url: str, tweet_id: str) -> list[TweetData]:
    api = await _get_api()
    if not api:
        return []
    tweet = await api.tweet_details(int(tweet_id))
    if not tweet:
        return []
    results = [_twscrape_to_data(tweet)]
    try:
        query = f"conversation_id:{tweet.conversationId} from:{tweet.user.username}"
        thread_tweets = await gather(api.search(query, limit=100))
        if thread_tweets:
            seen, all_data = set(), []
            for t in thread_tweets:
                if str(t.id) not in seen:
                    seen.add(str(t.id))
                    all_data.append(_twscrape_to_data(t))
            if all_data:
                return sorted(all_data, key=lambda x: x.created_at)
    except Exception:
        pass
    return results


async def fetch_user_new_tweets(username: str, since_id: Optional[str] = None,
                                limit: int = 10) -> list[TweetData]:
    """Fetch recent original tweets from a user (twscrape only)."""
    api = await _get_api()
    if not api:
        return []
    try:
        user = await api.user_by_login(username)
        if not user:
            return []
        tweets = []
        async for tweet in api.user_tweets(user.id, limit=limit):
            if getattr(tweet, "retweetedTweet", None):
                continue
            if since_id and tweet.id <= int(since_id):
                break
            tweets.append(_twscrape_to_data(tweet))
        return sorted(tweets, key=lambda x: x.created_at)
    except Exception as e:
        print(f"Error fetching @{username}: {e}")
        return []


async def get_account_info(username: str) -> Optional[dict]:
    api = await _get_api()
    if not api:
        return None
    try:
        user = await api.user_by_login(username)
        if user:
            return {
                "username": user.username,
                "display_name": user.displayName,
                "followers": user.followersCount,
                "description": getattr(user, "rawDescription", ""),
            }
    except Exception:
        pass
    return None
