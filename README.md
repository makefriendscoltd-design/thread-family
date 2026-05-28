# Thread Family

X.com(트위터) 게시글을 자연스러운 한국어로 번역하고, 관심 계정의 새 게시글을 자동 모니터링하는 도구입니다.

## 주요 기능

- **링크 번역**: X.com 링크 하나만 넣으면 트윗 + 전체 타래(thread)를 자동으로 가져와 자연스러운 한국어로 번역
- **미디어 다운로드**: 이미지, 동영상, GIF를 자동으로 로컬에 저장
- **계정 모니터링**: 팔로우한 계정의 새 게시글을 하루 3회(07:00 / 15:00 / 23:00 KST) 자동으로 확인하고 번역
- **번역 기록**: 모든 번역 결과를 SQLite DB 및 마크다운 파일로 저장
- **Windows 알림**: 새 게시글 번역 완료 시 데스크탑 알림

---

## 프로젝트 구조

```
thread_family/
├── main.py              # CLI 진입점
├── config.py            # 설정 관리
├── requirements.txt     # 패키지 목록
├── .env.example         # 환경변수 예시
├── .env                 # 실제 환경변수 (직접 생성)
├── src/
│   ├── __init__.py
│   ├── fetcher.py       # X.com 트윗 수집 (twscrape)
│   ├── translator.py    # Claude API 한국어 번역
│   ├── downloader.py    # 미디어 다운로드 (yt-dlp)
│   ├── formatter.py     # 출력 형식 포맷팅
│   └── monitor.py       # 계정 모니터링 스케줄러
├── data/                # SQLite DB 파일
├── output/              # 번역된 마크다운 파일
└── downloads/           # 다운로드된 미디어
```

---

## 설치 방법

### 1. Python 버전 확인

Python 3.11 이상이 필요합니다.

```
python --version
```

### 2. 가상환경 생성 (권장)

```
python -m venv venv
venv\Scripts\activate      # Windows
source venv/bin/activate   # macOS/Linux
```

### 3. 패키지 설치

```
pip install -r requirements.txt
```

---

## 초기 설정

### 1. 환경변수 파일 생성

`.env.example` 파일을 복사하여 `.env` 파일을 만듭니다.

```
copy .env.example .env    # Windows
cp .env.example .env      # macOS/Linux
```

그런 다음 `.env` 파일을 텍스트 에디터로 열어 필요한 값을 입력합니다.

```
# Anthropic Claude API Key (필수)
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx

# X (Twitter) 계정 정보 (필수)
# 전용 계정 사용 권장 (본계정 사용 비권장)
X_USERNAME=your_twitter_username
X_PASSWORD=your_twitter_password
X_EMAIL=your_twitter_email@example.com
X_EMAIL_PASSWORD=your_email_password

# 모니터링 시각 (선택, KST 기준)
MONITOR_TIME_1=07:00
MONITOR_TIME_2=15:00
MONITOR_TIME_3=23:00
```

### 2. API 키 발급

**Anthropic Claude API 키**:
1. https://console.anthropic.com/ 에 접속
2. 로그인 후 "API Keys" 메뉴에서 새 키 생성
3. `.env`의 `ANTHROPIC_API_KEY`에 입력

**X(Twitter) 계정**:
- 본인의 실제 X.com 계정 정보를 입력합니다
- 모니터링 전용 계정을 별도 생성하는 것을 권장합니다
- 2단계 인증(2FA)이 설정된 계정은 비활성화 필요

### 3. 초기 설정 실행

```
python main.py setup
```

설정이 정상적으로 완료되면 다음과 같이 출력됩니다:

```
Thread Family 초기 설정
✅ Anthropic API 키 확인됨
X 계정 로그인 시도 중 (@username)...
✅ X 계정 로그인 성공!
✅ yt-dlp 설치됨 (미디어 다운로드 가능)
설정 완료! 이제 사용할 수 있습니다.
```

---

## 사용 방법

### 트윗 번역

X.com 링크를 입력하면 트윗과 타래 전체를 가져와 번역합니다.

```
python main.py translate https://x.com/username/status/1234567890
```

**옵션:**

| 옵션 | 설명 |
|------|------|
| `--no-download` | 미디어 파일 다운로드 건너뛰기 |
| `--no-save` | 파일 저장 없이 화면에만 출력 |

예시:
```
# 번역만 (저장 없이)
python main.py translate https://x.com/user/status/123 --no-save

# 미디어 다운로드 없이 번역만
python main.py translate https://x.com/user/status/123 --no-download
```

번역 결과는 `output/` 폴더에 마크다운 파일로 저장됩니다.
미디어 파일은 `downloads/` 폴더에 날짜별 하위 폴더에 저장됩니다.

---

### 계정 팔로우 (모니터링 추가)

특정 계정을 팔로우 목록에 추가하면 자동 모니터링 대상이 됩니다.

```
python main.py follow https://x.com/username
```

예시:
```
python main.py follow https://x.com/elonmusk
python main.py follow https://x.com/sama
python main.py follow https://x.com/ylecun
```

---

### 계정 언팔로우

모니터링 목록에서 계정을 제거합니다.

```
python main.py unfollow username
```

예시:
```
python main.py unfollow elonmusk
python main.py unfollow @sama   # @ 기호 포함도 가능
```

---

### 팔로우 목록 확인

현재 모니터링 중인 계정 목록을 표시합니다.

```
python main.py list
```

