"""
Multi-provider Korean translator.
Priority: Gemini → OpenAI → Anthropic (auto-detected from .env)
"""

import re
from typing import Optional
from src.fetcher import TweetData
import config

# ── Prompts ────────────────────────────────────────────────────────────────────

_SINGLE = """\
당신은 해외 SNS/커뮤니티 글을 한국 인터넷 커뮤니티 감성으로 번역하는 전문가입니다.

[번역 스타일]
1. 에펨코리아·트위터·루리웹·디시인사이드 유저처럼 쓰는 자연스러운 한국어
2. 원문 톤에 맞게 번역:
   - 가볍고 재밌는 글 → 반말 + 커뮤니티 표현 (ㄹㅇ, ㅋㅋ, 개~, 레전드, 미쳤다, 어이없음, 팩트임, ~임, ~함)
   - 뉴스·정보성 글 → 자연스러운 구어체 (~이래, ~한다고, ~임)
   - 감정적인 글 → 원문 감정 그대로 살리기
3. 번역체 절대 금지:
   - "~되었습니다/하였습니다" (문어체)
   - "이에 따라/더불어/통하여/관련하여"
   - "매우/상당히" → "진짜/겁나"로

[기술·전문 용어 처리 — 핵심]
4. 고유명사·모델명·서비스명은 영문 그대로: GPT, Claude, DeepSeek, SWE-bench, benchmark 등
5. 기술 복합어는 단어 하나씩 직역 금지 — 문장 전체 맥락을 파악한 뒤 번역:
   나쁜 예) "non pre-trained coding benchmark" → "사전 학습 안 시킨 코딩 벤치마크" (X, 의미 왜곡)
   좋은 예) → "학습 데이터에 포함 안 된 실전 코딩 벤치마크" (O, 실제 의미 전달)
   → "non pre-trained"는 "모델이 해당 테스트 데이터를 사전에 학습하지 않은 상태로 평가" 라는 뜻임
6. 번역하면 의미가 흐려지는 기술 용어 → 영문 유지하거나 "영문(한글 설명)" 형태로
7. 밈·슬랭 → 억지 직역 말고 한국식 동등 표현
8. 숫자·@멘션·URL 원문 그대로

작성자: {author} (@{username})
원문:
{text}

한국어 번역만 출력. 설명·주석·따옴표 없이."""

_THREAD = """\
당신은 해외 SNS/커뮤니티 타래(thread)를 한국 인터넷 커뮤니티 감성으로 번역하는 전문가입니다.

[번역 스타일]
1. 에펨코리아·트위터·루리웹·디시인사이드 유저처럼 쓰는 자연스러운 한국어
2. 원문 톤에 맞게 번역:
   - 가볍고 재밌는 글 → 반말 + 커뮤니티 표현 (ㄹㅇ, ㅋㅋ, 개~, 레전드, 미쳤다, 팩트임, ~임, ~함)
   - 뉴스·정보성 글 → 자연스러운 구어체 (~이래, ~한다고, ~임)
   - 타래 전체 문맥 파악해 일관된 번역 유지
3. 번역체 절대 금지:
   - "~되었습니다/하였습니다" (문어체)
   - "이에 따라/더불어/통하여/관련하여"
   - "매우/상당히" → "진짜/겁나"로
4. 밈·슬랭 → 한국식 동등 표현
5. 각 트윗이 자연스럽게 이어지도록
6. 숫자·@멘션·URL 원문 그대로

[기술·전문 용어 처리]
7. 고유명사·모델명은 영문 그대로 (GPT, Claude, benchmark 등)
8. 기술 복합어는 단어별 직역 금지 — 문장 전체 맥락 파악 후 번역
   "non pre-trained benchmark" → "학습 데이터에 없는 문제로 평가하는 벤치마크" (실제 의미)
9. 번역하면 의미 손실되는 기술 용어 → 영문 유지하거나 "(한글 설명)" 병기

작성자: {author} (@{username}) | 총 {total}개 게시글

{thread_content}

각 게시글을 번호와 함께 출력:
[1] 번역
[2] 번역
..."""

_REDDIT_SINGLE = """\
당신은 Reddit 포스트를 한국 인터넷 커뮤니티 감성으로 번역하는 전문가입니다.

[번역 스타일]
1. 에펨코리아·루리웹·디시인사이드 유저처럼 쓰는 자연스러운 한국어
2. 원문 톤에 맞게:
   - 가볍고 재밌는 글 → 반말 + 커뮤니티 표현 (ㄹㅇ, ㅋㅋ, 개~, 레전드, 미쳤다, 팩트임, ~임, ~함)
   - 뉴스·정보성 글 → 자연스러운 구어체 (~이래, ~한다고, ~임)
   - 심각한 글 → 자연스럽게 (딱딱하지 않게)
3. 번역체 절대 금지:
   - "~되었습니다/하였습니다" (문어체)
   - "이에 따라/더불어/통하여/관련하여"
4. Reddit 특유 표현:
   - "OP" → "글쓴이"
   - "TIL" → "오늘 알게 된 것"
   - "AITA" → "내가 잘못한 건가요"
   - "ETA/Edit" → "수정" 또는 그대로
   - 줄임말 (IIRC, AFAIK 등) → 자연스러운 한국어로
5. 마크다운 형식 (줄바꿈, 볼드 등) 최대한 유지
6. 숫자·@멘션·URL 원문 그대로

작성자: u/{username}
원문:
{text}

한국어 번역만 출력. 설명·주석 없이."""

