"""Format translated content for output."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional
from src.fetcher import TweetData
import config


def format_output_filename(tweet_id: str, username: str, suffix: str = ".md") -> str:
    """Generate output filename."""
    date = datetime.now().strftime("%Y%m%d_%H%M")
    return f"{date}_{username}_{tweet_id}{suffix}"


def format_markdown(
    tweets: list[TweetData],
    translations: list[str],
    media_paths: list[str] = None,
    source: str = "manual"
) -> str:
    """Format translated content as markdown."""
    if not tweets or not translations:
        return ""

    first = tweets[0]
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = []
    lines.append(f"# 📌 @{first.author_username} 번역")
    lines.append(f"")
    lines.append(f"**작성자**: {first.author_display_name} (@{first.author_username})")
    lines.append(f"**원문 URL**: {first.tweet_url}")
    lines.append(f"**번역 일시**: {now}")
    lines.append(f"**게시글 수**: {len(tweets)}개{'  (타래)' if len(tweets) > 1 else ''}")
    lines.append(f"")
    lines.append("---")
    lines.append("")

    if len(tweets) == 1:
        # Single tweet
        lines.append("## 🇰🇷 번역")
        lines.append("")
        lines.append(translations[0] if translations else "")
        lines.append("")
        lines.append("## 🇺🇸 원문")
        lines.append("")
        lines.append(f"> {tweets[0].text}")
        lines.append("")
    else:
        # Thread
        lines.append("## 🇰🇷 번역 (타래)")
        lines.append("")
        for i, (tweet, trans) in enumerate(zip(tweets, translations), 1):
            lines.append(f"**[{i}/{len(tweets)}]**")
            lines.append("")
            lines.append(trans)
            lines.append("")

        lines.append("---")
        lines.append("")
        lines.append("## 🇺🇸 원문 (타래)")
        lines.append("")
        for i, tweet in enumerate(tweets, 1):
            lines.append(f"**[{i}/{len(tweets)}]** `{tweet.tweet_id}`")
            lines.append("")
            lines.append(f"> {tweet.text}")
            lines.append("")

    # Media section
    if media_paths:
        lines.append("---")
        lines.append("")
        lines.append("## 📎 다운로드된 미디어")
        lines.append("")
        for path in media_paths:
            p = Path(path)
            lines.append(f"- `{p.name}` — {path}")
        lines.append("")

    return "\n".join(lines)


def save_output(
    tweets: list[TweetData],
    translations: list[str],
    media_paths: list[str] = None,
    source: str = "manual"
) -> str:
    """Save formatted translation to output directory."""
    first = tweets[0]
    filename = format_output_filename(first.tweet_id, first.author_username)
    output_path = config.OUTPUT_DIR / filename

    content = format_markdown(tweets, translations, media_paths, source)
    output_path.write_text(content, encoding="utf-8")

    return str(output_path)


def format_console_output(
    tweets: list[TweetData],
    translations: list[str]
) -> str:
    """Format for Rich console display."""
    if not tweets or not translations:
        return ""

    lines = []

    if len(tweets) == 1:
        lines.append(translations[0])
    else:
        for i, (tweet, trans) in enumerate(zip(tweets, translations), 1):
            lines.append(f"[{i}/{len(tweets)}] {trans}")
            if i < len(tweets):
                lines.append("")

    return "\n".join(lines)
