# C&C 오픈세션 실습 저장소

GDGoC 대전대학교 Collect & Create(C&C) 2026 오픈세션 실습 저장소입니다.

- **1차 실습**: 템플릿 하나를 골라 `docs` 폴더에 포트폴리오 웹사이트를 만들고, GitHub Pages로 배포합니다.
- **2차 실습**: 웹에서 정보를 모아 Discord로 알림을 보내는 프로그램과 GitHub Actions 워크플로를 추가합니다.

실습 방법은 운영진이 공유한 실습 자료를 따라 주세요.

## 이 저장소가 하는 일 (2차 실습 결과물)

| 단계 | 파일 | 하는 일 |
| --- | --- | --- |
| 1. 수집 | `collector.py` | GeekNews RSS에서 최신 글 5건의 제목·링크·시각(KST)을 모아 `collected.json`에 저장 |
| 2. 알림 | `discord_bot.py` | `collected.json`을 Discord Webhook 메시지 **1개(Embed 1개 + 항목 필드)** 로 전송 |
| 3. 실행 | `.github/workflows/notify.yml` | GitHub Actions 탭에서 버튼을 눌러 2단계를 실행 (수집은 하지 않음) |

## 고른 수집처

| 항목 | 내용 |
| --- | --- |
| 수집처 | **GeekNews** (긱뉴스) |
| 주소 | https://news.hada.io/rss/news (실제 응답은 `feeds.feedburner.com`으로 redirect, 정상) |
| 저장 항목 | 최신 글 5건의 제목, 원문 링크, 게시 시각(KST) |
| 저장하지 않는 것 | 글 본문과 요약 |
| 라이선스 | 없음(null) — 명시된 데이터 라이선스가 없습니다 |
| robots.txt | `User-agent: *` 그룹이 `/rss/news`를 허용 (2026-12-01 확인) |

이용 조건과 요청 규칙은 [DATA_LICENSE.md](DATA_LICENSE.md)에 정리해 두었습니다.

## 준비물

- Python 3.11 이상 (확인한 버전: 3.14.10)
- Discord 서버 관리 권한(웹후크를 만들 수 있는 권한)
- 외부 라이브러리는 없습니다(`requirements.txt` 참고).

## 로컬 실행 방법 (Windows PowerShell)

### 1) Webhook 주소 준비

Discord 서버 → 서버 설정 → 연동 → 웹후크 → 새 웹후크 → **웹후크 URL 복사**

`.env.example`을 복사해 `.env`를 만들고 한 줄을 채웁니다. (따옴표·공백 없이)

```text
DISCORD_WEBHOOK_URL=복사한_웹훅_주소
```

`.env`는 `.gitignore`에 있어 GitHub에 올라가지 않습니다. 주소를 채팅·코드·캡처에 남기지 마세요.

### 2) 수집 (1단계)

```powershell
cd C:\Users\403\Desktop\cnc
python collector.py            # 캐시가 있으면 요청을 다시 보내지 않음
python collector.py --refresh  # 새로 받고 싶을 때만
```

### 3) 알림 (2단계)

```powershell
python discord_bot.py          # 미리보기 (전송 안 함)
python discord_bot.py --send   # 실제 전송 1회
```

종료 코드: `0` 정상, `2` Webhook 없음, `3` 메시지 검증 실패, `4` 전송 거부(401/404/429/400 등), `6` 결과 불확실(자동 재전송 안 함).

## GitHub Actions로 실행

### 1) Repository secret 등록

GitHub 저장소 → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

- Name: `DISCORD_WEBHOOK_URL`
- Secret: 복사한 웹후크 주소

### 2) 수동 실행

저장소 → **Actions** 탭 → 왼쪽에서 **Discord 알림** 선택 → **Run workflow** → 브랜치 선택 → **Run workflow**

- 예약 실행(cron)은 없습니다. 버튼으로만 실행됩니다.
- 워크플로는 저장소에 커밋된 `collected.json`을 그대로 보냅니다. 수집은 다시 하지 않습니다.

### 3) 결과 확인

- 실행을 클릭하면 단계별 로그를 볼 수 있습니다.
- 마지막 `Discord로 전송` 단계에 `✓ 전송 요청 성공: HTTP 204` 가 나오면 Discord가 접수한 것입니다.
- **HTTP 204는 화면 표시까지 보장하지 않습니다.** Discord 채널에서 항목 5건이 모두 보이는지 직접 확인하세요.

## 자주 나는 오류

