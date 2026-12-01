#!/usr/bin/env python3
"""YMK-011: 文章頁版權標記改新品牌名，並補 BlogPosting + BreadcrumbList JSON-LD。

範圍只限 articles/*.html。可重複執行（冪等）：已有標記 `<!-- YMK-011 article schema -->`
的檔案不會再插入 schema，舊名取代亦只會取代尚存的字串。
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = ROOT / "articles"

SITE = "https://smartrealm.vercel.app"
ORG_NAME = "靈動智境人工智能 SMART REALM AI"
IMAGE = f"{SITE}/images/og-image.jpg"
MARKER = "<!-- YMK-011 article schema -->"
HOME_NAME = {"zh-Hant": "首頁", "zh-Hans": "首页", "en": "Home", "pt": "Início"}

LD_RE = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)
OLD_AUTHOR = '"author": {"@type": "Organization", "name": "山中田 Yamanakada"}'
NEW_AUTHOR = ('"author": {"@type": "Organization", "name": "%s", "url": "%s"}' % (ORG_NAME, SITE))
OLD_PUB = '"publisher": {"@type": "Organization", "name": "山中田 Yamanakada"'


def replace_brand(text: str) -> str:
    """Task A：版權註解 / meta / 既有 Article JSON-LD 的舊名取代。

    參數 text：整頁 HTML。回傳：取代後 HTML。
    """
    # 實際註解格式為 "(C) 日期 山中田 | CC BY"，故匹配 "山中田 | CC BY"
    text = text.replace("山中田 | CC BY", f"{ORG_NAME} | CC BY")
    text = text.replace("山中田 (inari-kira-isla.github.io)", f"{ORG_NAME} (smartrealm.vercel.app)")

    def fix_block(m: re.Match[str]) -> str:
        block = m.group(0)
        if '"@type": "Article"' not in block and '"@type": "BlogPosting"' not in block:
            return block
        block = block.replace(OLD_AUTHOR, NEW_AUTHOR)
        block = block.replace(OLD_PUB, f'"publisher": {{"@type": "Organization", "name": "{ORG_NAME}"')
        return block

    return LD_RE.sub(fix_block, text)


def build_schema(text: str, name: str) -> tuple[str | None, str]:
    """Task B：組出新 JSON-LD 區塊。回傳 (區塊字串或 None, 跳過原因)。"""
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    desc = re.search(r'<meta name="description" content="(.*?)">', text, re.S)
    canon = re.search(r'<link rel="canonical" href="(.*?)"', text)
    lang = re.search(r'<html lang="([^"]+)"', text)
    date = re.match(r"\d{4}-\d{2}-\d{2}", name)
    if not (title and desc and canon and lang and date):
        return None, "missing title/description/canonical/lang/date"
    t = html.unescape(title.group(1)).strip()
    if " | " in t:
        t = t[: t.rindex(" | ")].strip()
    if len(t) > 110:
        t = t[:109].rstrip() + "…"
    url = canon.group(1)
    org = {"@type": "Organization", "@id": f"{SITE}/#organization", "name": ORG_NAME, "url": SITE}
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "@id": url + "#article",
                "headline": t,
                "description": html.unescape(desc.group(1)),
                "inLanguage": lang.group(1),
                "datePublished": date.group(0),
                "dateModified": date.group(0),
                "url": url,
                "mainEntityOfPage": url,
                "image": IMAGE,
                "author": dict(org),
                "publisher": {**org, "logo": {"@type": "ImageObject", "url": IMAGE}},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1,
                     "name": HOME_NAME.get(lang.group(1), "Home"), "item": SITE + "/"},
                    {"@type": "ListItem", "position": 2, "name": t, "item": url},
                ],
            },
        ],
    }
    # 檔內已有 Article/BlogPosting JSON-LD 者，不重複加 BlogPosting，只補 BreadcrumbList
    if re.search(r'"@type":\s*"(Article|BlogPosting)"', text):
        graph["@graph"] = graph["@graph"][1:]
    body = json.dumps(graph, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'{MARKER}\n<script type="application/ld+json">\n{body}\n</script>\n', ""


def insert_schema(text: str, block: str) -> str:
    """插在 <head> 內最後一個 ld+json 的 </script> 之後；無則放 </head> 前。"""
    head_end = text.index("</head>")
    last = None
    for m in LD_RE.finditer(text, 0, head_end):
        last = m
    if last:
        pos = last.end()
        # 吃掉緊接的換行，區塊自帶換行
        if text[pos : pos + 1] == "\n":
            pos += 1
        return text[:pos] + block + text[pos:]
    return text[:head_end] + block + text[head_end:]


def main() -> int:
    changed = marked = 0
    skipped: list[tuple[str, str]] = []
    for path in sorted(ARTICLES.glob("*.html")):
        orig = path.read_text(encoding="utf-8")
        text = replace_brand(orig)
        if MARKER not in text:
            block, why = build_schema(text, path.name)
            if block is None:
                skipped.append((path.name, why))
            else:
                text = insert_schema(text, block)
                marked += 1
        if text != orig:
            path.write_text(text, encoding="utf-8")
            changed += 1
    print(f"changed={changed} newly_marked={marked} skipped={len(skipped)}")
    for n, w in skipped:
        print("SKIP", n, w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
