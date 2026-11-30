#!/usr/bin/env python3
"""Collection and publication checks for TECH SIGNAL.

RSS output is candidate material only. This module never turns feed entries into
published articles; a human or editorial agent must verify and write each story.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import ipaddress
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo


CHICAGO = ZoneInfo("America/Chicago")
TODAY = os.environ.get("TECH_SIGNAL_DATE", datetime.now(CHICAGO).date().isoformat())
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024
MAX_ARCHIVE_BYTES = 5 * 1024 * 1024
PUBLIC_ASSETS = ("index.html", "site.css", "site.js", "favicon.svg", "editions.json")
FEEDS = (
    "https://openai.com/news/rss.xml",
    "https://github.com/ollama/ollama/releases.atom",
    "https://www.cisa.gov/cybersecurity-advisories/all.xml",
    "https://feeds.arstechnica.com/arstechnica/index",
    "https://www.bleepingcomputer.com/feed/",
    "https://www.phoronix.com/rss.php",
)


def safe_https_url(value: object, *, context: str) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError(f"{context}: invalid URL")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"{context}: source URL must use HTTPS")
    if parsed.username or parsed.password:
        raise ValueError(f"{context}: source URL must not contain credentials")
    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        raise ValueError(f"{context}: local source URL is not allowed")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if address and not address.is_global:
        raise ValueError(f"{context}: private source address is not allowed")
    return value


def fetch_bytes(url: str, *, limit: int = MAX_DOWNLOAD_BYTES) -> bytes:
    safe_https_url(url, context="download")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "TechSignal/2.0 (+https://tech-signal.onrender.com)", "Cache-Control": "no-cache"},
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        safe_https_url(response.geturl(), context="redirect")
        length = response.headers.get("Content-Length")
        if length and int(length) > limit:
            raise ValueError(f"Download exceeds {limit} bytes")
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError(f"Download exceeds {limit} bytes")
        return data


def _required_text(item: dict, key: str, *, context: str, maximum: int) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{context}: missing {key}")
    if len(value) > maximum:
        raise ValueError(f"{context}: {key} exceeds {maximum} characters")
    return value


def validate_archive(data: object, *, require_today: bool = False) -> list[dict]:
    if not isinstance(data, list) or not data:
        raise ValueError("Archive must be a non-empty list")
    seen_dates: set[str] = set()
    previous: str | None = None
    today_edition = None
    for edition_index, edition in enumerate(data):
        context = f"edition {edition_index + 1}"
        if not isinstance(edition, dict):
            raise ValueError(f"{context}: must be an object")
        edition_date = _required_text(edition, "date", context=context, maximum=10)
        try:
            date.fromisoformat(edition_date)
        except ValueError as error:
            raise ValueError(f"{context}: invalid ISO date") from error
        if edition_date in seen_dates:
            raise ValueError(f"Duplicate edition {edition_date}")
        if previous and edition_date >= previous:
            raise ValueError("Editions must be in reverse chronological order")
        previous = edition_date
        seen_dates.add(edition_date)
        stories = edition.get("stories")
        if not isinstance(stories, list) or not stories:
            raise ValueError(f"{context}: stories must be a non-empty list")
        if "note" in edition and (not isinstance(edition["note"], str) or len(edition["note"]) > 1000):
            raise ValueError(f"{context}: invalid note")
        normalized_titles: set[str] = set()
        for story_index, story in enumerate(stories):
            story_context = f"{edition_date} story {story_index + 1}"
            if not isinstance(story, dict):
                raise ValueError(f"{story_context}: must be an object")
            for key, maximum in (
                ("title", 300),
                ("category", 80),
                ("status", 120),
                ("summary", 2000),
                ("body", 20000),
            ):
                _required_text(story, key, context=story_context, maximum=maximum)
            if "why" in story:
                _required_text(story, "why", context=story_context, maximum=3000)
            normalized = re.sub(r"\W+", "", story["title"].casefold())
            if normalized in normalized_titles:
                raise ValueError(f"{story_context}: duplicate headline")
            normalized_titles.add(normalized)
            sources = story.get("sources")
            if not isinstance(sources, list) or not sources:
                raise ValueError(f"{story_context}: missing source links")
            source_urls: set[str] = set()
            for source_index, source in enumerate(sources):
                source_context = f"{story_context} source {source_index + 1}"
                if not isinstance(source, dict):
                    raise ValueError(f"{source_context}: must be an object")
                label = _required_text(source, "label", context=source_context, maximum=120)
                if label.casefold() in {"source", "link", "read more"}:
                    raise ValueError(f"{source_context}: source label must name the publisher")
                url = safe_https_url(source.get("url"), context=source_context)
                if url in source_urls:
                    raise ValueError(f"{source_context}: duplicate source URL")
                source_urls.add(url)
        if edition_date == TODAY:
            today_edition = edition
    if require_today and today_edition is None:
        raise ValueError(f"No editorial edition for {TODAY}")
    return data


def load_archive(path: Path = Path("public/editions.json")) -> tuple[bytes, list[dict]]:
    raw = path.read_bytes()
    if len(raw) > MAX_ARCHIVE_BYTES:
        raise ValueError("Archive is too large")
    return raw, validate_archive(json.loads(raw), require_today=False)


def _clean_text(value: str, maximum: int) -> str:
    value = re.sub(r"[\x00-\x1f\x7f]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()[:maximum]


def collect_feed(url: str) -> list[dict]:
    try:
        root = ET.fromstring(fetch_bytes(url))
        rows = []
        for item in root.findall(".//item") + root.findall(".//{*}entry"):
            title = item.findtext("{*}title")
            link = item.find("{*}link")
            published = item.findtext("{*}pubDate") or item.findtext("{*}published") or item.findtext("{*}updated")
            candidate_url = (link.get("href") or link.text) if link is not None else None
            if not (title and candidate_url and published):
                continue
            try:
                stamp = parsedate_to_datetime(published)
            except (TypeError, ValueError):
                stamp = datetime.fromisoformat(published.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - stamp
            if timedelta(0) <= age <= timedelta(hours=24):
                rows.append(
                    {
                        "title": _clean_text(title, 300),
                        "url": safe_https_url(candidate_url, context="candidate"),
                        "published": stamp.isoformat(),
                        "feed": url,
                    }
                )
        return rows
    except (ET.ParseError, OSError, ValueError, urllib.error.URLError) as error:
        print(f"Feed failed: {url}: {error}", file=sys.stderr)
        return []


def collect_candidates() -> int:
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(FEEDS))) as pool:
        rows = [row for batch in pool.map(collect_feed, FEEDS) for row in batch]
    unique = {row["url"]: row for row in rows if row["title"] and row["url"]}
    payload = {
        "date": TODAY,
        "warning": "UNVERIFIED CANDIDATES — verify every claim and source before publication.",
        "unverified_candidates": list(unique.values()),
    }
    Path("candidates.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Collected {len(unique)} unverified candidates")
    return 0 if unique else 1


def verify_assets(*, attempts: int, delay: int, base_url: str) -> int:
    base_url = safe_https_url(base_url.rstrip("/"), context="live base URL")
    expected = {}
    for asset in PUBLIC_ASSETS:
        local = Path("public", asset).read_bytes()
        if asset == "editions.json":
            validate_archive(json.loads(local), require_today=False)
        expected[asset] = hashlib.sha256(local).hexdigest()
    for attempt in range(1, attempts + 1):
        mismatches = []
        nonce = int(time.time())
        for asset, digest in expected.items():
            try:
                live = fetch_bytes(f"{base_url}/{asset}?check={nonce}", limit=MAX_ARCHIVE_BYTES)
                if hashlib.sha256(live).hexdigest() != digest:
                    mismatches.append(f"{asset}: content mismatch")
            except Exception as error:
                mismatches.append(f"{asset}: {error}")
        if not mismatches:
            print("Live deployment atomically matches index, CSS, JavaScript, and archive")
            return 0
        print(f"Verification attempt {attempt}/{attempts}: {'; '.join(mismatches)}", file=sys.stderr)
        if attempt < attempts:
            time.sleep(delay)
    print("Live deployment does not match the repository", file=sys.stderr)
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("collect")
    validate = subparsers.add_parser("validate")
    validate.add_argument("--require-today", action="store_true")
    verify = subparsers.add_parser("verify-assets")
    verify.add_argument("--attempts", type=int, default=12)
    verify.add_argument("--delay", type=int, default=30)
    verify.add_argument("--base-url", default=os.environ.get("LIVE_BASE_URL", "https://tech-signal.onrender.com"))
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "collect":
            return collect_candidates()
        if args.command == "validate":
            _, archive = load_archive()
            validate_archive(archive, require_today=args.require_today)
            print(f"Validated {len(archive)} editions")
            return 0
        if not 1 <= args.attempts <= 60 or not 0 <= args.delay <= 300:
            raise ValueError("Attempts or delay outside safe bounds")
        return verify_assets(attempts=args.attempts, delay=args.delay, base_url=args.base_url)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"Validation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
