"""
Reddit post fetcher using the public Reddit JSON API.
No API key or authentication needed for public posts.
"""

import re
import json
import asyncio
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from typing import Optional
from src.fetcher import TweetData  # reuse as generic PostData

# ── URL patterns ──────────────────────────────────────────────────────────────

_POST_RE = re.compile(
    r'reddit\.com/r/([^/]+)/comments/([a-zA-Z0-9]+)',
    re.IGNORECASE
)
_USER_RE = re.compile(
    r'reddit\.com/u(?:ser)?/([^/?\s]+)',
    re.IGNORECASE
)
_SUB_RE = re.compile(
    r'reddit\.com/r/([^/?\s]+)/?$',
    re.IGNORECASE
)
_REDD_IT_RE = re.compile(r'redd\.it/([a-zA-Z0-9]+)', re.IGNORECASE)


def is_reddit_url(url: str) -> bool:
    return 'reddit.com' in url.lower() or 'redd.it' in url.lower()


def extract_reddit_post_id(url: str) -> Optional[tuple[str, str]]:
    """Returns (subreddit, post_id) or None."""
    # Handle redd.it shortlinks — they redirect, resolve via API
    m = _REDD_IT_RE.search(url)
    if m:
        return None, m.group(1)  # subreddit unknown but post_id known

    m = _POST_RE.search(url)
    if m:
        return m.group(1), m.group(2)
    return None


def extract_reddit_username(url: str) -> Optional[str]:
    m = _USER_RE.search(url)
    if m:
        return m.group(1)
    return None


def extract_reddit_subreddit(url: str) -> Optional[str]:
    """Extract subreddit name from a subreddit URL (not a post URL)."""
    m = _POST_RE.search(url)
    if m:
        return None  # this is a post URL, not subreddit
    m = _SUB_RE.search(url)
    if m:
        return m.group(1)
    return None


# ── HTTP helper ───────────────────────────────────────────────────────────────

