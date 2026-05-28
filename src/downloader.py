"""Media downloader for X.com tweets using yt-dlp."""

import subprocess
import re
import json
from pathlib import Path
from datetime import datetime
from typing import Optional
import config


def _get_tweet_dir(tweet_id: str, username: str = "") -> Path:
    """Get the download directory for a tweet."""
    date_prefix = datetime.now().strftime("%Y%m%d")
    folder_name = f"{date_prefix}_{username}_{tweet_id}" if username else f"{date_prefix}_{tweet_id}"
    tweet_dir = config.DOWNLOAD_DIR / folder_name
    tweet_dir.mkdir(parents=True, exist_ok=True)
    return tweet_dir


def download_tweet_media(tweet_url: str, tweet_id: str, username: str = "") -> list[str]:
    """
    Download all media (images + video) from a tweet URL using yt-dlp.
    Returns list of downloaded file paths.
    """
    tweet_dir = _get_tweet_dir(tweet_id, username)
    output_template = str(tweet_dir / "%(title).50s_%(id)s.%(ext)s")

    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--write-thumbnail",
        "--write-info-json",
        "--no-overwrites",
        "-o", output_template,
        "--quiet",
        "--no-warnings",
        tweet_url
    ]

    downloaded = []

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        # Also try to download all photos explicitly
        photo_cmd = [
            "yt-dlp",
            "--no-playlist",
            "--write-all-thumbnails",
            "-o", output_template,
            "--quiet",
            "--no-warnings",
            tweet_url
        ]
        subprocess.run(photo_cmd, capture_output=True, text=True, timeout=60)

        # Collect all downloaded files
        if tweet_dir.exists():
            for f in tweet_dir.iterdir():
                if f.suffix.lower() in {'.mp4', '.jpg', '.jpeg', '.png', '.gif', '.webp', '.mkv', '.webm'}:
                    downloaded.append(str(f))

    except subprocess.TimeoutExpired:
        pass
    except FileNotFoundError:
        # yt-dlp not installed
        pass
    except Exception:
        pass

    return downloaded


def download_direct_image(url: str, save_dir: Path, filename: str) -> Optional[str]:
    """Download a single image directly."""
    import urllib.request
    try:
        save_path = save_dir / filename
        urllib.request.urlretrieve(url, str(save_path))
        return str(save_path)
    except Exception:
        return None


def get_tweet_media_info(tweet_url: str) -> dict:
    """
    Get media info from a tweet without downloading.
    Returns dict with media URLs, type, etc.
    """
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--dump-json",
        "--quiet",
        tweet_url
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception:
        pass

    return {}


def check_yt_dlp_available() -> bool:
    """Check if yt-dlp is installed."""
    try:
        result = subprocess.run(["yt-dlp", "--version"], capture_output=True, text=True, timeout=10)
        return result.returncode == 0
    except Exception:
        return False
