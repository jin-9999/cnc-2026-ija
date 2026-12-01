# 검증 보고서 (1~3단계)

이 문서에는 **실제로 확인한 것만** 적었습니다. 확인하지 못한 항목은 `확인 불가`로 표시했습니다.
검증 시각: 2026-12-01 (KST), 작업 폴더: `C:\Users\403\Desktop\cnc`

## 1단계 — GeekNews 수집

| 항목 | 결과 |
| --- | --- |
| Python 버전 | 확인: 3.14.10 (`python --version`) |
| robots.txt | 확인: 200 응답, `User-agent: *` 그룹이 `/rss/news` 허용 |
| 피드 응답 | 확인: 200, `feeds.feedburner.com/geeknews-feed`로 redirect, Atom `entry` 20건 |
| collected.json 저장 | 확인: 생성됨, 항목 5건 |
| 최신순 정렬 / 중복 없음 | 확인: 정렬 True, 링크·제목 중복 0 |
| 필수 항목 | 확인: title, detail, url, date_kst 모두 존재 |
| 날짜 형식 | 확인: `YYYY-MM-DD HH:MM` 전부 파싱 성공 |
| 원본 대조 | 확인: 캐시된 원본을 다시 파싱해 5건의 제목·링크·시각 **전부 일치** |
| 본문/요약 미저장 | 확인: `<div>`, `<p>`, `summary` 흔적 없음 |
| 캐시 재사용 | 확인: 재실행 시 두 요청 모두 "캐시 사용", 중복 요청 0회 |
| 429/403 처리 | **모의 확인 불가(로직만 존재, 실제 응답 미경험)** — `Retry-After: 120` → 60초 제한 로직만 단위 확인 |
| User-Agent 저장소 주소 | **확인 불가** — `USERNAME/REPO` 자리표시자 상태 |

## 2단계 — Discord 알림

| 항목 | 결과 |
| --- | --- |
| 미리보기 실행 | 확인: 5건, Embed 1개, 필드 6개(항목 5 + 출처 1) |
| inline: false | 확인: 전 필드 False |
| 원문 링크 | 확인: 각 항목 필드 안에 원문 URL 포함 |
| 출처 표시 | 확인: `GeekNews` + `https://news.hada.io/rss/news` |
| license null 처리 | 확인: 라이선스 필드 생성 안 함 |
| license 표시 로직 | **모의 확인**: CC BY-SA 3.0 문서로 빌드 시 필드 4개, 라이선스 이름·CC 링크·"가공" 안내 포함 |
| 항목 수 일치 검증 | 확인: 메시지 5건 = collected.json 5건 |
| 검증 장치 동작 | **모의 확인**: 출처 필드 삭제→문제 2건, `inline: true`→문제, Embed 2개→문제 |
| Webhook 없음 처리 | 확인: `.env` 없음 + 환경 변수 없음 → 안내만 출력, **종료 코드 2**, 전송 0회 |
| .gitignore | 확인: `.gitignore:2:.env` |
| 204/401/404/429/400 처리 | **모의 확인(로컬 가짜 서버)**: 204→성공 안내·요청 1회, 401·404→중단+새 웹후크 안내, 429→대기 시간 안내·재전송 없음, 400→응답 본문 표시 |
| 민감 정보 노출 | 확인: 로그·오류 메시지에 Webhook 주소/토큰 없음 |
| 실제 Discord 전송 | **확인 불가** — 저장소에 `.env`가 없어 전송하지 않았음 |
| Discord 채널 화면 표시 | **확인 불가** — 실제 전송을 하지 않았으므로 확인 대상 없음 |

## 3단계 — GitHub Actions

| 항목 | 결과 |
| --- | --- |
| YAML 문법 | 확인: PyYAML 파싱 성공 |
| 트리거 | 확인: `workflow_dispatch`만 존재, `schedule`(예약) 키 없음, `inputs` 없음 |
| 권한 | 확인: `permissions: contents: read` 하나만 |
| 실행 환경 | 확인: `ubuntu-latest`, `actions/setup-python@v5`, `python-version: "3.12"` |
| 의존성 설치 | 확인: `pip install -r requirements.txt` 단계 존재 |
| 전송 명령 | 확인: `python discord_bot.py --send` |
| 비대화형 | 확인: `discord_bot.py`에 `input()` 없음, `tty`/`stdin_open`/`read -p`/`pause` 없음 |
| 비밀값 | 확인: Webhook 실제 주소 패턴 없음, `${{ secrets.DISCORD_WEBHOOK_URL }}` 참조 2곳뿐, 값을 echo 하지 않음 |
| 로그 안내 | 확인: secret 누락 시 `::error::` 안내, 각 단계 이름 지정 |
| 워크플로 안의 Python 코드 | 확인: heredoc 블록을 그대로 실행 → `항목 수: 5` 정상 |
| CI 방식 전송 | **모의 확인**: 환경 변수로 Webhook 주소를 주고 `--send` 실행 → 로컬 가짜 서버가 204로 받음, 요청 1회, Embed 1개/필드 6개, 제목·원문 링크·출처 일치 |
| GitHub 서버측 YAML 검증 | **확인 불가** — 커밋·Push 후 Actions 탭에서 확인 필요 |
| 실제 Actions 실행 | **확인 불가** — 클라우드 실행은 진행하지 않음 |
| Secrets 주입 | **확인 불가** — 저장소 Secret 등록은 사용자가 해야 함 |
| 로컬 기능 회귀 | 확인: 미리보기 재실행 정상(5건·출처·검증 통과) |

## 참고

- 모의 검증은 `127.0.0.1`의 임시 HTTP 서버로만 했고, 실제 Discord에는 **0회** 전송했습니다.
- 검증용 스크립트는 프로젝트 폴더가 아닌 임시 폴더(`%TEMP%\opencode`)에만 두었습니다.