| 증상 | 원인 | 해결 |
| --- | --- | --- |
| `DISCORD_WEBHOOK_URL secret이 없습니다` (`::error::`) | Secret 미등록 또는 이름 오타 | Settings → Secrets → Actions 에 같은 이름으로 등록 |
| `HTTP 401` / `HTTP 404` | 웹후크가 삭제되었거나 주소가 틀림 | 새 웹후크를 만들어 `.env`(로컬) 또는 Secret(Actions) 갱신 |
| `HTTP 429` | 짧은 시간에 너무 많이 전송 | 안내된 시간만큼 기다린 뒤 직접 다시 실행 (자동 재전송 안 함) |
| `HTTP 400` | 메시지 형식/길이 문제 | 로그의 응답 본문 확인, `python discord_bot.py` 미리보기로 필드 길이 확인 |
| `collected.json이 없습니다` | 1단계 수집을 안 했거나 파일이 커밋되지 않음 | `python collector.py` 실행 후 커밋 |
| `Webhook: 없음 (.env 없음, 환경 변수도 없음)` | `.env`가 없거나 값이 비어 있음 | `.env`에 `DISCORD_WEBHOOK_URL=` 한 줄 추가 |
| 터미널 한글이 깨짐 | PowerShell 인코딩 | 프로그램이 UTF-8로 출력하도록 되어 있음. `chcp 65001` 후 다시 실행 |
| Actions에서 `python: command not found` | Python 설정 단계 누락 | `actions/setup-python` 단계가 있는지 확인 |
| 메시지가 5건 중 1건만 보임 | 같은 URL의 Embed를 여러 개 보내면 Discord가 합침 | 이 프로젝트는 **Embed 1개 안에 필드**로 보내므로 해당 없음 |

## 데이터 한계

- GeekNews RSS가 준 제목·링크·시각을 그대로 저장하며, 기사 내용은 확인·저장하지 않습니다.
- 위키백과 데이터(KBO)를 쓰지 않았으므로 공식 기록과의 대조는 하지 않았습니다.
- 수집처는 GeekNews 한 곳뿐이며, 다른 출처로 바꾸지 않았습니다.

## 폴더 구조

```text
.
├── docs/                      # GitHub Pages로 공개되는 사이트 (처음에는 .nojekyll만 있음)
├── .agents/skills/
│   ├── portfolio/             # 템플릿 4종과 채우는 방법 (AI 에이전트용)
│   └── deploy-pages/          # "페이지 배포해줘" 순서 (AI 에이전트용)
├── .github/workflows/notify.yml  # Discord 알림 워크플로 (수동 실행)
├── .env.example               # 2차 실습에서 쓰는 설정 예시 (.env는 직접 만들기)
├── collector.py               # 1단계: GeekNews RSS 수집
├── collected.json             # 1단계 수집 결과 (Actions가 이 파일을 전송)
├── discord_bot.py             # 2단계: Discord Webhook 알림
├── DATA_LICENSE.md            # 수집처 이용 조건·라이선스
├── TEST_REPORT.md             # 단계별 검증 결과
├── prompts/                   # 단계별 프롬프트 원문
└── AGENTS.md                  # AI 에이전트가 먼저 읽는 공통 규칙
```

## 포트폴리오 템플릿

1차 실습 2단계에서 아래 네 가지 중 하나를 고릅니다. 내용 칸은 모두 같고, 배치와 분위기가 다릅니다.

| terminal | sticker |
| --- | --- |
| ![terminal](.agents/skills/portfolio/templates/terminal/preview.png) | ![sticker](.agents/skills/portfolio/templates/sticker/preview.png) |
| 터미널 세션처럼 명령과 출력이 이어지는 배치 | 크기가 다른 타일과 스티커 카드 |

| magazine | sidebar |
| --- | --- |
| ![magazine](.agents/skills/portfolio/templates/magazine/preview.png) | ![sidebar](.agents/skills/portfolio/templates/sidebar/preview.png) |
| 신문 1면처럼 제호와 여러 단 기사 | 왼쪽 프로필 고정, 오른쪽 내용 스크롤 |

## 라이선스

[LICENSE](LICENSE)(MIT)는 템플릿 코드에 적용돼요. 내가 쓴 소개·프로젝트 내용의 권리는 나에게 있고, 원하면 LICENSE의 이름을 내 이름으로 바꿔도 돼요.

템플릿 색 일부는 Hallmark 테마를 참고했습니다. 자세한 내용은 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 보세요.

---

다음 과제: 예약 실행으로 매일 자동 알림 받기 (수집처 이용 조건 확인 후)
