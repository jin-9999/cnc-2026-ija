#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""1단계 수집 결과(collected.json)를 Discord Webhook으로 알리는 프로그램.

- 기본 실행: 실제로 보내지 않고 메시지 구성만 확인한다(미리보기).
- --send 를 붙였을 때만 실제 전송한다.
- Webhook 주소는 .env(있으면) → 환경 변수 순서로 읽고, 어디에도 출력하지 않는다.
- 같은 URL을 가진 Embed를 여러 개 보내면 Discord가 하나로 합치는 문제가 있으므로,
  Embed 1개 안에 항목별 필드를 만든다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
DATA_PATH = BASE_DIR / "collected.json"

VAR_NAME = "DISCORD_WEBHOOK_URL"
USER_AGENT = "cnc-discord-bot/1.0 (+https://github.com/USERNAME/REPO)"
TIMEOUT = 20

EMBED_COLOR = 0x5865F2  # Discord 기본 색상

# 확인된 라이선스만 링크를 연결한다(추측 금지).
LICENSE_LINKS = {
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
}

# Discord 제한값
LIMIT_TITLE = 256
LIMIT_FIELD_NAME = 256
LIMIT_FIELD_VALUE = 1024
LIMIT_FIELDS = 25


# ---------------------------------------------------------------------------
# 출력 (Windows PowerShell 한글 깨짐 방지)
# ---------------------------------------------------------------------------
def setup_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def log(message: str = "") -> None:
    print(message, flush=True)


# ---------------------------------------------------------------------------
# 민감 정보 가리기
# ---------------------------------------------------------------------------
_WEBHOOK_PATTERN = re.compile(
    r"https?://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/[^\s\"'<>]+"
)


def redact(text: str, secret: str | None = None) -> str:
    """오류 메시지 등에서 Webhook 주소와 토큰을 지운다."""
    cleaned = _WEBHOOK_PATTERN.sub("<Webhook 주소 숨김>", text)
    if secret:
        cleaned = cleaned.replace(secret, "<Webhook 주소 숨김>")
        # 주소의 마지막 경로(토큰)만 따로 나오는 경우도 가린다.
        token = secret.rstrip("/").rsplit("/", 2)[-2:]
        for part in token:
            if len(part) >= 20:
                cleaned = cleaned.replace(part, "<토큰 숨김>")
    return cleaned


# ---------------------------------------------------------------------------
# .env / 환경 변수 읽기
# ---------------------------------------------------------------------------
def parse_dotenv(path: Path) -> dict[str, str]:
    """.env 파일을 아주 단순하게 읽는다(값은 절대 출력하지 않는다)."""
    values: dict[str, str] = {}
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return values

    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def load_webhook() -> tuple[str | None, str]:
    """Webhook 주소를 (.env → 환경 변수) 순서로 찾는다. 값은 반환만 하고 출력하지 않는다."""
    if ENV_PATH.exists():
        values = parse_dotenv(ENV_PATH)
        value = (values.get(VAR_NAME) or "").strip()
        if value:
            return value, ".env"
        return None, ".env에 값이 없음"
    value = (os.environ.get(VAR_NAME) or "").strip()
    if value:
        return value, "환경 변수"
    return None, ".env 없음, 환경 변수도 없음"


# ---------------------------------------------------------------------------
# 메시지 구성
# ---------------------------------------------------------------------------
def load_document() -> dict:
    """collected.json만 읽는다(수집처에 다시 요청하지 않는다)."""
    try:
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit("collected.json이 없습니다. 1단계 수집을 먼저 실행해 주세요.")
    except json.JSONDecodeError as error:
        raise SystemExit(f"collected.json 형식이 올바르지 않습니다: {error}")


def build_payload(doc: dict) -> dict:
    """Embed 1개 안에 항목 필드 5개 + 출처 + (라이선스) 를 넣는다."""
    source_name = doc.get("source_name") or ""
    source_url = doc.get("source_url") or ""
    collected_at = doc.get("collected_at") or ""
    license_name = doc.get("license")

    fields: list[dict] = []

    # 1) 항목별 필드 — inline: false 로 해서 세로로 한 줄씩 보이게 한다.
    for item in doc.get("items", []):
        fields.append(
            {
                "name": item.get("title", ""),
                "value": f"{item.get('detail', '')}\n원문: {item.get('url', '')}",
                "inline": False,
            }
        )

    # 2) 출처 표시
    fields.append(
        {
            "name": "출처",
            "value": f"{source_name}\n{source_url}",
            "inline": False,
        }
    )

    # 3) 라이선스가 있을 때만 "데이터 가공" 사실과 라이선스 정보를 표시
    if license_name:
        license_url = LICENSE_LINKS.get(license_name)
        lines = ["이 메시지는 collected.json의 데이터를 가공해 표시합니다.", str(license_name)]
        if license_url:
            lines.append(license_url)
        fields.append(
            {"name": "라이선스", "value": "\n".join(lines), "inline": False}
        )

    embed: dict = {
        "title": doc.get("title") or "수집 결과",
        "color": EMBED_COLOR,
        "fields": fields,
    }
    if collected_at:
        embed["footer"] = {"text": f"{source_name} · 수집 {collected_at} (UTC)"}

    return {
        # 멘션으로 알림이 가지 않도록 막는다.
        "allowed_mentions": {"parse": []},
        "embeds": [embed],
    }


