#!/usr/bin/env python3
"""Fetch Tencent News NBA channel feed and generate RSS 2.0 XML (nba.xml)."""

from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET

API_URL = "https://i.news.qq.com/web_feed/getPCList"
CHANNEL_ID = "news_news_nba"
CHANNEL_URL = "https://news.qq.com/ch/nba"
MAX_PAGES = int(os.environ.get("MAX_PAGES", "5"))
OUT_PATH = os.environ.get("OUT_PATH", "nba.xml")

HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://news.qq.com/",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
}

TZ_CST = dt.timezone(dt.timedelta(hours=8))


def fetch_page(flush_num: int) -> list[dict]:
    payload = {
        "base_req": {"from": "pc"},
        "forward": "2",
        "qimei36": "1_2_3",
        "device_id": "1_2_3",
        "flush_num": flush_num,
        "channel_id": CHANNEL_ID,
        "item_count": 30,
        "is_local_chlid": "",
    }
    req = urllib.request.Request(API_URL, data=json.dumps(payload).encode("utf-8"), headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("code") != 0:
        raise RuntimeError(f"API error on flush {flush_num}: {data}")
    return data.get("data") or []


def parse_pub_date(raw: str | None) -> tuple[dt.datetime, str]:
    if raw:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                parsed = dt.datetime.strptime(raw.strip(), fmt).replace(tzinfo=TZ_CST)
                return parsed, email.utils.format_datetime(parsed)
            except ValueError:
                pass
    now = dt.datetime.now(TZ_CST)
    return now, email.utils.format_datetime(now)


def extract_items() -> list[dict]:
    seen: set[str] = set()
    items: list[dict] = []

    def add_item(raw: dict) -> None:
        title = (raw.get("title") or "").strip()
        link = (raw.get("link_info", {}).get("url") or raw.get("url") or "").strip()
        if not title or not link:
            return
        # Skip ads or non-article entries
        if raw.get("articletype") == "ad" or "adChannelId" in link and not raw.get("id"):
            return
        aid = str(raw.get("id") or link)
        if aid in seen:
            return
        seen.add(aid)

        pub_dt, pub_rfc = parse_pub_date(raw.get("publish_time"))
        author = (
            raw.get("media_info", {}).get("chl_name")
            or raw.get("source")
            or "腾讯新闻NBA"
        ).strip()
        abstract = (raw.get("abstract") or raw.get("desc") or "").strip()
        img = (
            raw.get("pic_info", {}).get("big_img", [None])[0]
            or raw.get("pic_info", {}).get("share_img")
            or ""
        )
        desc_parts = []
        if img:
            desc_parts.append(f'<p><img src="{html.escape(img)}" /></p>')
        if abstract:
            desc_parts.append(f"<p>{html.escape(abstract)}</p>")
        if not desc_parts:
            desc_parts.append(f"<p>{html.escape(title)}</p>")

        items.append(
            {
                "id": aid,
                "title": title,
                "link": link,
                "author": author,
                "pub_dt": pub_dt,
                "pub_rfc": pub_rfc,
                "description": "".join(desc_parts),
            }
        )

    for page in range(1, MAX_PAGES + 1):
        for entry in fetch_page(page):
            if isinstance(entry.get("sub_item"), list):
                for sub in entry["sub_item"]:
                    add_item(sub)
            else:
                add_item(entry)

    items.sort(key=lambda x: x["pub_dt"], reverse=True)
    return items


def build_rss(items: list[dict]) -> str:
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "腾讯新闻 - NBA频道"
    ET.SubElement(channel, "link").text = CHANNEL_URL
    ET.SubElement(channel, "description").text = "腾讯网 NBA 频道实时新闻聚合 RSS"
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
