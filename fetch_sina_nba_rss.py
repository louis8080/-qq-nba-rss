#!/usr/bin/env python3
"""Fetch Sina Sports NBA mobile channel and generate RSS 2.0 XML (sina_nba.xml)."""

from __future__ import annotations

import datetime as dt
import email.utils
import html
import os
import re
import urllib.request
import xml.etree.ElementTree as ET

CHANNEL_URL = "https://sports.sina.cn/nba/"
OUT_PATH = os.environ.get("OUT_PATH", "sina_nba.xml")
MAX_ITEMS = int(os.environ.get("MAX_ITEMS", "150"))

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
    ),
    "Referer": "https://sports.sina.cn/nba/",
}

TZ_CST = dt.timezone(dt.timedelta(hours=8))


def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", "replace")


def parse_pub_date(raw: str | None) -> tuple[dt.datetime, str]:
    if raw:
        s = raw.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S%z"):
            try:
                parsed = dt.datetime.strptime(s, fmt)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=TZ_CST)
                return parsed.astimezone(TZ_CST), email.utils.format_datetime(parsed.astimezone(TZ_CST))
            except ValueError:
                pass
        try:
            parsed = email.utils.parsedate_to_datetime(s)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=TZ_CST)
            return parsed.astimezone(TZ_CST), email.utils.format_datetime(parsed.astimezone(TZ_CST))
        except (TypeError, ValueError):
            pass
    now = dt.datetime.now(TZ_CST)
    return now, email.utils.format_datetime(now)


def extract_meta(page_html: str, attr_value: str) -> str:
    patterns = [
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(attr_value)}["\'][^>]+content=["\']([^"\']*)["\']',
        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(attr_value)}["\']',
    ]
    for pat in patterns:
        m = re.search(pat, page_html, re.I)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def load_existing(path: str) -> dict[str, dict]:
    existing: dict[str, dict] = {}
    if not os.path.exists(path):
        return existing
    try:
        tree = ET.parse(path)
        root = tree.getroot()
        for el in root.findall("./channel/item"):
            link = (el.findtext("link") or "").strip()
            guid = (el.findtext("guid") or link).strip()
            title = (el.findtext("title") or "").strip()
            if not link or not title:
                continue
            pub_dt, pub_rfc = parse_pub_date(el.findtext("pubDate"))
            existing[link] = {
                "id": guid,
                "title": title,
                "link": link,
                "author": (el.findtext("author") or "新浪体育NBA").strip(),
                "pub_dt": pub_dt,
                "pub_rfc": pub_rfc,
                "description": (el.findtext("description") or "").strip(),
            }
    except Exception as exc:
        print(f"Warning: failed to load existing {path}: {exc}")
    return existing


def scrape_channel() -> list[tuple[str, str]]:
    page_html = fetch_html(CHANNEL_URL)
    matches = re.findall(r'<a[^>]+href="(https://sports\.sina\.cn/nba/[^"]+)"[^>]*>(.*?)</a>', page_html, re.S)
    seen: set[str] = set()
    entries: list[tuple[str, str]] = []
    for raw_url, inner in matches:
        url = raw_url.split("?")[0].strip()
        if url in seen or not url.endswith(".html"):
            continue
        title_m = re.search(r"<h[234][^>]*>(.*?)</h[234]>", inner, re.S)
        raw_title = title_m.group(1) if title_m else inner
        title = html.unescape(re.sub(r"<[^>]+>", " ", raw_title))
        title = re.sub(r"\s+", " ", title).strip()
        if len(title) < 6:
            continue
        seen.add(url)
        entries.append((title, url))
    return entries


def build_article_item(title: str, url: str) -> dict:
    pub_raw = ""
    author = "新浪体育NBA"
    summary = ""
    img = ""
    try:
        art_html = fetch_html(url)
        pub_raw = extract_meta(art_html, "article:published_time")
        img = extract_meta(art_html, "og:image")
        if img.startswith("//"):
            img = "https:" + img
        summary = extract_meta(art_html, "description") or extract_meta(art_html, "og:description")
        author = extract_meta(art_html, "author") or author
    except Exception as exc:
        print(f"Warning: failed to fetch detail {url}: {exc}")

    # Fallback to date in URL path if article:published_time is unavailable
    if not pub_raw:
        m = re.search(r"/(\d{4}-\d{2}-\d{2})/", url)
        if m:
            pub_raw = f"{m.group(1)} 00:00:00"

    pub_dt, pub_rfc = parse_pub_date(pub_raw)
    desc_parts = []
    if img:
        desc_parts.append(f'<p><img src="{html.escape(img)}" /></p>')
    if summary:
        desc_parts.append(f"<p>{html.escape(summary)}</p>")
    if not desc_parts:
        desc_parts.append(f"<p>{html.escape(title)}</p>")

    id_match = re.search(r"detail-([a-z0-9]+)\.d\.html", url)
    guid = id_match.group(1) if id_match else url

    return {
        "id": guid,
        "title": title,
        "link": url,
        "author": author,
        "pub_dt": pub_dt,
        "pub_rfc": pub_rfc,
        "description": "".join(desc_parts),
    }


def extract_items() -> list[dict]:
    items_map = load_existing(OUT_PATH)
    entries = scrape_channel()
    if not entries and not items_map:
        raise RuntimeError("No articles found on Sina Sports NBA channel")

    new_count = 0
    for title, url in entries:
        if url in items_map:
            continue
        items_map[url] = build_article_item(title, url)
        new_count += 1

    items = sorted(items_map.values(), key=lambda x: x["pub_dt"], reverse=True)[:MAX_ITEMS]
    print(f"Fetched {len(entries)} listings ({new_count} new), kept {len(items)} items")
    return items


def build_rss(items: list[dict]) -> str:
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "新浪体育 - NBA频道"
    ET.SubElement(channel, "link").text = CHANNEL_URL
    ET.SubElement(channel, "description").text = "新浪体育 NBA 频道实时新闻聚合 RSS"
    ET.SubElement(channel, "language").text = "zh-cn"
    ET.SubElement(channel, "lastBuildDate").text = email.utils.format_datetime(dt.datetime.now(TZ_CST))

    for it in items:
        el = ET.SubElement(channel, "item")
        ET.SubElement(el, "title").text = it["title"]
        ET.SubElement(el, "link").text = it["link"]
        guid = ET.SubElement(el, "guid", isPermaLink="false")
        guid.text = it["id"]
        ET.SubElement(el, "author").text = it["author"]
        ET.SubElement(el, "pubDate").text = it["pub_rfc"]
        ET.SubElement(el, "description").text = it["description"]

    ET.indent(rss, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(rss, encoding="unicode")


if __name__ == "__main__":
    articles = extract_items()
    xml_text = build_rss(articles)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(xml_text)
    print(f"Generated {OUT_PATH} with {len(articles)} items")
