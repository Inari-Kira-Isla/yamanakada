"""重建 feed.xml（RSS 2.0）：由 articles/ 入面嘅繁體中文文章自動生成。

用法：python3 scripts/build_feed.py
- 收 articles/ 入面 <html lang="zh-Hant"> 嘅文章，同 tutorials/categories.json 登記嘅教學頁
  （feed 頻道語言係 zh-Hant）
- 標題、摘要、網址全部由文章本身讀取（<title>、meta description、canonical），唔會自己作
- 發佈日期取檔名開頭 YYYY-MM-DD
- 新到舊排序；可重複執行
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://smartrealm.vercel.app"
MACAU = timezone(timedelta(hours=8))


def read_article(path: Path) -> dict[str, str] | None:
    """讀一篇文章嘅標題、摘要、網址、日期；唔係繁中或缺資料就回傳 None。"""
    s = path.read_text(encoding="utf-8")
    if 'lang="zh-Hant"' not in s[:300]:
        return None
    title = re.search(r"<title>(.*?)</title>", s, re.S)
    desc = re.search(r'<meta name="description" content="([^"]*)"', s)
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', s)
    date = re.match(r"(\d{4}-\d{2}-\d{2})_", path.name)
    if not (title and desc and canon and date):
        return None
    t = html.unescape(title.group(1)).strip()
    t = t.rsplit(" | ", 1)[0] if " | " in t else t   # 去走「 | 公司名」尾綴
    return {"title": t, "desc": html.unescape(desc.group(1)), "url": canon.group(1), "date": date.group(1)}


def read_tutorials() -> list[dict[str, str]]:
    """由 tutorials/categories.json 讀教學頁清單；摘要取該頁 meta description（讀唔到就跳過）。"""
    cats = json.loads((ROOT / "tutorials" / "categories.json").read_text(encoding="utf-8"))
    out = []
    for c in cats["categories"]:
        for t in c.get("tutorials", []):
            page = ROOT / t["url"].strip("/") / "index.html"
            if not page.exists():
                continue
            desc = re.search(r'<meta name="description" content="([^"]*)"', page.read_text(encoding="utf-8"))
            if desc:
                out.append({"title": t["title"], "desc": html.unescape(desc.group(1)), "url": SITE + t["url"], "date": t["date"]})
    return out


def build() -> int:
    """生成 feed.xml，回傳項目數目。"""
    items = [a for p in sorted((ROOT / "articles").glob("*.html")) if (a := read_article(p))]
    items += read_tutorials()
    items.sort(key=lambda a: (a["date"], a["url"]), reverse=True)
    rows = []
    for a in items:
        pub = format_datetime(datetime.fromisoformat(a["date"]).replace(hour=9, tzinfo=MACAU))
        rows.append(
            "    <item>\n"
            f"      <title>{escape(a['title'])}</title>\n"
            f"      <link>{escape(a['url'])}</link>\n"
            f"      <guid isPermaLink=\"true\">{escape(a['url'])}</guid>\n"
            f"      <description>{escape(a['desc'])}</description>\n"
            f"      <pubDate>{pub}</pubDate>\n"
            "    </item>"
        )
    now = format_datetime(datetime.now(MACAU).replace(microsecond=0))
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        "    <title>靈動智境人工智能 SMART REALM AI</title>\n"
        f"    <link>{SITE}</link>\n"
        "    <description>澳門本地 AI 落地應用資訊平台</description>\n"
        "    <language>zh-Hant</language>\n"
        f"    <lastBuildDate>{now}</lastBuildDate>\n"
        f'    <atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(rows) + ("\n" if rows else "")
        + "  </channel>\n</rss>\n"
    )
    (ROOT / "feed.xml").write_text(xml, encoding="utf-8")
    return len(items)


if __name__ == "__main__":
    print("feed items:", build())
