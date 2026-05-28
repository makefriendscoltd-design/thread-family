#!/usr/bin/env python3
"""
Thread Family - X.com 번역 + 모니터링 도구
"""

import asyncio
import sys
import os
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.markdown import Markdown
from rich import box
from rich.prompt import Confirm

console = Console()


def run_async(coro):
    """Run an async coroutine from sync context."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(coro)


@click.group()
@click.version_option("1.0.0", prog_name="Thread Family")
def cli():
    """Thread Family - X.com 한국어 번역 & 계정 모니터링 도구"""
    pass


# ─── TRANSLATE COMMAND ───────────────────────────────────────────────────────

@cli.command("translate")
@click.argument("url")
@click.option("--no-download", is_flag=True, help="미디어 다운로드 건너뛰기")
@click.option("--no-save", is_flag=True, help="파일 저장 건너뛰기")
def translate_cmd(url: str, no_download: bool, no_save: bool):
    """X.com 링크를 한국어로 번역합니다.

    예시: python main.py translate https://x.com/user/status/123
    """

    console.print(Panel.fit(
        f"[bold cyan]링크 분석 중...[/bold cyan]\n{url}",
        border_style="cyan"
    ))

    # Import here to avoid slow startup
    from src.fetcher import fetch_tweet_and_thread, extract_tweet_id
    from src.translator import translate_thread
    from src.downloader import download_tweet_media, check_yt_dlp_available
    from src.formatter import save_output, format_console_output
    from src import storage

    tweet_id = extract_tweet_id(url)
    if not tweet_id:
        console.print("[red]올바른 X.com 링크가 아닙니다.[/red]")
        console.print("예시: https://x.com/username/status/1234567890")
        return

    # Check if already translated
    if storage.is_tweet_translated(tweet_id):
        console.print("[yellow]이미 번역된 트윗입니다.[/yellow]")
        if not Confirm.ask("다시 번역하시겠습니까?"):
            return

    tweets = []

    # Fetch tweets
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        task = progress.add_task("게시글 불러오는 중...", total=None)
        try:
            tweets = run_async(fetch_tweet_and_thread(url))
        except Exception as e:
            console.print(f"[red]게시글 불러오기 실패: {e}[/red]")
            console.print("\n[yellow]twscrape 계정 설정이 필요할 수 있습니다:[/yellow]")
            console.print("  python main.py setup")
            return

    if not tweets:
        console.print("[red]게시글을 찾을 수 없습니다.[/red]")
        return

    is_thread = len(tweets) > 1
    console.print(f"\n[green]{'타래 ' + str(len(tweets)) + '개' if is_thread else '게시글'} 로드 완료[/green]")
    console.print(f"   작성자: [bold]{tweets[0].author_display_name}[/bold] (@{tweets[0].author_username})")

    # Translate
    translations = []
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        task = progress.add_task("한국어로 번역 중...", total=None)
        try:
            translations = translate_thread(tweets)
        except Exception as e:
            console.print(f"[red]번역 실패: {e}[/red]")
            if "ANTHROPIC_API_KEY" in str(e):
                console.print("[yellow].env 파일에 ANTHROPIC_API_KEY를 설정하세요.[/yellow]")
            return

    # Show translation result
    console.print()

    if is_thread:
        console.print(Panel.fit(
            f"[bold]번역 결과 (타래 {len(tweets)}개)[/bold]",
            border_style="green"
        ))
        for i, (tweet, trans) in enumerate(zip(tweets, translations), 1):
            console.print(f"\n[bold cyan][{i}/{len(tweets)}][/bold cyan]")
            console.print(Panel(trans, border_style="blue", padding=(1, 2)))
    else:
        console.print(Panel.fit(
            "[bold]번역 결과[/bold]",
            border_style="green"
        ))
        console.print(Panel(translations[0], border_style="blue", padding=(1, 2)))

    # Original text
    console.print("\n[dim]원문:[/dim]")
    for tweet in tweets[:3]:  # Show first 3 originals
        console.print(f"[dim]{tweet.text[:200]}{'...' if len(tweet.text) > 200 else ''}[/dim]")

    # Download media
    media_paths = []
    if not no_download:
        has_media = any(t.media_urls for t in tweets)
        if has_media:
            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
                task = progress.add_task("미디어 다운로드 중...", total=None)
                for tweet in tweets:
                    if tweet.media_urls:
                        paths = download_tweet_media(tweet.tweet_url, tweet.tweet_id, tweets[0].author_username)
                        media_paths.extend(paths)

            if media_paths:
                console.print(f"\n[green]미디어 {len(media_paths)}개 다운로드 완료[/green]")
                for p in media_paths:
                    console.print(f"  [dim]→ {p}[/dim]")
            else:
                if not check_yt_dlp_available():
                    console.print("\n[yellow]yt-dlp가 설치되지 않아 미디어를 다운로드할 수 없습니다.[/yellow]")
                    console.print("  설치: pip install yt-dlp")
        else:
            console.print("\n[dim]첨부 미디어 없음[/dim]")

    # Save to file
    if not no_save:
        output_path = save_output(tweets, translations, media_paths)

        # Save to DB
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
            created_at=str(tweets[0].created_at)
        )

        console.print(f"\n[green]저장 완료: [bold]{output_path}[/bold][/green]")

    console.print("\n[bold green]완료![/bold green]")


# ─── FOLLOW COMMANDS ─────────────────────────────────────────────────────────

@cli.command("follow")
@click.argument("url")
def follow_cmd(url: str):
    """X.com 계정을 팔로우 목록에 추가합니다.

    예시: python main.py follow https://x.com/username
    """

    from src.fetcher import extract_username
    from src import storage

    username = extract_username(url)
    if not username:
        console.print("[red]올바른 X.com 계정 URL이 아닙니다.[/red]")
        console.print("예시: https://x.com/username")
        return

    # Get account info
    display_name = username
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        task = progress.add_task("계정 정보 확인 중...", total=None)
        try:
            from src.fetcher import get_account_info
            info = run_async(get_account_info(username))
            if info:
                display_name = info.get("display_name", username)
        except Exception:
            pass

    success = storage.add_monitored_account(
        username=username,
        profile_url=url,
        display_name=display_name
    )

    if success:
        console.print(f"[green]@{username} ({display_name}) 팔로우 추가 완료![/green]")
        console.print(f"[dim]다음 모니터링 시각: {', '.join(import_config_times())}[/dim]")
    else:
        console.print(f"[yellow]@{username}은 이미 팔로우 목록에 있습니다.[/yellow]")


@cli.command("unfollow")
@click.argument("username")
def unfollow_cmd(username: str):
    """팔로우 목록에서 계정을 제거합니다.

    예시: python main.py unfollow elonmusk
    """

    from src import storage

    username = username.lstrip("@")
    success = storage.remove_monitored_account(username)

    if success:
        console.print(f"[green]@{username} 팔로우 해제 완료[/green]")
    else:
        console.print(f"[red]@{username}을 찾을 수 없습니다.[/red]")


@cli.command("list")
def list_cmd():
    """팔로우 중인 계정 목록을 표시합니다."""

    from src import storage

    accounts = storage.get_monitored_accounts()

    if not accounts:
        console.print("[yellow]팔로우 중인 계정이 없습니다.[/yellow]")
        console.print("추가하려면: [bold]python main.py follow https://x.com/username[/bold]")
        return

    table = Table(title="팔로우 계정 목록", box=box.ROUNDED, border_style="cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("계정", style="bold cyan")
    table.add_column("이름", style="white")
    table.add_column("마지막 확인", style="dim")
    table.add_column("마지막 트윗 ID", style="dim")

    for i, acc in enumerate(accounts, 1):
        last_checked = acc.get("last_checked_at", "")[:16] if acc.get("last_checked_at") else "확인 안함"
        last_tweet = acc.get("last_tweet_id", "없음") or "없음"
        table.add_row(
            str(i),
            f"@{acc['username']}",
            acc.get("display_name", ""),
            last_checked,
            last_tweet[:10] + "..." if len(last_tweet) > 10 else last_tweet
        )

    console.print(table)
    console.print(f"\n[dim]모니터링 시각: {', '.join(import_config_times())}[/dim]")


# ─── MONITORING COMMANDS ─────────────────────────────────────────────────────

@cli.command("check")
def check_cmd():
    """지금 바로 팔로우 계정의 새 게시글을 확인합니다."""

    from src.monitor import check_all_accounts
    from src import storage

    accounts = storage.get_monitored_accounts()
    if not accounts:
        console.print("[yellow]팔로우 중인 계정이 없습니다.[/yellow]")
        console.print("추가: [bold]python main.py follow https://x.com/username[/bold]")
        return

    console.print(f"[cyan]{len(accounts)}개 계정 확인 중...[/cyan]\n")

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}")) as progress:
        task = progress.add_task("새 게시글 확인 중...", total=None)
        results = run_async(check_all_accounts())

    if results["new_posts"] == 0:
        console.print("[green]새 게시글이 없습니다.[/green]")
    else:
        console.print(f"\n[bold green]{results['new_posts']}개의 새 게시글 번역 완료![/bold green]")

        for acc_result in results.get("accounts", []):
            if acc_result.get("new_count", 0) > 0:
                console.print(f"\n  [bold cyan]@{acc_result['username']}[/bold cyan]: {acc_result['new_count']}개 새 게시글")
                for item in acc_result.get("items", [])[:3]:
                    console.print(f"    [dim]→ {item['output_path']}[/dim]")

        console.print(f"\n[dim]저장 위치: {__import__('config').OUTPUT_DIR}[/dim]")


@cli.command("start")
def start_cmd():
    """백그라운드 모니터링을 시작합니다 (하루 3회 자동 확인)."""

    from src.monitor import start_scheduler, check_all_accounts, get_next_check_times

    import_times = import_config_times()

    console.print(Panel.fit(
        f"[bold green]Thread Family 모니터링 시작[/bold green]\n"
        f"확인 시각: {' / '.join(import_times)}\n"
        f"[dim]Ctrl+C로 종료[/dim]",
        border_style="green"
    ))

    if start_scheduler():
        try:
            # Run once immediately
            console.print("\n[cyan]첫 번째 확인 실행 중...[/cyan]")

            async def run_monitor():
                await check_all_accounts()
                # Keep running
                import asyncio as aio
                while True:
                    await aio.sleep(60)

            run_async(run_monitor())
        except KeyboardInterrupt:
            console.print("\n[yellow]모니터링을 중지했습니다.[/yellow]")
    else:
        console.print("[red]스케줄러 시작 실패. APScheduler를 설치하세요:[/red]")
        console.print("  pip install apscheduler")


# ─── HISTORY COMMAND ──────────────────────────────────────────────────────────

@cli.command("history")
@click.option("--limit", "-n", default=20, help="표시할 개수 (기본: 20)")
def history_cmd(limit: int):
    """최근 번역 기록을 표시합니다."""

    from src import storage

    translations = storage.get_recent_translations(limit)

    if not translations:
        console.print("[yellow]번역 기록이 없습니다.[/yellow]")
        return

    table = Table(title="번역 기록", box=box.ROUNDED, border_style="cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("날짜", style="dim")
    table.add_column("작성자", style="bold cyan")
    table.add_column("번역 내용 (미리보기)", style="white")
    table.add_column("출처", style="dim")

    for i, t in enumerate(translations, 1):
        date = t.get("translated_at", "")[:16]
        author = f"@{t.get('author_username', '')}"
        preview = t.get("translated_text", "")[:60]
        if len(t.get("translated_text", "")) > 60:
            preview += "..."
        source = "모니터" if t.get("source") == "monitor" else "수동"
        table.add_row(str(i), date, author, preview, source)

    console.print(table)


# ─── SETUP COMMAND ────────────────────────────────────────────────────────────

@cli.command("setup")
def setup_cmd():
    """초기 설정 (X 계정 등록 및 API 키 확인)."""

    console.print(Panel.fit(
        "[bold]Thread Family 초기 설정[/bold]",
        border_style="cyan"
    ))

    # Check .env
    env_path = Path(".env")
    env_example_path = Path(".env.example")

    if not env_path.exists():
        if env_example_path.exists():
            import shutil
            shutil.copy(env_example_path, env_path)
            console.print("[green].env 파일 생성됨[/green]")
        console.print("\n[yellow].env 파일을 편집하세요:[/yellow]")
        console.print("  1. [bold]ANTHROPIC_API_KEY[/bold] 설정 (필수)")
        console.print("  2. X 계정 정보 설정 (필수)")
        console.print("\n.env 파일을 편집 후 다시 실행하세요.")
        return

    import config

    # Check API key
    if not config.ANTHROPIC_API_KEY:
        console.print("[red]ANTHROPIC_API_KEY가 설정되지 않았습니다.[/red]")
        console.print("  .env 파일에서 ANTHROPIC_API_KEY를 설정하세요")
        console.print("  발급: https://console.anthropic.com/")
        return
    else:
        console.print("[green]Anthropic API 키 확인됨[/green]")

    # Check X credentials
    if not config.X_USERNAME or not config.X_PASSWORD:
        console.print("\n[yellow]X 계정 정보가 설정되지 않았습니다.[/yellow]")
        console.print("  .env 파일에서 X_USERNAME, X_PASSWORD, X_EMAIL, X_EMAIL_PASSWORD를 설정하세요")
        return

    # Try to setup twscrape account
    console.print(f"\n[cyan]X 계정 로그인 시도 중 (@{config.X_USERNAME})...[/cyan]")

    from src.fetcher import setup_account

    success = run_async(setup_account(
        config.X_USERNAME,
        config.X_PASSWORD,
        config.X_EMAIL,
        config.X_EMAIL_PASSWORD
    ))

    if success:
        console.print(f"[green]X 계정 로그인 성공! (@{config.X_USERNAME})[/green]")
    else:
        console.print(f"[red]X 계정 로그인 실패[/red]")
        console.print("  계정 정보를 확인하고 다시 시도하세요")
        return

    # Check yt-dlp
    from src.downloader import check_yt_dlp_available
    if check_yt_dlp_available():
        console.print("[green]yt-dlp 설치됨 (미디어 다운로드 가능)[/green]")
    else:
        console.print("[yellow]yt-dlp 미설치 (미디어 다운로드 불가)[/yellow]")
        console.print("  설치: pip install yt-dlp")

    console.print("\n[bold green]설정 완료! 이제 사용할 수 있습니다.[/bold green]")
    console.print("\n사용 예시:")
    console.print("  [bold]python main.py translate https://x.com/user/status/123[/bold]")
    console.print("  [bold]python main.py follow https://x.com/username[/bold]")
    console.print("  [bold]python main.py start[/bold]  (백그라운드 모니터링)")


# ─── HELPER ──────────────────────────────────────────────────────────────────

def import_config_times():
    try:
        import config
        return config.MONITOR_TIMES
    except Exception:
        return ["07:00", "15:00", "23:00"]


# ─── BANNER ──────────────────────────────────────────────────────────────────

def show_banner():
    console.print(Panel.fit(
        "[bold cyan]Thread Family[/bold cyan]  [dim]v1.0.0[/dim]\n"
        "[dim]X.com 한국어 번역 & 계정 모니터링 도구[/dim]",
        border_style="cyan"
    ))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        show_banner()
        cli.main(["--help"])
    else:
        cli()