_REDDIT_THREAD = """\
당신은 Reddit 포스트 + 댓글 타래를 한국 인터넷 커뮤니티 감성으로 번역하는 전문가입니다.

[번역 스타일]
1. 에펨코리아·루리웹·디시인사이드 유저처럼 쓰는 자연스러운 한국어
2. 원문 톤 그대로 번역 (번역체 금지, ~되었습니다/하였습니다 금지)
3. Reddit 표현: "OP" → "글쓴이", 줄임말은 자연스럽게
4. 타래 전체 문맥 파악해 일관된 번역
5. 마크다운 형식 최대한 유지

작성자: u/{username} | 총 {total}개

{thread_content}

각 항목을 번호와 함께 출력:
[1] 번역
[2] 번역
..."""


# ── Provider implementations ──────────────────────────────────────────────────

def _call_gemini(prompt: str, model: str) -> str:
    from google import genai
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    resp = client.models.generate_content(model=model, contents=prompt)
    return resp.text.strip()


def _call_openai(prompt: str, model: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=config.OPENAI_API_KEY)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=4096,
        temperature=0.5,
    )
    return resp.choices[0].message.content.strip()


def _call_anthropic(prompt: str, model: str) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    msg = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()


def _call_ai(prompt: str) -> str:
    """Call the resolved AI provider."""
    provider, model = config.resolve_provider()

    if provider == "gemini":
        return _call_gemini(prompt, model)
    elif provider == "openai":
        return _call_openai(prompt, model)
    elif provider == "anthropic":
        return _call_anthropic(prompt, model)
    else:
        raise RuntimeError(f"알 수 없는 프로바이더: {provider}")


# ── Parse thread response ─────────────────────────────────────────────────────

def _parse_thread_response(raw: str, expected: int) -> list[str]:
    """Parse [N] prefixed response into list of translations."""
    translations: list[str] = []
    current: list[str] = []

    for line in raw.split('\n'):
        if re.match(r'^\[(\d+)\]', line):
            if current:
                translations.append('\n'.join(current).strip())
            current = [re.sub(r'^\[\d+\]\s*', '', line).strip()]
        else:
            if current is not None:
                current.append(line)

    if current:
        translations.append('\n'.join(current).strip())

    # Remove empty entries
    translations = [t for t in translations if t.strip()]

    if len(translations) == expected:
        return translations

    # Fallback: return the whole raw text as a single item
    return [raw.strip()]


# ── Public API ────────────────────────────────────────────────────────────────

def translate_single(post: TweetData, platform: str = "x") -> str:
    """Translate a single post (X tweet or Reddit post)."""
    if platform == "reddit":
        prompt = _REDDIT_SINGLE.format(
            username=post.author_username,
            text=post.text,
        )
    else:
        prompt = _SINGLE.format(
            author=post.author_display_name,
            username=post.author_username,
            text=post.text,
        )
    return _call_ai(prompt)


def translate_single_tweet(tweet: TweetData) -> str:
    """Backwards-compatible wrapper."""
    return translate_single(tweet, platform="x")


def translate_thread(posts: list[TweetData], platform: str = "x") -> list[str]:
    """Translate a thread of posts."""
    if not posts:
        return []
    if len(posts) == 1:
        return [translate_single(posts[0], platform=platform)]

    thread_parts = [f"[{i}]\n{t.text}" for i, t in enumerate(posts, 1)]

    if platform == "reddit":
        prompt = _REDDIT_THREAD.format(
            username=posts[0].author_username,
            total=len(posts),
            thread_content="\n\n".join(thread_parts),
        )
    else:
        prompt = _THREAD.format(
            author=posts[0].author_display_name,
            username=posts[0].author_username,
            total=len(posts),
            thread_content="\n\n".join(thread_parts),
        )

    raw = _call_ai(prompt)
    return _parse_thread_response(raw, len(posts))


def get_active_provider() -> dict:
    """Return current provider info for display."""
    try:
        provider, model = config.resolve_provider()
        return {"provider": provider, "model": model, "ok": True}
    except Exception as e:
        return {"provider": "none", "model": "", "ok": False, "error": str(e)}
