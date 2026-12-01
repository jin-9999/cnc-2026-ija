# 데이터 출처 및 이용 조건 (1단계: GeekNews)

## 수집처

| 항목 | 내용 |
| --- | --- |
| 서비스 | GeekNews (긱뉴스) |
| 피드 주소 | https://news.hada.io/rss/news |
| 실제 응답 주소 | https://feeds.feedburner.com/geeknews-feed (redirect, 정상 동작) |
| 형식 | Atom (`feed` / `entry`) |
| 수집 항목 | 최신 글 5건의 제목, 링크, 게시 시각(KST) |
| 저장하지 않는 것 | 글 본문(content), 요약(summary) — 읽지도 저장하지도 전송하지도 않음 |

## 이용 조건 확인 결과

### 1) robots.txt (https://news.hada.io/robots.txt)

- 2026-12-01에 직접 요청해 확인했습니다.
- `User-agent: *` 그룹: `Allow: /`, 그리고 아래 경로만 차단
  - `/api/`, `/auth/`, `/comments/comment`, `/comments/topic`, `/forgot`, `/login`,
    `/password-reset/`, `/settings/`, `/rss/favorites/`, `/signup`, `/users/*/badges`,
    `/users/*/email`, `/write`
- 수집 경로 `/rss/news`는 위 차단 목록에 없으며 `Allow: /` 규칙으로 **허용**됩니다.
- (참고) 응답 첫 줄에 `Content-Signal: ai-train=no, search=yes, ai-input=yes` 가 있습니다.
  이는 학습(bulk training) 목적 사용을 제한하는 신호입니다. 이 프로그램은 개인 학습용으로
  사용자가 직접 요청한 5건 조회이며 대량 수집·재배포가 아니므로 이 범위에 해당하지 않습니다.

### 2) 요청 규칙 (프로그램이 지키는 것)

- 모든 요청에 `User-Agent: cnc-collector/1.0 (+https://github.com/USERNAME/REPO)` 사용
  - 같은 와이파이에서 여러 명이 요청하므로 프로그램 이름과 저장소 주소를 함께 표기합니다.
  - **주의: 저장소 주소는 아직 자리표시자(`USERNAME/REPO`)입니다.** 실제 주소로 바꿔야 합니다.
- 요청은 한 번에 하나씩(순차) 보내고, 응답을 `.cache/`에 저장해 재실행 시 같은 요청을 반복하지 않습니다.
- `429` 응답이면 `Retry-After`(최대 60초)만큼 기다린 뒤 **한 번만** 재시도합니다.
- `403` 응답이면 즉시 중단합니다.
- 결과가 0건이면 성공으로 처리하지 않고 실패로 보고합니다.

## 라이선스

- **데이터 라이선스: 없음 (null)** — GeekNews는 피드 데이터에 대해 명시된 라이선스를 표시하지 않습니다.
- 따라서 `collected.json`의 `license` 값은 `null`이며, 수집 결과를 재배포할 때는
  원문(GeekNews 및 각 글의 원저작자)을 확인해야 합니다.
- 출처 표기: **GeekNews** (https://news.hada.io)
- 각 항목의 `url`은 원문 링크이며, 제목·링크·시각만 저장하고 본문은 저장하지 않습니다.

## 이번 수집에서 실제로 보낸 요청 (2026-12-01)

1. `GET https://news.hada.io/robots.txt` → 200
2. `GET https://news.hada.io/rss/news` → 200, `https://feeds.feedburner.com/geeknews-feed`로 redirect (Atom 20건)

이후 재실행은 `.cache/`를 사용하므로 위 요청을 다시 보내지 않습니다. (`--refresh` 옵션 사용 시에만 새로 요청)
