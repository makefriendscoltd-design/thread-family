"""Account monitoring scheduler - checks followed accounts 3x/day."""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    from apscheduler.triggers.cron import CronTrigger
    SCHEDULER_AVAILABLE = True
except ImportError:
    SCHEDULER_AVAILABLE = False

from src import storage
from src.fetcher import fetch_user_new_tweets, get_account_info
from src.reddit_fetcher import fetch_reddit_user_new_posts, fetch_subreddit_new_posts
from src.translator import translate_thread
from src.downloader import download_tweet_media
from src.formatter import save_output, format_markdown
import config

# Global scheduler instance
_scheduler: Optional["AsyncIOScheduler"] = None


async def check_account(username: str, last_tweet_id: Optional[str] = None) -> list[dict]:
    """
    Check a single account for new posts (X or Reddit).
    username can be:
      - "someuser"          → X.com user
      - "reddit:u/username" → Reddit user
      - "reddit:r/subreddit" → Reddit subreddit
    Returns list of processed post groups.
    """
    # ── Detect platform ────────────────────────────────────────────────────────
    is_reddit = username.startswith("reddit:")
    platform = "reddit" if is_reddit else "x"

    if is_reddit:
        reddit_target = username[len("reddit:"):]  # e.g. "u/elonmusk" or "r/worldnews"
        loop = asyncio.get_event_loop()
        if reddit_target.startswith("r/"):
            sub = reddit_target[2:]
            new_posts = await loop.run_in_executor(
                None, lambda: fetch_subreddit_new_posts(sub, since_id=last_tweet_id, limit=10)
            )
        else:
            ruser = reddit_target[2:] if reddit_target.startswith("u/") else reddit_target
            new_posts = await loop.run_in_executor(
                None, lambda: fetch_reddit_user_new_posts(ruser, since_id=last_tweet_id, limit=10)
            )
    else:
        new_posts = await fetch_user_new_tweets(username, since_id=last_tweet_id, limit=20)

    if not new_posts:
        return []

    results = []
    processed_ids = set()

    for post in new_posts:
        if post.tweet_id in processed_ids:
            continue

        # Skip already translated posts
        if storage.is_tweet_translated(post.tweet_id):
            processed_ids.add(post.tweet_id)
            continue

        posts_to_translate = [post]

        try:
            translations = translate_thread(posts_to_translate, platform=platform)

            # Download media if any
            media_paths = []
            for p in posts_to_translate:
                if p.media_urls:
                    paths = download_tweet_media(p.tweet_url, p.tweet_id, username)
                    media_paths.extend(paths)

            # Save to output
            output_path = save_output(posts_to_translate, translations, media_paths, source="monitor")

            # Save to DB
            combined_original = "\n\n".join([p.text for p in posts_to_translate])
            combined_translated = "\n\n".join(translations)

            storage.save_translation(
                tweet_id=post.tweet_id,
                author_username=post.author_username,
                author_display_name=post.author_display_name,
                original_text=combined_original,
                translated_text=combined_translated,
                tweet_url=post.tweet_url,
                media_paths=media_paths,
                created_at=str(post.created_at),
                source="monitor"
            )

            processed_ids.add(post.tweet_id)

            results.append({
                "tweet_id": post.tweet_id,
                "author": post.author_username,
                "translation": combined_translated,
                "output_path": output_path,
                "media_count": len(media_paths)
            })

        except Exception as e:
            print(f"Error processing post {post.tweet_id}: {e}")
            continue

    return results


async def check_all_accounts() -> dict:
    """Check all monitored accounts for new content."""
    accounts = storage.get_monitored_accounts()

    if not accounts:
        return {"checked": 0, "new_posts": 0, "accounts": []}

    total_new = 0
    account_results = []

    for account in accounts:
        username = account["username"]
        last_id = account.get("last_tweet_id")

        try:
            results = await check_account(username, last_id)

            if results:
                # Update last tweet ID
                latest_id = max(r["tweet_id"] for r in results)
                storage.update_account_last_tweet(username, latest_id)
                total_new += len(results)
                account_results.append({
                    "username": username,
                    "new_count": len(results),
                    "items": results
                })
            else:
                account_results.append({"username": username, "new_count": 0, "items": []})

        except Exception as e:
            account_results.append({"username": username, "error": str(e), "new_count": 0})

    # Send Windows notification if new content
    if total_new > 0:
        _send_notification(total_new, account_results)

    return {
        "checked": len(accounts),
        "new_posts": total_new,
        "timestamp": datetime.now().isoformat(),
        "accounts": account_results
    }


def _send_notification(count: int, results: list):
    """Send Windows desktop notification."""
    try:
        from plyer import notification
        account_names = ", ".join([f"@{r['username']}" for r in results if r.get('new_count', 0) > 0])
        notification.notify(
            title=f"Thread Family - 새 게시글 {count}개",
            message=f"{account_names}\n번역 완료! output 폴더를 확인하세요.",
            app_name="Thread Family",
            timeout=10
        )
    except Exception:
        pass


def start_scheduler():
    """Start the background scheduler."""
    global _scheduler

    if not SCHEDULER_AVAILABLE:
        print("APScheduler not installed. Run: pip install apscheduler")
        return False

    if _scheduler and _scheduler.running:
        return True

    _scheduler = AsyncIOScheduler()

    # Parse schedule times from config
    for time_str in config.MONITOR_TIMES:
        try:
            hour, minute = time_str.strip().split(":")
            _scheduler.add_job(
                _scheduled_check,
                CronTrigger(hour=int(hour), minute=int(minute)),
                id=f"monitor_{time_str.replace(':', '')}",
                replace_existing=True,
                misfire_grace_time=300
            )
        except Exception as e:
            print(f"Error adding schedule for {time_str}: {e}")

    _scheduler.start()
    return True


async def _scheduled_check():
    """Wrapper for the scheduled check."""
    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M')}] monitoring accounts...")
    results = await check_all_accounts()
    if results["new_posts"] > 0:
        print(f"[OK] {results['new_posts']} new posts translated!")
    else:
        print(f"[--] no new posts ({results['checked']} accounts checked)")


def stop_scheduler():
    """Stop the background scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown()
        _scheduler = None


def get_next_check_times() -> list[str]:
    """Get the next scheduled check times."""
    global _scheduler
    if not _scheduler or not _scheduler.running:
        return config.MONITOR_TIMES

    times = []
    for job in _scheduler.get_jobs():
        next_run = job.next_run_time
        if next_run:
            times.append(next_run.strftime("%Y-%m-%d %H:%M:%S"))
    return times
