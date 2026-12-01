#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GeekNews RSS 수집기 (1단계: 정보 수집만).

- 수집처: GeekNews RSS (https://news.hada.io/rss/news, feedburner로 redirect 됨)
- 저장 항목: 최신 글 5건의 제목 / 링크 / 게시 시각(KST)만
- 글 본문(content)과 요약(summary)은 절대 읽지도, 저장하지도, 출력하지도 않는다.
- 표준 라이브러리만 사용한다.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

# ---------------------------------------------------------------------------
# 설정값
# ---------------------------------------------------------------------------

# 같은 와이파이에서 여러 명이 요청하므로 프로그램 이름 + 저장소 주소를 반드시 넣는다.
# TODO: 실제 GitHub 저장소 주소로 바꿔 주세요.
USER_AGENT = "cnc-collector/1.0 (+https://github.com/USERNAME/REPO)"

SOURCE_ID = "geeknews"
SOURCE_NAME = "GeekNews"
SOURCE_TITLE = "GeekNews 최신 개발 뉴스"
LICENSE = None  # GeekNews는 명시된 데이터 라이선스가 없음
FEED_URL = "https://news.hada.io/rss/news"
ROBOTS_URL = "https://news.hada.io/robots.txt"
FEED_PATH = "/rss/news"

ITEM_LIMIT = 5
TIMEOUT = 25

BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / ".cache"
OUT_PATH = BASE_DIR / "collected.json"

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc

ATOM_NS = "{http://www.w3.org/2005/Atom}"


# ---------------------------------------------------------------------------
# 콘솔 출력 (Windows PowerShell 한글 깨짐 방지)
# ---------------------------------------------------------------------------
def setup_stdout() -> None:
    """표준 출력을 UTF-8로 바꿔 PowerShell에서 한글이 깨지지 않게 한다."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def log(message: str) -> None:
    print(message, flush=True)


# ---------------------------------------------------------------------------
# HTTP 요청 + 캐시
# ---------------------------------------------------------------------------
class FetchError(RuntimeError):
    """수집을 계속할 수 없는 HTTP 오류."""


def _cache_paths(url: str) -> tuple[Path, Path]:
    """URL별 캐시 본문/메타 파일 경로를 만든다."""
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return CACHE_DIR / f"{digest}.body", CACHE_DIR / f"{digest}.json"


def http_get(url: str, *, use_cache: bool = True, accept: str | None = None) -> tuple[bytes, dict]:
    """URL을 한 번만 요청하고 결과를 캐시한다.

    - 캐시가 있으면 요청하지 않고 그대로 쓴다(같은 요청 반복 방지).
    - 429: Retry-After(최대 60초)만큼 기다린 뒤 딱 한 번만 재시도.
    - 403: 즉시 중단.
    """
    body_path, meta_path = _cache_paths(url)

    if use_cache and body_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        log(f"  · 캐시 사용: {url} (저장 시각 {meta.get('fetched_at_utc')})")
        return body_path.read_bytes(), meta

    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept

    log(f"  · 요청: {url}")
    attempt = 0
    while True:
        attempt += 1
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                body = response.read()
                meta = {
                    "url": url,
                    "final_url": response.geturl(),
                    "status": response.status,
                    "content_type": response.headers.get("Content-Type"),
                    "fetched_at_utc": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
            break
        except urllib.error.HTTPError as error:
            if error.code == 403:
                raise FetchError(
                    f"403 Forbidden: {url} — 접근이 거부되어 수집을 중단합니다."
                ) from error
            if error.code == 429 and attempt == 1:
                wait = _retry_after_seconds(error.headers.get("Retry-After"))
                log(f"  · 429 요청 제한 → {wait}초 대기 후 1회만 재시도")
                time.sleep(wait)
                continue
            raise FetchError(f"HTTP {error.code}: {url}") from error
        except urllib.error.URLError as error:
            raise FetchError(f"네트워크 오류: {url} ({error.reason})") from error

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    body_path.write_bytes(body)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return body, meta


def _retry_after_seconds(value: str | None) -> int:
    """Retry-After 헤더를 초 단위로 해석한다(없거나 이상하면 10초)."""
    if not value:
        return 10
    try:
        return max(1, min(60, int(value.strip())))
    except ValueError:
        return 10


# ---------------------------------------------------------------------------
# robots.txt 확인
# ---------------------------------------------------------------------------
def parse_robots(text: str, user_agent: str) -> list[tuple[bool, str]]:
    """robots.txt에서 내 User-Agent(없으면 *)에 해당하는 규칙 목록을 뽑는다."""
    groups: list[dict] = []
    current: dict | None = None
    token = user_agent.split("/")[0].lower()

    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field, value = field.strip().lower(), value.strip()
        if field == "user-agent":
            agent = value.lower()
            if current is None or current["rules"]:
                current = {"agents": [agent], "rules": []}
                groups.append(current)
            else:
                current["agents"].append(agent)
        elif field in ("allow", "disallow") and current is not None:
            current["rules"].append((field == "allow", value))

    matched = [g for g in groups if token and token in g["agents"]]
    if not matched:
        matched = [g for g in groups if "*" in g["agents"]]
    rules: list[tuple[bool, str]] = []
    for group in matched:
        rules.extend(group["rules"])
    return rules


def robots_allows(rules: list[tuple[bool, str]], path: str) -> tuple[bool, str]:
    """가장 길게 일치하는 규칙으로 허용/차단을 판단한다(같은 길이면 Allow 우선)."""
    best_len, decision, why = -1, True, "일치하는 규칙 없음 → 허용"
    for is_allow, pattern in rules:
        if not pattern:
            continue
        if pattern.endswith("$"):
            hit = path == pattern[:-1]
        else:
            hit = path.startswith(pattern.rstrip("*"))
        if hit and len(pattern) > best_len:
            best_len, decision = len(pattern), is_allow
            why = f"{'Allow' if is_allow else 'Disallow'}: {pattern}"
    return decision, why


def check_robots(use_cache: bool) -> bool:
    """robots.txt를 확인하고 피드 경로가 허용되는지 보고한다."""
    log("[1/4] robots.txt 확인")
    try:
        body, _ = http_get(
            ROBOTS_URL, use_cache=use_cache, accept="text/plain, */*;q=0.8"
        )
    except FetchError as error:
        log(f"  ! robots.txt를 가져오지 못했습니다: {error}")
        log("  → 안전을 위해 수집을 중단합니다.")
        return False

    rules = parse_robots(body.decode("utf-8", "replace"), USER_AGENT)
    allowed, why = robots_allows(rules, FEED_PATH)
    log(f"  · {FEED_PATH} 판정: {'허용' if allowed else '차단'} ({why})")
    if not allowed:
        log("  → robots.txt에서 차단된 경로이므로 수집하지 않습니다.")
    return allowed


# ---------------------------------------------------------------------------
# Atom 피드 파싱 (본문/요약은 읽지 않음)
# ---------------------------------------------------------------------------
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_datetime(value: str | None) -> dt.datetime | None:
    """Atom의 ISO 8601 시각을 timezone aware datetime으로 바꾼다."""
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def parse_feed(body: bytes) -> tuple[list[dict], dict]:
    """Atom 피드에서 entry의 제목/링크/시각만 뽑는다."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError as error:
        raise FetchError(f"XML 파싱 실패: {error}") from error

    if _local(root.tag) != "feed":
        raise FetchError(f"Atom feed 형식이 아닙니다 (루트 태그: {_local(root.tag)})")

    entries = [element for element in root.iter() if _local(element.tag) == "entry"]
    stats = {"total_entries": len(entries), "skipped": []}
    items: list[dict] = []

    for entry in entries:
        title = ""
        link = ""
        published = None

        for child in entry:
            name = _local(child.tag)
            if name == "title":
                title = "".join(child.itertext()).strip()
            elif name == "link":
                # rel이 alternate인 링크를 우선 사용
                rel = (child.get("rel") or "alternate").lower()
                href = (child.get("href") or "").strip()
                if href and (not link or rel == "alternate"):
                    link = href
            elif name in ("published", "updated"):
                # published가 있으면 그 값을, 없으면 updated를 쓴다.
                parsed = _parse_datetime(child.text)
                if parsed and (published is None or name == "published"):
                    published = parsed

        if not title or not link or published is None:
            stats["skipped"].append(
                {"title": title or None, "link": link or None,
                 "reason": "제목/링크/시각 중 누락"}
            )
            continue

        items.append(
            {
                "title": " ".join(title.split()),
                "url": link,
                "published": published,
                "published_kst": published.astimezone(KST).strftime("%Y-%m-%d %H:%M"),
            }
        )

    return items, stats


# ---------------------------------------------------------------------------
# 정렬·중복 제거·검증
# ---------------------------------------------------------------------------
def pick_latest(items: list[dict], limit: int = ITEM_LIMIT) -> list[dict]:
    """최신순으로 정렬하고 링크/제목 기준 중복을 제거해 limit건을 고른다."""
    ordered = sorted(items, key=lambda item: item["published"], reverse=True)
    picked: list[dict] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    for item in ordered:
        if item["url"] in seen_urls or item["title"] in seen_titles:
            continue
        seen_urls.add(item["url"])
        seen_titles.add(item["title"])
        picked.append(item)
        if len(picked) == limit:
            break
    return picked


def validate(items: list[dict]) -> list[str]:
    """5건·필수 항목·날짜 형식·정렬 순서를 검사한다."""
    problems: list[str] = []
    if len(items) != ITEM_LIMIT:
        problems.append(f"항목이 {len(items)}건입니다 (기대값 {ITEM_LIMIT}건)")

    dates: list[dt.datetime] = []
    for index, item in enumerate(items, start=1):
        for key in ("title", "detail", "url", "date_kst"):
            if not item.get(key):
                problems.append(f"{index}번 항목에 '{key}' 누락")
        if not item["url"].startswith(("http://", "https://")):
            problems.append(f"{index}번 항목 링크가 http(s)가 아님: {item['url']}")
        try:
            dates.append(dt.datetime.strptime(item["date_kst"], "%Y-%m-%d %H:%M"))
        except (KeyError, ValueError):
            problems.append(f"{index}번 항목 날짜 형식 오류: {item.get('date_kst')}")

    if len(dates) == len(items) and dates != sorted(dates, reverse=True):
        problems.append("항목이 최신순으로 정렬되지 않았습니다")
    if len({item["url"] for item in items}) != len(items):
        problems.append("링크가 중복된 항목이 있습니다")
    if len({item["title"] for item in items}) != len(items):
        problems.append("제목이 중복된 항목이 있습니다")
    return problems


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------
def main() -> int:
    setup_stdout()

    parser = argparse.ArgumentParser(description="GeekNews RSS 최신 5건 수집기")
    parser.add_argument("--refresh", action="store_true", help="캐시를 무시하고 새로 요청")
    args = parser.parse_args()
    use_cache = not args.refresh

    log(f"User-Agent: {USER_AGENT}")
    log("")

    # 1) robots.txt 확인
    if not check_robots(use_cache):
        return 2

    # 2) 피드 1회 요청 (redirect는 정상)
    log("")
    log("[2/4] GeekNews RSS 요청")
    try:
        body, meta = http_get(
            FEED_URL,
            use_cache=use_cache,
            accept="application/atom+xml, application/xml;q=0.9, */*;q=0.8",
        )
    except FetchError as error:
        log(f"  ! 피드를 가져오지 못했습니다: {error}")
        return 2
    if meta.get("final_url") and meta["final_url"] != FEED_URL:
        log(f"  · redirect: {meta['final_url']} (정상)")

    # 3) 파싱
    log("")
    log("[3/4] Atom 피드 파싱 (제목·링크·시각만)")
    try:
        entries, stats = parse_feed(body)
    except FetchError as error:
        log(f"  ! {error}")
        return 3
    log(f"  · entry {stats['total_entries']}건 중 사용 가능 {len(entries)}건")
    if stats["skipped"]:
        log(f"  · 필수 항목 누락으로 건너뜀: {len(stats['skipped'])}건")

    picked = pick_latest(entries)

    # 4) 결과가 0건이면 성공으로 보지 않고 원인을 보고한다.
    if not picked:
        log("")
        log("[!] 수집 결과 0건 — 실패로 처리합니다.")
        log(f"  · 응답 상태: {meta.get('status')}, 형식: {meta.get('content_type')}")
        log(f"  · entry 수: {stats['total_entries']}, 건너뛴 수: {len(stats['skipped'])}")
        if stats["skipped"]:
            log(f"  · 첫 건너뜀 사유: {stats['skipped'][0]['reason']}")
        log("  · 피드 구조나 응답 내용이 바뀌었는지 확인이 필요합니다.")
        return 4

    # 5) 저장 형식으로 변환
    items = [
        {
            "title": item["title"],
            "detail": f"게시 시각 {item['published_kst']} (KST)",
            "url": item["url"],
            "date_kst": item["published_kst"],
        }
        for item in picked
    ]

    problems = validate(items)
    if problems:
        log("")
        log("[!] 검증 실패:")
        for problem in problems:
            log(f"  - {problem}")
        return 5

    document = {
        "source_id": SOURCE_ID,
        "title": SOURCE_TITLE,
        "source_name": SOURCE_NAME,
        "source_url": FEED_URL,
        "license": LICENSE,
        "collected_at": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": items,
    }
    OUT_PATH.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    log("")
    log("[4/4] 저장 완료: collected.json")
    log("")
    log(f"{SOURCE_TITLE} ({len(items)}건, 최신순)")
    for index, item in enumerate(items, start=1):
        log(f"  {index}. {item['title']}")
        log(f"     {item['date_kst']} | {item['url']}")
    log("")
    log(f"collected_at(UTC): {document['collected_at']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log("중단되었습니다.")
        sys.exit(130)