출력 예시:
```
┌─────────────────────────────────────────────────────────┐
│                   팔로우 계정 목록                        │
├───┬──────────────┬──────────────┬────────────┬──────────┤
│ # │ 계정         │ 이름         │ 마지막 확인 │ 트윗 ID  │
├───┼──────────────┼──────────────┼────────────┼──────────┤
│ 1 │ @elonmusk    │ Elon Musk    │ 2025-01-15 │ 1879...  │
│ 2 │ @sama        │ Sam Altman   │ 2025-01-15 │ 1878...  │
└───┴──────────────┴──────────────┴────────────┴──────────┘
```

---

### 즉시 확인

스케줄을 기다리지 않고 지금 바로 팔로우 계정의 새 게시글을 확인합니다.

```
python main.py check
```

---

### 자동 모니터링 시작

백그라운드에서 하루 3회 자동으로 팔로우 계정의 새 게시글을 확인하고 번역합니다.

```
python main.py start
```

- 기본 확인 시각: 07:00 / 15:00 / 23:00 (KST)
- `.env` 파일의 `MONITOR_TIME_1~3`에서 변경 가능
- `Ctrl+C`로 종료

---

### 번역 기록 조회

이전에 번역한 내용의 기록을 표시합니다.

```
python main.py history

# 최근 50개 표시
python main.py history --limit 50
python main.py history -n 50
```

---

## 출력 파일 형식

번역 결과는 `output/` 폴더에 다음과 같은 이름의 마크다운 파일로 저장됩니다:

```
output/20250115_1430_elonmusk_1879123456789.md
```

파일 내용 예시:

```markdown
# @elonmusk 번역

**작성자**: Elon Musk (@elonmusk)
**원문 URL**: https://x.com/elonmusk/status/1879123456789
**번역 일시**: 2025-01-15 14:30
**게시글 수**: 1개

---

## 🇰🇷 번역

우주탐사는 인류의 미래를 위한 필수 투자야. 화성 정착은 단순한 꿈이 아니라 실제 목표고, 우리는 그 목표에 점점 가까워지고 있어.

## 🇺🇸 원문

> Space exploration is a necessary investment for humanity's future...
```

---

## 자주 묻는 질문 (FAQ)

**Q: twscrape 로그인이 실패합니다.**

A: 다음을 확인하세요:
- X 계정 정보(아이디/비밀번호/이메일)가 정확한지 확인
- 해당 계정에 2단계 인증(2FA)이 켜져 있으면 비활성화
- X.com에서 직접 로그인이 가능한지 확인
- 새 전용 계정 생성 후 재시도

**Q: 번역이 자연스럽지 않습니다.**

A: `src/translator.py`의 프롬프트를 수정하여 번역 스타일을 조정할 수 있습니다. `SINGLE_TWEET_PROMPT`와 `THREAD_PROMPT` 변수를 편집하세요.

**Q: 미디어 다운로드가 안 됩니다.**

A: yt-dlp가 설치되어 있는지 확인하세요:
```
pip install yt-dlp
yt-dlp --version
```

**Q: 이미 번역한 트윗을 다시 번역할 수 있나요?**

A: `translate` 명령어 실행 시 "이미 번역된 트윗"이라는 메시지와 함께 재번역 여부를 물어봅니다. `y`를 입력하면 다시 번역합니다.

**Q: 타래(thread) 전체를 가져오지 못합니다.**

A: X.com의 타래 검색은 트위터 API 검색 기능에 의존합니다. 간혹 오래된 타래나 비공개 계정의 타래는 완전히 수집되지 않을 수 있습니다. 이 경우 개별 트윗 링크를 각각 번역하거나 메인 트윗만 번역됩니다.

**Q: 모니터링 시각을 변경하고 싶습니다.**

A: `.env` 파일에서 `MONITOR_TIME_1`, `MONITOR_TIME_2`, `MONITOR_TIME_3`을 수정하고 프로그램을 재시작하세요. 시각은 KST(UTC+9) 기준 24시간 형식입니다.

**Q: API 사용 비용이 걱정됩니다.**

A: 번역에는 `claude-opus-4-5` 모델을, 요약에는 `claude-haiku-4-5` 모델을 사용합니다. 일반적인 트윗 하나 번역에 수 원(₩) 미만의 비용이 발생합니다. Anthropic 콘솔에서 사용량 한도를 설정할 수 있습니다.

---

## 문제 해결

### 패키지 설치 오류

```
pip install --upgrade pip
pip install -r requirements.txt
```

### twscrape 관련 오류

```
pip install --upgrade twscrape
python main.py setup
```

### 데이터베이스 초기화 (기록 삭제)

```
del data\thread_family.db    # Windows
rm data/thread_family.db     # macOS/Linux
```

그 후 다시 실행하면 새로운 DB가 자동 생성됩니다.

### 로그 확인

오류 발생 시 터미널 출력을 확인하세요. 대부분의 오류는 다음 중 하나입니다:
1. API 키 미설정 또는 잘못된 키
2. X 계정 로그인 실패
3. 네트워크 연결 문제
4. 트윗이 삭제되었거나 비공개 계정

---

## 기술 스택

| 구성요소 | 라이브러리 | 역할 |
|---------|-----------|------|
| 번역 AI | [Anthropic Claude](https://anthropic.com) | 자연스러운 한국어 번역 |
| 트윗 수집 | [twscrape](https://github.com/vladkens/twscrape) | X.com 데이터 수집 |
| 미디어 다운로드 | [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 영상/이미지 다운로드 |
| 스케줄러 | [APScheduler](https://apscheduler.readthedocs.io) | 정기 모니터링 |
| CLI | [Click](https://click.palletsprojects.com) | 커맨드라인 인터페이스 |
| UI | [Rich](https://rich.readthedocs.io) | 터미널 출력 스타일링 |
| DB | SQLite | 번역 기록 저장 |
| 알림 | [plyer](https://plyer.readthedocs.io) | 데스크탑 알림 |

---

## 라이선스

MIT License