def validate_payload(payload: dict, doc: dict) -> list[str]:
    """전송 전에 Embed/필드 수, 링크, 출처·라이선스 표시를 검증한다."""
    problems: list[str] = []
    embeds = payload.get("embeds") or []

    # 1) Embed는 정확히 1개 (같은 URL Embed 여러 개로 합쳐지는 문제 방지)
    if len(embeds) != 1:
        problems.append(f"Embed가 {len(embeds)}개입니다 (1개여야 함)")
    if not embeds:
        return problems

    embed = embeds[0]
    fields = embed.get("fields") or []
    items = doc.get("items") or []
    license_name = doc.get("license")

    # 2) 필드 수 = 항목 수 + 출처 1 + (라이선스가 있으면 1)
    expected = len(items) + 1 + (1 if license_name else 0)
    if len(fields) != expected:
        problems.append(f"필드가 {len(fields)}개입니다 (기대값 {expected}개)")
    if len(fields) > LIMIT_FIELDS:
        problems.append(f"필드가 Discord 제한({LIMIT_FIELDS}개)을 넘습니다")

    # 3) collected.json 항목 수와 메시지 항목 수가 같은지
    item_fields = [f for f in fields if not f.get("name") in ("출처", "라이선스")]
    if len(item_fields) != len(items):
        problems.append(
            f"메시지 항목 {len(item_fields)}건 / collected.json {len(items)}건 — 개수가 다릅니다"
        )

    # 4) 각 필드 검사 (inline: false, 원문 링크 포함)
    for index, field in enumerate(fields, start=1):
        name = field.get("name") or ""
        value = field.get("value") or ""
        if field.get("inline") is not False:
            problems.append(f"{index}번 필드의 inline이 False가 아닙니다")
        if not name.strip():
            problems.append(f"{index}번 필드 이름이 비어 있습니다")
        if not value.strip():
            problems.append(f"{index}번 필드 내용이 비어 있습니다")
        if len(name) > LIMIT_FIELD_NAME:
            problems.append(f"{index}번 필드 이름이 {LIMIT_FIELD_NAME}자를 넘습니다")
        if len(value) > LIMIT_FIELD_VALUE:
            problems.append(f"{index}번 필드 내용이 {LIMIT_FIELD_VALUE}자를 넘습니다")

    # 5) 각 항목의 원문 링크가 해당 필드 안에 들어 있는지
    for index, (item, field) in enumerate(zip(items, fields), start=1):
        url = item.get("url") or ""
        if url and url not in (field.get("value") or ""):
            problems.append(f"{index}번 항목의 원문 링크가 필드에 없습니다")

    # 6) 출처 표시 확인
    source_name = doc.get("source_name") or ""
    source_url = doc.get("source_url") or ""
    source_ok = any(
        source_name and source_name in (f.get("value") or "")
        and (not source_url or source_url in (f.get("value") or ""))
        for f in fields
    )
    if not source_ok:
        problems.append("출처 이름/링크가 메시지에 없습니다")

    # 7) 라이선스 표시 확인 (license가 있을 때만)
    if license_name:
        license_ok = any(
            str(license_name) in (f.get("value") or "") and "가공" in (f.get("value") or "")
            for f in fields
        )
        if not license_ok:
            problems.append("라이선스 이름 또는 데이터 가공 안내가 없습니다")
        expected_url = LICENSE_LINKS.get(license_name)
        if expected_url and not any(expected_url in (f.get("value") or "") for f in fields):
            problems.append("라이선스 링크가 없습니다")

    if len(embed.get("title") or "") > LIMIT_TITLE:
        problems.append(f"Embed 제목이 {LIMIT_TITLE}자를 넘습니다")

    return problems


# ---------------------------------------------------------------------------
# 미리보기
# ---------------------------------------------------------------------------
def print_preview(payload: dict, doc: dict, webhook_state: str) -> None:
    embed = payload["embeds"][0]
    fields = embed["fields"]

    log("[미리보기] 실제로 전송하지 않았습니다.")
    log("")
    log(f"Embed: {len(payload['embeds'])}개 / 필드: {len(fields)}개 / "
        f"collected.json 항목: {len(doc.get('items', []))}건")
    log(f"Webhook: {webhook_state}")
    log("")
    log("-" * 62)
    log(embed["title"])
    log("-" * 62)
    for index, field in enumerate(fields, start=1):
        log(f"{index}. {field['name']}  (inline={field['inline']})")
        for line in field["value"].splitlines():
            log(f"     {line}")
        log("")
    if embed.get("footer"):
        log(f"footer: {embed['footer']['text']}")
    log("-" * 62)
    log("")