def _http_get_json(url: str, timeout: int = 15):
    req = urllib.request.Request(url, headers={
        # Reddit requires a descriptive UA
        "User-Agent": "ThreadFamily/1.0 (automated translation bot; contact makefriends.co.ltd@gmail.com)",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


# ── Post parser ───────────────────────────────────────────────────────────────

def _parse_reddit_post(listing_data: dict, sub: str, post_id: str) -> Optional[TweetData]:
    """Parse first post from a listing response."""
    try:
        d = listing_data["data"]["children"][0]["data"]
    except (KeyError, IndexError, TypeError):
        return None

    title = (d.get("title") or "").strip()
    body = (d.get("selftext") or "").strip()

    # Skip deleted/removed posts
    if body in ("[deleted]", "[removed]"):
        body = ""

    full_text = f"{title}\n\n{body}".strip() if body else title
    if not full_text:
        return None

    author = d.get("author", "unknown")
    sub_name = d.get("subreddit") or sub or "unknown"
    created_utc = d.get("created_utc") or 0
    created_at = (datetime.fromtimestamp(int(created_utc), tz=timezone.utc)
                  if created_utc else datetime.now(tz=timezone.utc))

    # ── media ──
    media_urls = []

    # Reddit-hosted video
    media = d.get("media") or {}
    reddit_video = media.get("reddit_video") or {}
    if reddit_video.get("fallback_url"):
        media_urls.append({"url": reddit_video["fallback_url"], "type": "video"})

    # Gallery (multiple images)
    if d.get("is_gallery"):
        gallery_items = (d.get("gallery_data") or {}).get("items") or []
        media_meta = d.get("media_metadata") or {}
        for item in gallery_items[:6]:
            mid = item.get("media_id", "")
            if mid and mid in media_meta:
                s = (media_meta[mid].get("s") or {})
                img_url = s.get("u") or s.get("gif") or ""
                if img_url:
                    media_urls.append({
                        "url": img_url.replace("&amp;", "&"),
                        "type": "gif" if s.get("gif") else "photo"
                    })

    # Single image / link preview
    if not media_urls:
        url_val = d.get("url", "")
        if url_val and any(url_val.lower().endswith(ext)
                           for ext in (".jpg", ".jpeg", ".png", ".gif", ".webp")):
            media_urls.append({"url": url_val, "type": "photo"})
        else:
            # Try preview images
            preview = d.get("preview") or {}
            images = preview.get("images") or []
            if images:
                source = (images[0].get("source") or {})
                img_url = (source.get("url") or "").replace("&amp;", "&")
                if img_url:
                    media_urls.append({"url": img_url, "type": "photo"})

    # External link (non-image)
    link_url = d.get("url", "")
    is_self_post = d.get("is_self", False)
    is_image_link = any(link_url.lower().endswith(ext)
                        for ext in (".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4"))
    if link_url and not is_self_post and not is_image_link and "reddit.com" not in link_url:
        # Add the linked URL to text context
        full_text += f"\n\n링크: {link_url}"

    canonical = f"https://www.reddit.com/r/{sub_name}/comments/{post_id}/"
    return TweetData(
        tweet_id=f"reddit_{post_id}",
        text=full_text,
        author_username=author,
        author_display_name=f"u/{author}",
        created_at=created_at,
        media_urls=media_urls,
        tweet_url=canonical,
        lang="en",
    )


def _parse_reddit_comment(comment_data: dict, author: str) -> Optional[TweetData]:
    """Parse a single comment into TweetData (only OP's continuation comments)."""
    try:
        d = comment_data.get("data") or {}
        kind = comment_data.get("kind", "")
        if kind == "more":
            return None

        if d.get("author", "").lower() != author.lower():
            return None

        body = (d.get("body") or "").strip()
        if not body or body in ("[deleted]", "[removed]"):
            return None

        created_utc = d.get("created_utc") or 0
        created_at = (datetime.fromtimestamp(int(created_utc), tz=timezone.utc)
                      if created_utc else datetime.now(tz=timezone.utc))

        permalink = d.get("permalink", "")
        url = f"https://www.reddit.com{permalink}" if permalink else ""
        comment_id = d.get("id", "")

        return TweetData(
            tweet_id=f"reddit_c_{comment_id}",
            text=body,
            author_username=author,
            author_display_name=f"u/{author}",
            created_at=created_at,
            media_urls=[],
            tweet_url=url,
            lang="en",
        )
    except Exception:
        return None


# ── Public fetch functions ────────────────────────────────────────────────────

def fetch_reddit_post(url: str) -> list[TweetData]:
    """
    Fetch a Reddit post and OP's top-level follow-up comments.
    Returns list sorted oldest-first.
    """
    result = extract_reddit_post_id(url)
    if not result:
        return []

    sub, post_id = result
    if not post_id:
        return []

    # If sub is unknown (redd.it shortlink), we'll discover it from the response
    if sub:
        json_url = f"https://www.reddit.com/r/{sub}/comments/{post_id}.json?limit=100&sort=top"
    else:
        json_url = f"https://www.reddit.com/comments/{post_id}.json?limit=100&sort=top"

    data = _http_get_json(json_url)
    if not data or not isinstance(data, list) or len(data) < 1:
        return []

    # Discover actual subreddit from response
    try:
        discovered_sub = data[0]["data"]["children"][0]["data"].get("subreddit", sub or "unknown")
        actual_post_id = data[0]["data"]["children"][0]["data"].get("id", post_id)
    except (KeyError, IndexError, TypeError):
        discovered_sub = sub or "unknown"
        actual_post_id = post_id

    # Parse post
    post = _parse_reddit_post(data[0], discovered_sub, actual_post_id)
    if not post:
        return []

    results = [post]

    # Look for OP's follow-up comments in the comment section
    if len(data) > 1:
        try:
            comments = data[1]["data"]["children"] or []
            for c in comments[:30]:
                td = _parse_reddit_comment(c, post.author_username)
                if td:
                    results.append(td)
        except (KeyError, TypeError):
            pass

    return sorted(results, key=lambda x: x.created_at)


async def fetch_reddit_post_async(url: str) -> list[TweetData]:
    """Async wrapper for fetch_reddit_post."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, fetch_reddit_post, url)


# ── User / subreddit monitoring ───────────────────────────────────────────────

def fetch_reddit_user_new_posts(username: str, since_id: Optional[str] = None,
                                 limit: int = 10) -> list[TweetData]:
    """Fetch recent posts from a Reddit user."""
    url = f"https://www.reddit.com/user/{urllib.parse.quote(username)}/submitted.json?limit={limit}&sort=new"
    data = _http_get_json(url)
    if not data:
        return []

    results = []
    try:
        children = data["data"]["children"] or []
        for child in children:
            d = child.get("data") or {}
            pid = d.get("id", "")
            if not pid:
                continue

            # Check since_id
            if since_id:
                # Reddit IDs are base36, compare by created_utc instead
                since_clean = since_id.replace("reddit_", "")
                if pid == since_clean:
                    break

            sub = d.get("subreddit", "unknown")
            post = _parse_reddit_post({"data": {"children": [child]}}, sub, pid)
            if post:
                results.append(post)
    except (KeyError, TypeError):
        pass

    return sorted(results, key=lambda x: x.created_at)


def fetch_subreddit_new_posts(subreddit: str, since_id: Optional[str] = None,
                               limit: int = 10) -> list[TweetData]:
    """Fetch new posts from a subreddit."""
    url = f"https://www.reddit.com/r/{urllib.parse.quote(subreddit)}/new.json?limit={limit}"
    data = _http_get_json(url)
    if not data:
        return []

    results = []
    try:
        children = data["data"]["children"] or []
        for child in children:
            d = child.get("data") or {}
            pid = d.get("id", "")
            if not pid:
                continue

            if since_id:
                since_clean = since_id.replace("reddit_", "")
                if pid == since_clean:
                    break

            post = _parse_reddit_post({"data": {"children": [child]}}, subreddit, pid)
            if post:
                results.append(post)
    except (KeyError, TypeError):
        pass

    return sorted(results, key=lambda x: x.created_at)
