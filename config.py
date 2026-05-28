import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / os.getenv("OUTPUT_DIR", "output")
DOWNLOAD_DIR = BASE_DIR / os.getenv("DOWNLOAD_DIR", "downloads")
DB_PATH = BASE_DIR / "data" / "thread_family.db"

# ── AI 키 (3개 프로바이더 모두 지원) ─────────────────────────────────────────
GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY", "")
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# 사용자 지정 프로바이더 / 모델 (비워두면 자동 선택)
AI_PROVIDER = os.getenv("AI_PROVIDER", "").lower().strip()   # gemini | openai | anthropic
AI_MODEL    = os.getenv("AI_MODEL", "").strip()

# ── X 계정 ─────────────────────────────────────────────────────────────────
X_USERNAME       = os.getenv("X_USERNAME", "")
X_PASSWORD       = os.getenv("X_PASSWORD", "")
X_EMAIL          = os.getenv("X_EMAIL", "")
X_EMAIL_PASSWORD = os.getenv("X_EMAIL_PASSWORD", "")

# ── 모니터링 ────────────────────────────────────────────────────────────────
MONITOR_TIMES = [
    os.getenv("MONITOR_TIME_1", "07:00"),
    os.getenv("MONITOR_TIME_2", "15:00"),
    os.getenv("MONITOR_TIME_3", "23:00"),
]

# ── 자동 프로바이더 선택 ─────────────────────────────────────────────────────
def resolve_provider() -> tuple[str, str]:
    """
    (provider, model) 반환. 우선순위:
      1. .env의 AI_PROVIDER + AI_MODEL 명시
      2. GEMINI_API_KEY 있으면 gemini-2.5-flash
      3. OPENAI_API_KEY 있으면 gpt-4o-mini
      4. ANTHROPIC_API_KEY 있으면 claude-opus-4-5
    """
    if AI_PROVIDER in ("gemini", "openai", "anthropic"):
        model = AI_MODEL or {
            "gemini": "gemini-2.5-flash",
            "openai": "gpt-4o-mini",
            "anthropic": "claude-opus-4-5",
        }[AI_PROVIDER]
        return AI_PROVIDER, model

    # 자동: 키가 있는 것을 순서대로 선택
    if GEMINI_API_KEY:
        return "gemini", AI_MODEL or "gemini-2.0-flash"
    if OPENAI_API_KEY:
        return "openai", AI_MODEL or "gpt-4o-mini"
    if ANTHROPIC_API_KEY:
        return "anthropic", AI_MODEL or "claude-opus-4-5"

    raise RuntimeError(
        "AI API 키가 없습니다. .env 파일에 "
        "GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY 중 하나를 설정하세요."
    )

# ── 디렉토리 생성 ────────────────────────────────────────────────────────────
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