# ---------------------------------------------------------------------------
# 전송
# ---------------------------------------------------------------------------
def send_payload(payload: dict, webhook: str) -> int:
    """Webhook으로 1회만 전송한다. 실패해도 자동으로 다시 보내지 않는다."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        webhook,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": USER_AGENT,
        },
    )

    log("[전송] Webhook으로 메시지를 1회 보냅니다...")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            status = response.status
            response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        detail = ""
        try:
            detail = error.read().decode("utf-8", "replace")[:300]
        except Exception:  # 응답 본문을 못 읽어도 아래 안내는 유지한다.
            detail = ""
        detail = redact(detail, webhook)

        if status in (401, 404):
            log(f"  ✗ 실패: HTTP {status} — Webhook 주소가 틀렸거나 삭제되었습니다.")
            log("  → Discord 서버 설정 → 연동 → 웹후크에서 새 웹후크를 만들고,")
            log("     .env 의 DISCORD_WEBHOOK_URL 값을 새 주소로 바꾼 뒤 다시 실행해 주세요.")
            log("  → 자동으로 다시 보내지 않았습니다.")
        elif status == 429:
            retry_after = error.headers.get("Retry-After") or "알 수 없음"
            log(f"  ✗ 실패: HTTP 429 (요청 제한) — 약 {retry_after}초 뒤에 다시 시도할 수 있습니다.")
            log("  → 자동으로 다시 보내지 않았습니다. 잠시 기다린 뒤 직접 다시 실행해 주세요.")
        elif status == 400:
            log("  ✗ 실패: HTTP 400 — 메시지 형식이 거부되었습니다(필드 길이/개수 확인 필요).")
            if detail:
                log(f"     응답: {detail}")
        elif status == 403:
            log("  ✗ 실패: HTTP 403 — 이 Webhook으로 보낼 권한이 없습니다.")
            log("  → 자동으로 다시 보내지 않았습니다.")
        else:
            log(f"  ✗ 실패: HTTP {status}")
            if detail:
                log(f"     응답: {detail}")
        return 4
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = redact(str(getattr(error, "reason", error)), webhook)
        log(f"  ⚠ 전송 결과를 확인할 수 없습니다: {reason}")
        log("  → 메시지가 도착했을 수도 있으므로 자동으로 다시 보내지 않습니다.")
        log("  → Discord 채널을 먼저 확인한 뒤 필요하면 직접 다시 실행해 주세요.")
        return 6

    if status in (200, 204):
        log(f"  ✓ 전송 요청 성공: HTTP {status}")
        log("  → HTTP 응답만으로 화면 표시까지 확인된 것은 아닙니다.")
        log("  → Discord 채널에서 항목 5건이 모두 보이는지 직접 확인해 주세요.")
        return 0

    log(f"  ? 예상하지 못한 응답: HTTP {status}")
    log("  → Discord 채널을 확인하고, 필요하면 직접 다시 실행해 주세요.")
    return 6


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------
def main() -> int:
    setup_stdout()

    parser = argparse.ArgumentParser(
        description="collected.json을 Discord Webhook으로 알립니다."
    )
    parser.add_argument(
        "--send", action="store_true", help="실제로 전송합니다(기본은 미리보기)"
    )
    args = parser.parse_args()

    doc = load_document()
    payload = build_payload(doc)
    webhook, source = load_webhook()
    webhook_state = f"설정됨 ({source})" if webhook else f"없음 ({source})"

    # Webhook 값 자체는 어떤 경우에도 출력하지 않는다.
    problems = validate_payload(payload, doc)
    if not args.send:
        print_preview(payload, doc, webhook_state)
        if problems:
            log("[검증] 문제 발견:")
            for problem in problems:
                log(f"  - {problem}")
            return 3
        log("[검증] Embed 1개 / 필드 구성 / 출처 표시 / 항목 수 일치 — 모두 통과")
        log("실제로 보내려면 --send 를 붙여 실행해 주세요.")
        return 0

    # --send 인 경우
    log(f"[1/3] collected.json 확인: 항목 {len(doc.get('items', []))}건")
    if problems:
        log("[2/3] 메시지 검증 실패 — 전송하지 않습니다:")
        for problem in problems:
            log(f"  - {problem}")
        return 3
    log("[2/3] 메시지 검증 통과 (Embed 1개, 항목 수 일치)")

    if not webhook:
        log("[3/3] Webhook 주소가 없어 전송하지 않았습니다.")
        log(f"  → 저장소 루트의 .env 파일에 {VAR_NAME}=... 를 넣어 주세요.")
        log("  → (.env 는 .gitignore 에 포함되어 GitHub에 올라가지 않습니다.)")
        return 2

    log(f"[3/3] 전송 준비 완료 (Webhook 출처: {source})")
    return send_payload(payload, webhook)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log("중단되었습니다.")
        sys.exit(130)
