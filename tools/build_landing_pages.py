#!/usr/bin/env python3
"""官網商業頁生成器（只用 Python 3 標準庫）。

讀 `data/services.json`（服務人手正本）、`data/portfolio.json`（公開作品）、`data/templates.json`（公開模版）
——後兩個都由私人白名單 build 輸出複製，唔准手改——同 `tools/site_nav.json`（導覽正本），生成：
    services/index.html               服務總覽
    services/<slug>/index.html        每項服務細頁
    pricing/index.html                收費頁（套餐＋單項加購；未定價格嘅格保留 TODO-PRICE 註解）
    works/index.html                  作品列表（0 件＝空狀態，noindex、唔入 sitemap）
    works/<slug>/index.html           每件作品頁（0 件時唔出）
    templates/index.html              模版庫（網站風格／漫畫風格／短片模版三類；讀 data/templates.json）
    index.html   三組首頁 marker（SERVICES-ENTRY／WORKS-FEATURED／TEMPLATES-ENTRY）＋ data-lp-fonts 字體連結；
                 marker 唔齊就印「home markers not found; home not touched」，首頁唔郁
    about.html   三組 marker（SITE-SHELL-HEAD／SITE-NAV／SITE-FOOTER）：統一導覽同頁尾，正文唔郁（LP-09）
    sitemap.xml  <!-- LANDING-START -->…<!-- LANDING-END --> 區塊
    llms.txt     # LANDING-START…# LANDING-END 區塊

設計重點：
    - 冪等：同一份資料連跑兩次，第二次唔會改任何檔（排序固定、唔寫今日日期、內容一樣就唔寫檔）。
    - 只改自己嘅檔同 marker 區塊；共用檔 marker 以外內容一個字都唔郁。
    - 每頁只下載用到嘅顯示字：生成器收集頁面顯示字（標題、按鈕、對白泡等），
      用 Google Fonts `text=` 子集載入 Chiron Hei HK 900＋Anton。
    - 零外部 script、零 iframe、零追蹤；符合現有 CSP。

用法：
    python3 tools/build_landing_pages.py            # 生成／更新
    python3 tools/build_landing_pages.py --check    # 只比對唔寫檔；有差異 exit 1
    python3 tools/build_landing_pages.py --release  # 上線閘：pricing_mode=todo 仍有未定價 → exit 1
    # 本機試版面（唔郁 repo）：用另一份 portfolio，輸出去 repo 以外嘅資料夾
    python3 tools/build_landing_pages.py --portfolio /path/test-portfolio.json --out /tmp/site-preview
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

# ── 基本常數 ──────────────────────────────────────────────
ROOT: Path = Path(__file__).resolve().parent.parent  # repo 根目錄
SITE: str = "https://smartrealm.vercel.app"  # 正式網址（canonical 以此為準）
ORG_ID: str = f"{SITE}/#organization"  # 首頁 JSON-LD 公司實體嘅固定 @id
SERVICES_JSON: Path = ROOT / "data" / "services.json"
NAV_JSON: Path = ROOT / "tools" / "site_nav.json"
PORTFOLIO_JSON: Path = ROOT / "data" / "portfolio.json"
TEMPLATES_JSON: Path = ROOT / "data" / "templates.json"
SITEMAP: Path = ROOT / "sitemap.xml"
LLMS: Path = ROOT / "llms.txt"

# 生成檔頭標記（check_landing.py 靠佢認新頁；只刪帶呢個標記嘅檔）
GENERATED_COMMENT: str = (
    "<!-- generated:build_landing_pages — 唔好手改，改 data/*.json 再跑 tools/build_landing_pages.py -->"
)
# 現站每頁第一個 script：舊 GitHub Pages 網址轉去 Vercel（官網規則：要保留）
MOVE_SCRIPT: str = (
    "<script>/* smartrealm-move */if(/github\\.io$/.test(location.hostname))"
    "{location.replace('https://smartrealm.vercel.app'+location.pathname.replace(/^\\/yamanakada/,'')"
    "+location.search+location.hash)}</script>"
)
# 分頁小圖示：data: SVG（CSP img-src 已准 data:），唔使多一個檔
FAVICON: str = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Crect width='32' height='32' fill='%23F6F5F1'/%3E%3Crect x='3' y='3' width='12' height='26' "
    "fill='none' stroke='%23111' stroke-width='3'/%3E%3Crect x='17' y='3' width='12' height='12' "
    "fill='%23245CFF'/%3E%3C/svg%3E"
)
FONT_FAMILIES: str = "family=Anton&family=Chiron+Hei+HK:wght@900&display=swap"
OG_IMAGE: str = f"{SITE}/images/og-image.jpg"
AREA_SERVED: list[dict[str, str]] = [  # 只用首頁 JSON-LD 已有嘅地區，唔加新地區
    {"@type": "Place", "name": "澳門特別行政區"},
    {"@type": "Place", "name": "粵港澳大灣區"},
]
# 黑格速度線（裝飾）：由中心放射
SPEED_LINES: str = (
    '<svg class="lp-speed" viewBox="0 0 800 400" preserveAspectRatio="none" aria-hidden="true" focusable="false"><g>'
    + "".join(
        f'<line x1="400" y1="200" x2="{x}" y2="{y}"/>'
        for x, y in ((0, 0), (120, 0), (260, 0), (540, 0), (690, 0), (800, 60), (800, 220),
                     (800, 360), (620, 400), (180, 400), (0, 330), (0, 160))
    )
    + "</g></svg>"
)

# 用顯示字體（Chiron Hei HK／Anton）嘅元素：標籤名或 class（對應 assets/landing.css）
DISPLAY_TAGS: frozenset[str] = frozenset({"h1", "h2", "h3", "summary"})
DISPLAY_CLASSES: frozenset[str] = frozenset({
    "lp-bubble", "lp-cap", "lp-btn", "lp-more", "lp-sfx", "lp-nav__links", "lp-nav__menu",
    "lp-mark", "lp-footer__name", "lp-cta__mail", "lp-cta__end", "lp-tier", "lp-wempty__big",
})
CSS_DISPLAY_TEXT: str = "Q"  # CSS content 產生嘅顯示字（FAQ 嘅「Q」字頭）
VOID_TAGS: frozenset[str] = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input",
                                       "link", "meta", "source", "track", "wbr"})

E = html.escape  # 所有動態文字輸出前都經呢個轉義


# ── 讀資料 ────────────────────────────────────────────────
def load_json(path: Path) -> Any:
    """以 UTF-8 讀 JSON 檔。

    Args:
        path: 檔案路徑。
    Returns:
        解析後嘅資料。
    """
    return json.loads(path.read_text(encoding="utf-8"))


def sitemap_locs(text: str) -> list[str]:
    """抽出 sitemap 全部 <loc>（百分號解碼後）。

    Args:
        text: sitemap.xml 內容。
    Returns:
        網址清單。
    """
    return [urllib.parse.unquote(html.unescape(m)) for m in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text)]


def page_title_of(url_path: str) -> str:
    """讀本機頁面 <title>，去走尾部「| 靈動智境」，用嚟做相關教學連結文字。

    Args:
        url_path: 根相對路徑，例如 /tutorials/ai-brand-film/。
    Returns:
        頁面標題；讀唔到就回傳路徑本身。
    """
    f = ROOT / url_path.strip("/") / "index.html"
    if not f.is_file():
        return url_path
    m = re.search(r"<title>([^<]+)</title>", f.read_text(encoding="utf-8"))
    if not m:
        return url_path
    return re.sub(r"\s*[|｜]\s*靈動智境.*$", "", html.unescape(m.group(1)).strip())


def validate(data: dict[str, Any], nav: dict[str, Any], locs: set[str]) -> list[str]:
    """檢查 services.json／site_nav.json 嘅基本規則（唔過就唔生成）。

    Args:
        data: services.json 內容。
        nav: site_nav.json 內容。
        locs: sitemap 現有網址（解碼後）。
    Returns:
        錯誤訊息清單；空清單＝通過。
    """
    errs: list[str] = []
    if data.get("schema") != "smartrealm.services/v1":
        errs.append("services.json schema 應為 smartrealm.services/v1")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("updated", ""))):
        errs.append("services.json 缺 updated（YYYY-MM-DD），sitemap lastmod 要用")
    if data.get("pricing_mode") not in ("todo", "quote", "priced"):
        errs.append("pricing_mode 只可以係 todo／quote／priced")
    if "@" not in str(data.get("contact", {}).get("email", "")):
        errs.append("contact.email 未填")
    slugs: list[str] = []
    for s in data.get("services", []):
        slug = s.get("slug", "")
        slugs.append(slug)
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            errs.append(f"slug 格式錯：{slug!r}")
        for key in ("name", "title", "description", "short", "summary", "deliverables", "steps", "for_whom", "faq"):
            if not s.get(key):
                errs.append(f"{slug}：缺 {key}")
        if not s.get("tiers"):
            errs.append(f"{slug}：缺 tiers（收費頁要用）")
        tier_ids = [t.get("id") for t in s.get("tiers", [])]
        if len(tier_ids) != len(set(tier_ids)):
            errs.append(f"{slug}：tiers id 重複")
        for t in s.get("tiers", []):
            p = t.get("price")
            if p is not None and (isinstance(p, bool) or not isinstance(p, int) or p <= 0):
                errs.append(f"{slug}/{t.get('id')}：price 只可以係 null 或正整數")
            for key in ("id", "name", "includes", "unit"):
                if not t.get(key):
                    errs.append(f"{slug}/{t.get('id')}：tier 缺 {key}")
        for url in s.get("related_tutorials", []):
            if f"{SITE}{url}" not in locs:
                errs.append(f"{slug}：related_tutorials {url} 唔喺 sitemap（只准連已上線頁）")
    if len(slugs) != len(set(slugs)):
        errs.append("services slug 重複")
    addon_ids = [a.get("id") for a in data.get("addons", [])]
    if len(addon_ids) != len(set(addon_ids)):
        errs.append("addons id 重複")
    for a in data.get("addons", []):
        p = a.get("price")
        if p is not None and (isinstance(p, bool) or not isinstance(p, int) or p <= 0):
            errs.append(f"addon/{a.get('id')}：price 只可以係 null 或正整數")
        for key in ("id", "name", "desc", "unit"):
            if not a.get(key):
                errs.append(f"addon/{a.get('id')}：缺 {key}")
    pr = data.get("pricing", {})
    for key in ("title", "description", "h1", "lead", "bubble", "quote_label", "todo_label", "tier_lead",
                "addons_title", "addons_lead", "payment_title", "payment_lines", "process_title", "faq"):
        if not pr.get(key):
            errs.append(f"pricing：缺 {key}")
    for c in data.get("overview", {}).get("chain", []):
        if c.get("service") not in slugs:
            errs.append(f"overview.chain 指向未知服務：{c.get('service')}")
    for group in ("links", "resources"):
        for link in nav.get(group, []):
            if not str(link.get("href", "")).startswith("/"):
                errs.append(f"site_nav {group}：href 要用根相對路徑：{link.get('href')}")
    for link in nav.get("related", []):  # 頁尾「相關網站」：外站，一律 https
        if not str(link.get("href", "")).startswith("https://"):
            errs.append(f"site_nav related：href 要用 https 完整網址：{link.get('href')}")
    return errs


# ── 作品資料（data/portfolio.json，schema smartrealm.portfolio/v1）──────────
# 規則同私人 repo 嘅 index/public_rules.py 一致；呢度再驗一次（fail-closed：任何一項唔過就成個唔生成）
PORTFOLIO_SCHEMA: str = "smartrealm.portfolio/v1"
WORK_KEYS_REQUIRED: frozenset[str] = frozenset({"slug", "title", "summary", "category", "services", "date", "stage"})
WORK_KEYS_OPTIONAL: frozenset[str] = frozenset({"description", "cover", "cover_alt", "link_url", "featured"})
# 分類 → 對應服務頁 slug（分類名用該服務嘅短名顯示）
WORK_CATEGORIES: dict[str, str] = {
    "aeo": "aeo-seo-geo", "website": "brand-website", "video": "short-video",
    "platform": "platform-design", "content": "content-site",
}
WORK_STAGES: dict[str, str] = {"delivered": "已完成", "in_progress": "製作中"}
WORK_MAX_LEN: dict[str, int] = {"slug": 40, "title": 40, "summary": 120, "cover_alt": 80}
WORK_DESC_MAX: tuple[int, int] = (3, 300)  # 最多幾段、每段最多幾字
# link_url 只准 https＋呢幾個 host（逐個列明，唔做通配）
WORK_LINK_HOSTS: frozenset[str] = frozenset({
    "smartrealm.vercel.app", "www.youtube.com", "youtu.be", "www.instagram.com", "www.facebook.com",
})
COVER_MAX_BYTES: int = 250 * 1024
COVER_SIZE: tuple[int, int] = (1200, 750)  # 闊 × 高（16:10）
# 公開文字唔准出現嘅嘢（防內部資料漏出）：HTML 符號、網址、電郵、本機路徑、控制字元、無來源宣稱詞
WORK_TEXT_DENY: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("HTML 符號", re.compile(r"[<>＜＞]")),
    ("網址", re.compile(r"https?://|www\.|\.vercel\.app|\.github\.io|localhost", re.I)),
    ("電郵", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("本機路徑", re.compile(r"~/|/Users/|[A-Za-z]:\\")),
    ("控制字元", re.compile("[\u0000-\u0009\u000b-\u001f\u007f​-‏‪-‮⁠-⁤﻿]")),
    ("無來源宣稱詞", re.compile(r"首個|唯一|領先|最佳|第一|保證|No\.?\s*1(?![0-9])|[0-9０-９]\s*[%％]", re.I)),
)
WORKS_TUTORIALS: tuple[str, ...] = (  # 空狀態「製作實錄」三個教學連結（要已喺 sitemap）
    "/tutorials/ai-brand-film/", "/tutorials/macao-cartoon-5-steps/", "/tutorials/uni-reel-21-versions/",
)


def jpeg_size(data: bytes) -> tuple[int, int]:
    """由 JPEG SOF 區段讀闊高（純標準庫）。

    Args:
        data: JPEG 檔案內容。
    Returns:
        (闊, 高)。
    Raises:
        ValueError: 唔係合法 JPEG／讀唔到尺寸。
    """
    if data[:2] != b"\xff\xd8":
        raise ValueError("唔係 JPEG")
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise ValueError("JPEG 區段錯")
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg_len = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h = int.from_bytes(data[i + 5:i + 7], "big")
            w = int.from_bytes(data[i + 7:i + 9], "big")
            return w, h
        i += 2 + seg_len
    raise ValueError("JPEG 冇 SOF")


def _text_problems(label: str, value: Any, max_len: int) -> list[str]:
    """檢查一個公開文字欄：要係非空字串、唔超長、冇禁用內容。

    Args:
        label: 錯誤訊息用嘅欄位名。
        value: 欄位值。
        max_len: 最多幾字。
    Returns:
        錯誤清單（只講規則名，唔引原文，防漏出）。
    """
    if not isinstance(value, str) or not value.strip():
        return [f"{label} 要係非空字串"]
    errs = [f"{label} 超過 {max_len} 字"] if len(value) > max_len else []
    errs += [f"{label} 含{name}" for name, rx in WORK_TEXT_DENY if rx.search(value)]
    return errs


def validate_portfolio(pf: Any, service_slugs: set[str], cover_roots: list[Path],
                       today: dt.date | None = None) -> list[str]:
    """檢查 portfolio.json；任何唔合規都回錯（呼叫者會停手，唔寫任何檔）。

    Args:
        pf: portfolio.json 內容。
        service_slugs: services.json 入面嘅服務 slug。
        cover_roots: 搵封面檔嘅根目錄（依次搵 <root>/images/works/<slug>.jpg）。
        today: 「唔可以係未來」用嘅今日（測試可指定）。
    Returns:
        錯誤訊息清單；空＝通過。
    """
    today = today or dt.date.today()
    if not isinstance(pf, dict):
        return ["portfolio.json 頂層要係物件"]
    errs: list[str] = []
    extra_top = set(pf) - {"schema", "revision", "updated", "works"}
    if extra_top:
        errs.append(f"portfolio.json 有未知頂層欄位：{sorted(extra_top)}")
    if pf.get("schema") != PORTFOLIO_SCHEMA:
        errs.append(f"portfolio.json schema 應為 {PORTFOLIO_SCHEMA}")
    rev = pf.get("revision")
    if isinstance(rev, bool) or not isinstance(rev, int) or rev < 0:
        errs.append("revision 要係 ≥0 整數")
    works = pf.get("works")
    if not isinstance(works, list):
        return errs + ["works 要係陣列"]

    def valid_date(v: Any) -> bool:
        if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return False
        try:
            return dt.date.fromisoformat(v) <= today
        except ValueError:
            return False

    upd = pf.get("updated")
    if works and not valid_date(upd):
        errs.append("有作品時 updated 要係 YYYY-MM-DD（唔可以係未來）")
    if not works and upd is not None and not valid_date(upd):
        errs.append("updated 要係 null 或 YYYY-MM-DD")

    slugs: list[str] = []
    for n, w in enumerate(works, 1):
        tag = f"works[{n}]"
        if not isinstance(w, dict):
            errs.append(f"{tag} 要係物件")
            continue
        keys = set(w)
        missing = WORK_KEYS_REQUIRED - keys
        unknown = keys - WORK_KEYS_REQUIRED - WORK_KEYS_OPTIONAL
        if missing:
            errs.append(f"{tag} 缺欄位：{sorted(missing)}")
        if unknown:  # 例如 id／private_note 等內部欄位漏咗出嚟
            errs.append(f"{tag} 有唔准公開嘅欄位：{sorted(unknown)}")
        slug = w.get("slug")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug) \
                or len(slug) > WORK_MAX_LEN["slug"]:
            errs.append(f"{tag} slug 格式錯")
            slug = None
        else:
            slugs.append(slug)
            tag = f"works[{slug}]"
        errs += _text_problems(f"{tag} title", w.get("title"), WORK_MAX_LEN["title"])
        errs += _text_problems(f"{tag} summary", w.get("summary"), WORK_MAX_LEN["summary"])
        desc = w.get("description", [])
        if not isinstance(desc, list) or len(desc) > WORK_DESC_MAX[0]:
            errs.append(f"{tag} description 要係最多 {WORK_DESC_MAX[0]} 段嘅陣列")
        else:
            for k, para in enumerate(desc, 1):
                errs += _text_problems(f"{tag} description[{k}]", para, WORK_DESC_MAX[1])
        if w.get("category") not in WORK_CATEGORIES:
            errs.append(f"{tag} category 只可以係 {'／'.join(WORK_CATEGORIES)}")
        svcs = w.get("services")
        if not isinstance(svcs, list) or not svcs or not all(isinstance(x, str) for x in svcs):
            errs.append(f"{tag} services 要係非空字串陣列")
        else:
            bad = sorted(set(svcs) - service_slugs)
            if bad:
                errs.append(f"{tag} services 有未知服務：{bad}")
            if len(svcs) != len(set(svcs)):
                errs.append(f"{tag} services 重複")
        if not valid_date(w.get("date")):
            errs.append(f"{tag} date 要係 YYYY-MM-DD 而且唔可以係未來")
        if w.get("stage") not in WORK_STAGES:
            errs.append(f"{tag} stage 只可以係 delivered／in_progress")
        if "featured" in w and not isinstance(w["featured"], bool):
            errs.append(f"{tag} featured 要係 true／false")
        link = w.get("link_url")
        if link is not None:
            parts = urllib.parse.urlsplit(link) if isinstance(link, str) else None
            if (parts is None or parts.scheme != "https" or (parts.hostname or "") not in WORK_LINK_HOSTS
                    or parts.username or parts.password or parts.port):
                errs.append(f"{tag} link_url 只准 https 同白名單網站")
        cover = w.get("cover")
        if cover is not None:
            if slug is None or cover != f"/images/works/{slug}.jpg":
                errs.append(f"{tag} cover 只可以係 /images/works/<slug>.jpg 或 null")
            else:
                f = next((r / "images" / "works" / f"{slug}.jpg" for r in cover_roots
                          if (r / "images" / "works" / f"{slug}.jpg").is_file()), None)
                if f is None:
                    errs.append(f"{tag} 封面檔唔存在")
                else:
                    data = f.read_bytes()
                    if len(data) > COVER_MAX_BYTES:
                        errs.append(f"{tag} 封面超過 250KB")
                    try:
                        if jpeg_size(data) != COVER_SIZE:
                            errs.append(f"{tag} 封面尺寸唔係 1200×750")
                    except ValueError:
                        errs.append(f"{tag} 封面唔係合法 JPEG")
            errs += _text_problems(f"{tag} cover_alt", w.get("cover_alt"), WORK_MAX_LEN["cover_alt"])
        elif "cover_alt" in w and w["cover_alt"] not in (None, ""):
            errs.append(f"{tag} 冇封面就唔好有 cover_alt")
    if len(slugs) != len(set(slugs)):
        errs.append("works slug 重複")
    return errs


def sorted_works(pf: dict[str, Any]) -> list[dict[str, Any]]:
    """作品排序：date 新到舊，同日按 slug（同 LP-02 build 一致，確定性）。"""
    by_slug = sorted(pf["works"], key=lambda w: w["slug"])
    return sorted(by_slug, key=lambda w: w["date"], reverse=True)


# ── 共用小工具 ────────────────────────────────────────────
def mailto(contact: dict[str, Any], subject: str) -> str:
    """組 mailto 連結（主題預填、百分號編碼）。

    Args:
        contact: services.json 嘅 contact 欄。
        subject: 電郵主題。
    Returns:
        mailto: 網址（未做 HTML 轉義）。
    """
    return f"mailto:{contact['email']}?subject={urllib.parse.quote(subject, safe='')}"


def service_subject(contact: dict[str, Any], name: str) -> str:
    """某項服務嘅查詢電郵主題。"""
    return contact["subject_service"].replace("{name}", name)


def jsonld_script(obj: Any) -> str:
    """將資料轉成 JSON-LD <script>；`</` 轉義成 `<\\/` 防止提早閉合。

    Args:
        obj: JSON-LD 資料。
    Returns:
        完整 <script type="application/ld+json"> 字串。
    """
    raw = json.dumps(obj, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{raw}\n</script>'


def live_links(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """只留已上線（live=true）嘅連結，避免出 404 連結。"""
    return [i for i in items if i.get("live")]


def nav_live(nav: dict[str, Any], key: str) -> bool:
    """某個導覽頁（例如 pricing）係咪已上線。"""
    return any(i.get("key") == key and i.get("live") for i in nav.get("links", []))


class DisplayTextCollector(HTMLParser):
    """收集用顯示字體顯示嘅文字（決定 Google Fonts `text=` 子集）。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[bool] = []  # 每層元素係咪「顯示字」
        self._skip: int = 0  # <script>/<style> 入面唔收
        self.chars: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        if tag in VOID_TAGS:
            return
        classes = set((dict(attrs).get("class") or "").split())
        inherited = bool(self._stack and self._stack[-1])
        self._stack.append(inherited or tag in DISPLAY_TAGS or bool(classes & DISPLAY_CLASSES))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag not in VOID_TAGS and self._stack:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        if not self._skip and self._stack and self._stack[-1]:
            self.chars.update(ch for ch in data if not ch.isspace())


def font_href(body_html: str) -> str:
    """按頁面實際顯示字組 Google Fonts 網址（字元排序固定 → 冪等）。

    Args:
        body_html: 頁面 <body> 內容。
    Returns:
        fonts.googleapis.com 網址（未做 HTML 轉義）。
    """
    collector = DisplayTextCollector()
    collector.feed(body_html)
    collector.close()
    chars = "".join(sorted(collector.chars | set(CSS_DISPLAY_TEXT)))
    return f"https://fonts.googleapis.com/css2?{FONT_FAMILIES}&text={urllib.parse.quote(chars, safe='')}"


# ── 頁面片段 ──────────────────────────────────────────────
def render_nav(nav: dict[str, Any], active: str, contact: dict[str, Any], has_video: bool,
               shell: bool = False) -> str:
    """頁頭：字標、已上線連結、查詢掣、（有片先出）暫停掣、手機選單。

    Args:
        nav: site_nav.json。
        active: 當前頁 key（加 aria-current）。
        contact: 聯絡資料。
        has_video: 呢頁有冇自動播片。
        shell: True＝舊頁（body 冇 class="lp"）用：元素自己帶 class="lp lp-shell"（見 landing.css 第 21 節）。
    Returns:
        <header> HTML。
    """
    href_mail = E(mailto(contact, contact["subject_general"]))

    def items() -> str:
        out = []
        for link in live_links(nav["links"]):
            cur = ' aria-current="page"' if link["key"] == active else ""
            out.append(f'<li><a href="{E(link["href"])}"{cur}>{E(link["label"])}</a></li>')
        return "".join(out)

    toggle = ('\n    <button class="lp-vidtoggle" type="button" data-lp-video-toggle hidden>暫停影片</button>'
              if has_video else "")
    cls = "lp lp-shell lp-nav" if shell else "lp-nav"
    return f"""<header class="{cls}">
  <div class="lp-container lp-nav__bar">
    <a class="lp-mark" href="/" aria-label="靈動智境 SMART REALM 首頁"><b>SMART REALM</b><span>靈動智境</span></a>
    <ul class="lp-nav__links">{items()}</ul>
    <a class="lp-btn lp-btn--pri lp-btn--sm" href="{href_mail}">查詢服務</a>{toggle}
    <details class="lp-nav__menu">
      <summary>選單</summary>
      <ul>{items()}<li><a href="{href_mail}">查詢服務</a></li></ul>
    </details>
  </div>
</header>"""


def render_breadcrumb(items: list[tuple[str, str | None]]) -> str:
    """可見麵包屑（最後一項係當前頁，冇連結）。

    Args:
        items: [(名稱, 根相對路徑或 None)]。
    Returns:
        <nav> HTML。
    """
    lis = []
    for name, href in items:
        if href:
            lis.append(f'<li><a href="{E(href)}">{E(name)}</a></li>')
        else:
            lis.append(f'<li><span aria-current="page">{E(name)}</span></li>')  # 底色放 span，唔包住分隔符
    return f'<nav aria-label="麵包屑"><ol class="lp-breadcrumb">{"".join(lis)}</ol></nav>'


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict[str, Any]:
    """BreadcrumbList JSON-LD（position 由 1 連續）。

    Args:
        items: [(名稱, 完整網址)]。
    Returns:
        JSON-LD 物件。
    """
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(items, 1)
        ],
    }


def render_steps(steps: list[dict[str, Any]], labels: list[str] | None = None,
                 links: list[str] | None = None, last_more: tuple[str, str] | None = None) -> str:
    """流程條（桌面橫排、手機直排）。

    Args:
        steps: [{"title", "detail"}]。
        labels: 每步標籤文字（預設 01、02…）。
        links: 每步「了解詳情」連結（可選）。
        last_more: 最後一步額外連結 (文字, href)（可選）。
    Returns:
        <ol class="lp-steps"> HTML。
    """
    lis = []
    for i, st in enumerate(steps):
        label = labels[i] if labels else f"{i + 1:02d}"
        more = ""
        if links:
            more = f'<a class="lp-more" href="{E(links[i])}">了解詳情 →</a>'
        elif last_more and i == len(steps) - 1:
            more = f'<a class="lp-more" href="{E(last_more[1])}">{E(last_more[0])}</a>'
        lis.append(f'<li class="lp-step"><span class="lp-label">{E(label)}</span>'
                   f'<h3>{E(st["title"])}</h3><p>{E(st["detail"])}</p>{more}</li>')
    return '<ol class="lp-steps" data-lp-reveal>\n      ' + "\n      ".join(lis) + "\n    </ol>"


def render_chap(title: str, lead: str, heading_id: str | None = None) -> str:
    """章節標題（大標＋一句說明）。"""
    hid = f' id="{E(heading_id)}"' if heading_id else ""
    lead_html = f"<p>{E(lead)}</p>" if lead else ""
    return f'<div class="lp-chap" data-lp-reveal><h2{hid}>{E(title)}</h2>{lead_html}</div>'


def render_cta(contact: dict[str, Any], subject: str, bubble: str, note: str, button: str) -> str:
    """結尾 CTA：「完」字黑格＋對白泡＋大電郵。

    Args:
        contact: 聯絡資料。
        subject: 電郵主題。
        bubble: 對白泡問句。
        note: 掣旁說明。
        button: 主按鈕文字。
    Returns:
        <section> HTML。
    """
    href = E(mailto(contact, subject))
    return f"""<section class="lp-section lp-section--flush lp-cta" id="contact" aria-label="查詢">
  <div class="lp-container">
    <div class="lp-page">
      <div class="lp-panel lp-panel--ink lp-cta__end" data-lp-reveal><b aria-hidden="true">完</b></div>
      <div class="lp-panel lp-cta__body" data-lp-reveal>
        <p class="lp-bubble lp-bubble--pill lp-bubble--tail-down">{E(bubble)}</p>
        <a class="lp-cta__mail" href="{href}">{E(contact["email"])}</a>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{href}">{E(button)}</a><p>{E(note)}</p></div>
      </div>
    </div>
  </div>
</section>"""


def render_footer(nav: dict[str, Any], services: list[dict[str, Any]], contact: dict[str, Any],
                  has_video: bool, shell: bool = False) -> str:
    """頁尾：公司／服務／資源／關於四欄＋授權聲明。

    Args:
        nav: site_nav.json。
        services: 服務清單（已排序）。
        contact: 聯絡資料。
        has_video: 有片就加「AI 輔助生成」說明。
        shell: True＝舊頁用（class="lp lp-shell"）＋加「相關網站」一行（site_nav.json related，同首頁頁尾一致）。
    Returns:
        <footer> HTML。
    """
    co = nav["company"]
    svc = "".join(f'<li><a href="/services/{E(s["slug"])}/">{E(s["nav_name"])}</a></li>' for s in services)
    res = "".join(f'<li><a href="{E(r["href"])}">{E(r["label"])}</a></li>' for r in live_links(nav["resources"]))
    about = next((link for link in nav["links"] if link["key"] == "about"), None)
    about_li = f'<li><a href="{E(about["href"])}">關於靈動智境</a></li>' if about and about.get("live") else ""
    ai_note = ('\n    <p class="lp-footer__related">片段影像由 AI 輔助生成，人物為虛構。</p>' if has_video else "")
    related = live_links(nav.get("related", [])) if shell else []
    if related:
        rel_links = " · ".join(f'<a href="{E(r["href"])}">{E(r["label"])}</a>' for r in related)
        ai_note += f'\n    <p class="lp-footer__related">相關網站：{rel_links}</p>'
    cls = "lp lp-shell lp-footer" if shell else "lp-footer"
    return f"""<footer class="{cls}" id="footer">
  <div class="lp-container">
    <div class="lp-footer__cols">
      <div>
        <h2>公司</h2>
        <p class="lp-footer__name">{E(co["display_name"])}</p>
        <p>{E(co["legal_name"])}</p>
        <p>{E(co["registration"])}</p>
      </div>
      <div>
        <h2>服務</h2>
        <ul><li><a href="/services/">服務總覽</a></li>{svc}</ul>
      </div>
      <div>
        <h2>資源</h2>
        <ul>{res}</ul>
      </div>
      <div>
        <h2>關於</h2>
        <ul>{about_li}<li><a href="{E(mailto(contact, contact["subject_general"]))}">聯絡（電郵）</a></li></ul>
      </div>
    </div>{ai_note}
    <p class="lp-footer__legal">{E(nav["license_line"])}</p>
  </div>
</footer>"""


def page_document(meta: dict[str, str], body: str, graph: list[dict[str, Any]]) -> str:
    """組成完整 HTML 文件（head＋body）。

    Args:
        meta: {"title", "description", "canonical"}；可選 "robots"（預設 index）、"og_image"（預設品牌圖）。
        body: <body> 內容（唔包 <body> 標籤）。
        graph: JSON-LD @graph 節點。
    Returns:
        完整 HTML（\\n 換行、檔尾一個換行）。
    """
    fonts = E(font_href(body))
    ld = jsonld_script({"@context": "https://schema.org", "@graph": graph})
    t, d, c = E(meta["title"]), E(meta["description"]), E(meta["canonical"])
    robots = E(meta.get("robots", "index, follow, max-snippet:-1, max-image-preview:large"))
    og_image = E(meta.get("og_image", OG_IMAGE))
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
{GENERATED_COMMENT}
<head>
  {MOVE_SCRIPT}
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{t}</title>
  <meta name="description" content="{d}">
  <meta name="robots" content="{robots}">
  <link rel="canonical" href="{c}">
  <link rel="llms-txt" href="{SITE}/llms.txt">
  <link rel="alternate" type="application/rss+xml" title="靈動智境 SMART REALM AI" href="/feed.xml">
  <link rel="icon" href="{FAVICON}">
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{d}">
  <meta property="og:image" content="{og_image}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{c}">
  <meta property="og:locale" content="zh_TW">
  <meta property="og:site_name" content="靈動智境人工智能 SMART REALM AI">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{fonts}">
  <link rel="stylesheet" href="/assets/landing.css">
  <script src="/assets/landing.js" defer></script>
  {ld}
</head>
<body class="lp">
{body}
</body>
</html>
"""


def provider_ld() -> dict[str, Any]:
    """服務提供者（指向首頁公司實體 @id）。"""
    return {"@type": "Organization", "@id": ORG_ID, "name": "靈動智境人工智能 SMART REALM AI", "url": f"{SITE}/"}


def faq_ld(faq: list[dict[str, str]], url: str) -> dict[str, Any]:
    """FAQPage JSON-LD（同可見 FAQ 逐字一致）。"""
    return {
        "@type": "FAQPage",
        "@id": f"{url}#faq",
        "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
            for f in faq
        ],
    }


def render_faq(faq: list[dict[str, str]]) -> str:
    """常見問題（原生 <details>，第一條預設展開）。"""
    rows = []
    for i, f in enumerate(faq):
        op = " open" if i == 0 else ""
        rows.append(f"<details{op}><summary>{E(f['q'])}</summary><p>{E(f['a'])}</p></details>")
    return '<div class="lp-faq" data-lp-reveal>\n      ' + "\n      ".join(rows) + "\n    </div>"


# ── 頁面 ──────────────────────────────────────────────────
def render_services_index(data: dict[str, Any], nav: dict[str, Any]) -> str:
    """服務總覽 /services/。

    Args:
        data: services.json。
        nav: site_nav.json。
    Returns:
        完整 HTML。
    """
    ov, contact = data["overview"], data["contact"]
    services = sorted(data["services"], key=lambda s: s["order"])
    by_slug = {s["slug"]: s for s in services}
    url = f"{SITE}/services/"
    mail_general = E(mailto(contact, contact["subject_general"]))
    pricing_btn = ('<a class="lp-btn" href="/pricing/">看收費方案</a>' if nav_live(nav, "pricing")
                   else '<a class="lp-btn" href="#list">看五項服務</a>')

    # 四步一條線：每步標籤＝序號＋服務短名，連去服務細頁
    chain = ov["chain"]
    chain_html = render_steps(
        [{"title": c["title"], "detail": c["detail"]} for c in chain],
        labels=[f"{i + 1:02d} · {by_slug[c['service']]['nav_name']}" for i, c in enumerate(chain)],
        links=[f"/services/{c['service']}/" for c in chain],
    )

    # 五格服務：第 1 格主打（網點大格），其餘按 panel 欄揀白／cobalt 底
    cards = []
    for i, s in enumerate(services):
        cls = ["lp-panel", "lp-svc__item"]
        if i == 0:
            cls += ["lp-panel--tone", "lp-svc__item--lead"]
        elif s.get("panel") == "cobalt":
            cls.append("lp-panel--cobalt")
        files = "".join(f'<li class="lp-files">{E(d)}</li>' for d in s["deliverables"][:3])
        cards.append(
            f'<article class="{" ".join(cls)}" data-lp-reveal><span class="lp-sfx" aria-hidden="true">{E(s["sfx"])}</span>\n'
            f'        <h3>{E(s["name"])}</h3>\n'
            f'        <p>{E(s["short"])}</p>\n'
            f'        <ul class="lp-svc__files">{files}</ul>\n'
            f'        <a class="lp-more" href="/services/{E(s["slug"])}/">了解詳情 →</a></article>'
        )

    body = f"""<a class="lp-skip" href="#main">跳到主要內容</a>
{render_nav(nav, "services", contact, has_video=False)}
<main id="main">

<section class="lp-phero">
  <div class="lp-container">
    {render_breadcrumb([("首頁", "/"), ("服務", None)])}
    <div class="lp-page lp-phero__page">
      <div class="lp-panel lp-panel--ink lp-phero__title">
        {SPEED_LINES}
        <h1>{E(ov["h1"])}</h1>
        <p class="lp-phero__lead">{E(ov["lead"])}</p>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail_general}">查詢服務</a>{pricing_btn}</div>
      </div>
      <div class="lp-panel lp-panel--tone lp-phero__side lp-phero__side--text">
        <span class="lp-sfx" aria-hidden="true">咻</span>
        <p class="lp-bubble">{E(ov["bubble"])}</p>
        <ul class="lp-svc__files">{"".join(f'<li class="lp-files">{E(s["nav_name"])}</li>' for s in services)}</ul>
      </div>
    </div>
  </div>
</section>

<section class="lp-section" aria-labelledby="chain">
  <div class="lp-container">
    {render_chap(ov["chain_title"], ov["chain_lead"], "chain")}
    {chain_html}
  </div>
</section>

<section class="lp-section lp-section--flush" aria-labelledby="list">
  <div class="lp-container">
    {render_chap(ov["list_title"], ov["list_lead"], "list")}
    <div class="lp-page lp-svc">
      {chr(10).join("      " + c if k else c for k, c in enumerate(cards))}
    </div>
  </div>
</section>

<section class="lp-section" aria-labelledby="process">
  <div class="lp-container">
    {render_chap(ov["process_title"], ov["process_lead"], "process")}
    {render_steps(data["process"], last_more=("開始查詢 →", "#contact"))}
  </div>
</section>

{render_cta(contact, contact["subject_general"], "有項目想傾？", "告訴我們你的店做甚麼、想解決甚麼，我們按範圍報價。", "寫電郵給我們")}

</main>

{render_footer(nav, services, contact, has_video=False)}"""

    graph = [
        {
            "@type": "CollectionPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": ov["title"],
            "description": ov["description"],
            "inLanguage": "zh-Hant",
            "isPartOf": {"@type": "WebSite", "name": "靈動智境人工智能 SMART REALM AI", "url": f"{SITE}/"},
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(services),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i,
                        "item": {
                            "@type": "Service",
                            "@id": f"{SITE}/services/{s['slug']}/#service",
                            "name": s["name"],
                            "description": s["short"],
                            "url": f"{SITE}/services/{s['slug']}/",
                            "provider": {"@id": ORG_ID},
                        },
                    }
                    for i, s in enumerate(services, 1)
                ],
            },
        },
        breadcrumb_ld([("首頁", f"{SITE}/"), ("服務", url)]),
    ]
    return page_document({"title": ov["title"], "description": ov["description"], "canonical": url}, body, graph)


def render_service_detail(s: dict[str, Any], data: dict[str, Any], nav: dict[str, Any],
                          works: list[dict[str, Any]] | None = None) -> str:
    """服務細頁 /services/<slug>/。

    Args:
        s: 一項服務資料。
        data: services.json（攞 contact、服務清單）。
        nav: site_nav.json。
        works: 已排序嘅公開作品（反查「相關作品」；作品頁未上線或冇相關作品就唔出呢格）。
    Returns:
        完整 HTML。
    """
    contact = data["contact"]
    services = sorted(data["services"], key=lambda x: x["order"])
    url = f"{SITE}/services/{s['slug']}/"
    subject = service_subject(contact, s["name"])
    mail = E(mailto(contact, subject))
    media = s.get("media")
    has_video = bool(media)

    # 首屏右格：有片就放直片（入畫面先載入），冇片就擬聲字＋重點標籤
    if media:
        side = (f'<div class="lp-panel lp-phero__side lp-phero__side--video">\n'
                f'        <video class="lp-media" data-src="{E(media["video"])}" poster="{E(media["poster"])}" '
                f'width="{int(media["width"])}" height="{int(media["height"])}" muted loop playsinline preload="none" '
                f'title="{E(media["label"])}"></video>\n'
                f'        <span class="lp-media__tag">{E(media["tag"])}</span>\n      </div>')
    else:
        tone = {"tone": " lp-panel--tone", "cobalt": " lp-panel--cobalt"}.get(s.get("panel", ""), "")
        tags = "".join(f'<li class="lp-files">{E(t)}</li>' for t in s.get("tags", []))
        side = (f'<div class="lp-panel{tone} lp-phero__side lp-phero__side--text">\n'
                f'        <span class="lp-sfx" aria-hidden="true">{E(s["sfx"])}</span>\n'
                f'        <ul class="lp-svc__files">{tags}</ul>\n      </div>')

    price_btn = (f'<a class="lp-btn" href="/pricing/#{E(s["slug"])}">看這項收費</a>' if nav_live(nav, "pricing")
                 else '<a class="lp-btn" href="#steps">看流程</a>')

    def ul(items: list[str]) -> str:
        return '<ul class="lp-list">' + "".join(f"<li>{E(x)}</li>" for x in items) + "</ul>"

    summary = "".join(f"<p>{E(p)}</p>" for p in s["summary"])

    # 相關教學（只連已入 sitemap 嘅頁）＋可用模版（模版庫未上線 → 只出「即將推出」文字）
    extra_blocks: list[str] = []
    if s.get("related_tutorials"):
        links = "".join(f'<li><a href="{E(u)}">{E(page_title_of(u))}</a></li>' for u in s["related_tutorials"])
        extra_blocks.append(f'<div class="lp-panel lp-block" data-lp-reveal><h2>相關教學</h2>'
                            f'<ul class="lp-list">{links}</ul></div>')
    if s.get("template_kinds"):
        kind_names = {"site": "網站風格", "comic": "漫畫風格", "video": "短片模版"}
        kinds = "、".join(kind_names.get(k, k) for k in s["template_kinds"])
        if nav_live(nav, "templates"):
            tpl = "".join(f'<li><a href="/templates/#{E(k)}">{E(kind_names.get(k, k))}</a></li>'
                          for k in s["template_kinds"])
            tpl_html = f'<ul class="lp-list">{tpl}</ul>'
        else:
            tpl_html = (f'<p>{E(kinds)}等相關模版正在整理，查詢時可以先告訴我們你喜歡的風格或參考例子。</p>'
                        '<p><span class="lp-soon">模版庫即將推出</span></p>')
        extra_blocks.append(f'<div class="lp-panel lp-panel--tone lp-block lp-block--tone" data-lp-reveal>'
                            f'<h2>可用模版</h2>{tpl_html}</div>')
    # 相關作品（反查 works[].services；最多 3 件，新到舊）
    related = [w for w in (works or []) if s["slug"] in w["services"]][:3] if nav_live(nav, "works") else []
    if related:
        items = "".join(
            f'<li><a href="/works/{E(w["slug"])}/">{E(w["title"])}</a> '
            f'<span class="lp-tag{" lp-tag--active" if w["stage"] == "in_progress" else ""}">'
            f'{E(WORK_STAGES[w["stage"]])}</span></li>' for w in related)
        extra_blocks.append(f'<div class="lp-panel lp-block" data-lp-reveal><h2>相關作品</h2>'
                            f'<ul class="lp-list">{items}</ul>'
                            f'<p class="lp-block__more"><a class="lp-more" href="/works/">看全部作品 →</a></p></div>')
    if len(extra_blocks) % 2 == 1:  # 單數格：最後一格佔全版，唔留半格空位
        extra_blocks[-1] = extra_blocks[-1].replace("lp-block", "lp-block lp-block--wide", 1)
    extra_html = ""
    if extra_blocks:
        extra_html = f"""
<section class="lp-section lp-section--flush" aria-label="相關資源">
  <div class="lp-container">
    <div class="lp-page lp-detail">
      {(chr(10) + "      ").join(extra_blocks)}
    </div>
  </div>
</section>
"""

    what_title = s.get("what_title", "重點工作")
    body = f"""<a class="lp-skip" href="#main">跳到主要內容</a>
{render_nav(nav, "services", contact, has_video=has_video)}
<main id="main">

<section class="lp-phero">
  <div class="lp-container">
    {render_breadcrumb([("首頁", "/"), ("服務", "/services/"), (s["name"], None)])}
    <div class="lp-page lp-phero__page">
      <div class="lp-panel lp-panel--ink lp-phero__title">
        {SPEED_LINES}
        <h1>{E(s["name"])}</h1>
        <p class="lp-phero__lead">{E(s["short"])}</p>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail}">查詢這項服務</a>{price_btn}</div>
      </div>
      {side}
    </div>
  </div>
</section>

<section class="lp-section" aria-label="服務內容">
  <div class="lp-container">
    <div class="lp-page lp-detail">
      <div class="lp-panel lp-block" data-lp-reveal><h2>做甚麼</h2>{summary}</div>
      <div class="lp-panel lp-panel--tone lp-block lp-block--tone" data-lp-reveal><h2>{E(what_title)}</h2>{ul(s["what"])}</div>
      <div class="lp-panel lp-panel--ink lp-block" data-lp-reveal><h2>交付物</h2>{ul(s["deliverables"])}</div>
      <div class="lp-panel lp-block" data-lp-reveal><h2>適合哪類客人</h2>{ul(s["for_whom"])}</div>
    </div>
  </div>
</section>

<section class="lp-section lp-section--flush" aria-labelledby="steps">
  <div class="lp-container">
    {render_chap("流程", "每一步完成後都會給你看，確認後才進入下一步。", "steps")}
    {render_steps(s["steps"])}
  </div>
</section>
{extra_html}
<section class="lp-section" aria-labelledby="faq">
  <div class="lp-container">
    {render_chap("常見問題", "", "faq")}
    {render_faq(s["faq"])}
  </div>
</section>

{render_cta(contact, subject, "想做" + s["nav_name"] + "？", "告訴我們你的情況和想達到的效果，我們按範圍報價。", "查詢這項服務")}

</main>

{render_footer(nav, services, contact, has_video=has_video)}"""

    service_node: dict[str, Any] = {
        "@type": "Service",
        "@id": f"{url}#service",
        "name": s["name"],
        "serviceType": s["service_type"],
        "description": "".join(s["summary"]),
        "provider": provider_ld(),
        "areaServed": AREA_SERVED,
        "url": url,
        "availableChannel": {
            "@type": "ServiceChannel",
            "serviceUrl": url,
            "availableLanguage": ["zh-Hant"],
        },
    }
    graph = [
        service_node,
        breadcrumb_ld([("首頁", f"{SITE}/"), ("服務", f"{SITE}/services/"), (s["name"], url)]),
        faq_ld(s["faq"], url),
    ]
    return page_document({"title": s["title"], "description": s["description"], "canonical": url}, body, graph)


def render_price_cell(price_id: str, price: int | None, data: dict[str, Any]) -> str:
    """收費表一格價錢。

    未定價（price=null）：保留 `<!-- TODO-PRICE: id -->` 註解（D1 驗收靠佢點數），
    顯示字按 pricing_mode 揀：quote＝「按需求報價」、其他＝「待定」。生成器唔會將 null 寫成 0。

    Args:
        price_id: 格嘅識別，例如 aeo-seo-geo/starter、addon/extra-language。
        price: 價錢（正整數 MOP）或 None。
        data: services.json（攞 pricing_mode、currency、顯示字）。
    Returns:
        <td> HTML。
    """
    pr = data["pricing"]
    pid = E(price_id)
    if price is None:
        is_quote = data["pricing_mode"] == "quote"
        label = pr["quote_label"] if is_quote else pr["todo_label"]
        state = "is-quote" if is_quote else "is-todo"
        return (f'<td class="price {state}" data-label="價錢" data-price-id="{pid}">'
                f'<!-- TODO-PRICE: {pid} --><span class="price-value">{E(label)}</span></td>')
    return (f'<td class="price" data-label="價錢" data-price-id="{pid}">'
            f'<span class="price-value">{E(data["currency"])} {price:,}</span></td>')


def offer_ld(name: str, price: int | None, currency: str, url: str, item: dict[str, Any]) -> dict[str, Any]:
    """一個 Offer（JSON-LD）。未定價就**唔出** price／priceCurrency（防假價，D3）。

    Args:
        name: 套餐或加購名。
        price: 價錢或 None。
        currency: 貨幣代碼（MOP）。
        url: 對應收費頁錨點。
        item: itemOffered 物件。
    Returns:
        Offer 物件。
    """
    offer: dict[str, Any] = {"@type": "Offer", "name": name, "url": url, "itemOffered": item}
    if price is not None:
        offer["price"] = price
        offer["priceCurrency"] = currency
    return offer


def render_pricing(data: dict[str, Any], nav: dict[str, Any]) -> str:
    """收費頁 /pricing/：五項服務套餐表、單項加購、付款方式、合作流程、常見問題。

    Args:
        data: services.json。
        nav: site_nav.json。
    Returns:
        完整 HTML。
    """
    pr, contact = data["pricing"], data["contact"]
    services = sorted(data["services"], key=lambda s: s["order"])
    url = f"{SITE}/pricing/"
    subject_quote = "查詢報價｜靈動智境"
    mail_quote = E(mailto(contact, subject_quote))
    notice = (f'\n        <p class="lp-phero__lead">{E(pr["todo_notice"])}</p>'
              if data["pricing_mode"] == "todo" and pr.get("todo_notice") else "")

    # 首屏右格：對白泡＋跳去各服務套餐嘅錨點
    jumps = "".join(f'<li class="lp-files"><a href="#{E(s["slug"])}">{E(s["nav_name"])}</a></li>' for s in services)
    jumps += f'<li class="lp-files"><a href="#addons">{E(pr["addons_title"])}</a></li>'

    head_row = ('<thead><tr><th scope="col">套餐</th><th scope="col">包含</th>'
                '<th scope="col">單位</th><th scope="col">價錢</th></tr></thead>')

    # 每項服務一節：H2（id＝slug，服務頁「看這項收費」連到呢度）＋套餐表
    svc_sections: list[str] = []
    for k, s in enumerate(services):
        rows = []
        for t in s["tiers"]:
            inc = '<ul class="lp-list">' + "".join(f"<li>{E(x)}</li>" for x in t["includes"]) + "</ul>"
            rows.append(f'<tr><th scope="row" class="lp-tier">{E(t["name"])}</th>'
                        f'<td data-label="包含">{inc}</td><td data-label="單位">{E(t["unit"])}</td>'
                        f'{render_price_cell(s["slug"] + "/" + t["id"], t["price"], data)}</tr>')
        flush = " lp-section--flush" if k else ""
        svc_sections.append(f"""<section class="lp-section{flush}" aria-labelledby="{E(s["slug"])}">
  <div class="lp-container">
    {render_chap(s["name"], pr["tier_lead"], s["slug"])}
    <div data-lp-reveal>
      <table class="lp-pricing" aria-labelledby="{E(s["slug"])}">
        {head_row}
        <tbody>
          {(chr(10) + "          ").join(rows)}
        </tbody>
      </table>
      <div class="lp-actions lp-pricing__more"><a class="lp-more" href="/services/{E(s["slug"])}/">看服務內容 →</a><a class="lp-more" href="{E(mailto(contact, service_subject(contact, s["name"])))}">查詢這項報價 →</a></div>
    </div>
  </div>
</section>""")

    addon_rows = "\n          ".join(
        f'<tr><th scope="row" class="lp-tier">{E(a["name"])}</th><td data-label="說明">{E(a["desc"])}</td>'
        f'<td data-label="單位">{E(a["unit"])}</td>{render_price_cell("addon/" + a["id"], a["price"], data)}</tr>'
        for a in data["addons"])
    payment = "".join(f"<li>{E(x)}</li>" for x in pr["payment_lines"])
    pay_todo = "<!-- TODO-PAY: 具體付款方式等 Joe 提供；唔好自行寫銀行或帳戶資料 -->" if data["payment"].get("methods_todo") else ""

    body = f"""<a class="lp-skip" href="#main">跳到主要內容</a>
{render_nav(nav, "pricing", contact, has_video=False)}
<main id="main">

<section class="lp-phero">
  <div class="lp-container">
    {render_breadcrumb([("首頁", "/"), ("收費", None)])}
    <div class="lp-page lp-phero__page">
      <div class="lp-panel lp-panel--ink lp-phero__title">
        {SPEED_LINES}
        <h1>{E(pr["h1"])}</h1>
        <p class="lp-phero__lead">{E(pr["lead"])}</p>{notice}
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail_quote}">查詢報價</a><a class="lp-btn" href="/services/">看五項服務</a></div>
      </div>
      <div class="lp-panel lp-panel--tone lp-phero__side lp-phero__side--text">
        <span class="lp-sfx" aria-hidden="true">叮</span>
        <p class="lp-bubble">{E(pr["bubble"])}</p>
        <ul class="lp-svc__files">{jumps}</ul>
      </div>
    </div>
  </div>
</section>

{(chr(10) + chr(10)).join(svc_sections)}

<section class="lp-section lp-section--flush" aria-labelledby="addons">
  <div class="lp-container">
    {render_chap(pr["addons_title"], pr["addons_lead"], "addons")}
    <div data-lp-reveal>
      <table class="lp-pricing" aria-labelledby="addons">
        <thead><tr><th scope="col">項目</th><th scope="col">說明</th><th scope="col">單位</th><th scope="col">價錢</th></tr></thead>
        <tbody>
          {addon_rows}
        </tbody>
      </table>
    </div>
  </div>
</section>

<section class="lp-section lp-section--flush" aria-label="{E(pr["payment_title"])}">
  <div class="lp-container">
    <div class="lp-page lp-detail">
      <div class="lp-panel lp-panel--ink lp-block lp-block--wide" data-lp-reveal><h2 id="payment">{E(pr["payment_title"])}</h2>{pay_todo}<ul class="lp-list">{payment}</ul></div>
    </div>
  </div>
</section>

<section class="lp-section" aria-labelledby="process">
  <div class="lp-container">
    {render_chap(pr["process_title"], pr.get("process_lead", ""), "process")}
    {render_steps(data["process"], last_more=("開始查詢 →", "#contact"))}
  </div>
</section>

<section class="lp-section lp-section--flush" aria-labelledby="faq">
  <div class="lp-container">
    {render_chap("常見問題", "", "faq")}
    {render_faq(pr["faq"])}
  </div>
</section>

{render_cta(contact, subject_quote, "有項目想報價？", "告訴我們你想做甚麼、大概範圍和時間，我們列明交付物再報價。", "查詢報價")}

</main>

{render_footer(nav, services, contact, has_video=False)}"""

    # JSON-LD：每項服務一個 Service（@id 同服務細頁一致）掛 OfferCatalog；未定價嘅 Offer 唔出 price
    cur = data["currency"]
    svc_nodes: list[dict[str, Any]] = []
    for s in services:
        sid = f"{SITE}/services/{s['slug']}/#service"
        svc_nodes.append({
            "@type": "Service",
            "@id": sid,
            "name": s["name"],
            "url": f"{SITE}/services/{s['slug']}/",
            "provider": {"@id": ORG_ID},
            "hasOfferCatalog": {
                "@type": "OfferCatalog",
                "name": f"{s['name']}套餐",
                "itemListElement": [
                    offer_ld(f"{s['name']}｜{t['name']}", t["price"], cur, f"{url}#{s['slug']}", {"@id": sid})
                    for t in s["tiers"]
                ],
            },
        })
    addons_node = {
        "@type": "OfferCatalog",
        "@id": f"{url}#addons",
        "name": pr["addons_title"],
        "itemListElement": [
            offer_ld(a["name"], a["price"], cur, f"{url}#addons",
                     {"@type": "Service", "name": a["name"], "description": a["desc"], "provider": {"@id": ORG_ID}})
            for a in data["addons"]
        ],
    }
    graph = [
        {
            "@type": "WebPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": pr["title"],
            "description": pr["description"],
            "inLanguage": "zh-Hant",
            "isPartOf": {"@type": "WebSite", "name": "靈動智境人工智能 SMART REALM AI", "url": f"{SITE}/"},
        },
        *svc_nodes,
        addons_node,
        breadcrumb_ld([("首頁", f"{SITE}/"), ("收費", url)]),
        faq_ld(pr["faq"], url),
    ]
    return page_document({"title": pr["title"], "description": pr["description"], "canonical": url}, body, graph)


# ── 作品頁 ────────────────────────────────────────────────
WORKS_TITLE: str = "作品｜靈動智境"
WORKS_DESCRIPTION: str = ("靈動智境公開原創互動概念示範、製作實錄及經審核可公開的作品；概念示範與客戶作品分開列示。")


PUBLIC_DEMOS_JSON = ROOT / "data" / "public-template-demos.json"
PUBLIC_DEMO_ROUTES = frozenset({"/templates/immersive-bookstore/", "/templates/editing-effects/"})
# Only this exact public enquiry destination is authorised here. No parameters or private owner links.
PUBLIC_ENQUIRY_URL = "https://smartrealm-client-enquiry.cdsj5boy.chatgpt.site/"
# Demo CTAs use only verified first-party project brief/contact anchors.
DEMO_BRIEF_ANCHORS = {"immersive-bookstore": "#project-start", "editing-effects": "#contact"}


def public_demo_data() -> dict[str, Any]:
    """Separate concept registry: never count these as customer portfolio or existing template cards."""
    d = load_json(PUBLIC_DEMOS_JSON)
    assert d["schema"] == "smartrealm-public-template-demos/1"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}",d["updated"])
    urls = [x["url"] for x in d["demos"]]
    assert len(urls) == len(set(urls)) and set(urls) == PUBLIC_DEMO_ROUTES
    for x in d["demos"]:
        assert x["url"] == "/templates/" + x["id"] + "/"
        assert (ROOT / x["url"].strip("/") / "index.html").is_file()
        for k in ("name","kind","description","scope","action","rights"):
            assert isinstance(x[k], str) and x[k].strip()
            assert not re.search(r"(?i)chatgpt\.site|/workspace/|/Users/|\bBNI\b|token\s*=|password\s*=",x[k])
    return d


ARCHITECTURE_SOURCES_JSON = ROOT / "works" / "macau-architecture" / "sources.json"
ARCHITECTURE_HUB = "/works/macau-architecture/"
ARCHITECTURE_ATLAS = ARCHITECTURE_HUB + "atlas/"
ARCHITECTURE_SLUGS = frozenset({"ruins-of-st-pauls","guia-lighthouse","dom-pedro-v-theatre","ka-ho-church","st-anthony-church","lou-kau-mansion"})


def public_architecture_data() -> dict[str, Any]:
    data = load_json(ARCHITECTURE_SOURCES_JSON)
    assert data["hubCanonical"] == SITE + ARCHITECTURE_HUB
    assert {x["slug"] for x in data["articles"]} == ARCHITECTURE_SLUGS and len(data["articles"]) == 6
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}",data["reviewedAt"])
    for x in data["articles"]:
        assert x["canonical"] == SITE + ARCHITECTURE_HUB + x["slug"] + "/"
        assert x["videoUrl"] is None  # originals remain in review
        assert (ROOT / ARCHITECTURE_HUB.strip("/") / x["slug"] / "index.html").is_file()
    return data


def public_architecture_schema() -> dict[str, Any]:
    return {"@type":"CollectionPage","@id":SITE+ARCHITECTURE_HUB+"#webpage","name":"澳門建築影像誌","url":SITE+ARCHITECTURE_HUB,"description":"六篇公共史料建築文字及來源；盧家大屋另有已核授權的獨立32秒無聲現代相片圖解，原歷史影片仍在審核。","hasPart":{"@type":"CollectionPage","name":"澳門建築圖鑑","url":SITE+ARCHITECTURE_ATLAS}}


def render_public_architecture_section() -> str:
    return f"""<section class="lp-section lp-section--flush" aria-labelledby="architecture-journal">
  <div class="lp-container">
    {render_chap("澳門建築影像誌", "六篇建築故事與公共來源；把已核史實、現代相片和歷史演繹分開。", "architecture-journal")}
    <article class="sr-case-path"><div><span class="sr-status">公開文字、來源與相片圖解</span><h3>從建築看見城市的記憶</h3><p>探索大三巴牌坊、東望洋燈塔、崗頂劇院、九澳小堂、聖安多尼堂及盧家大屋。盧家大屋另有32秒已核授權的無聲現代相片圖解；不是原歷史母版，其餘原片均在權利及史實審核中。</p></div><div><a class="lp-btn lp-btn--pri" href="{ARCHITECTURE_HUB}">探索六個建築案例</a><a class="lp-more" href="{ARCHITECTURE_ATLAS}">搜尋澳門建築圖鑑（世遺22＋8及其他地標） →</a><a class="lp-more" href="{ARCHITECTURE_HUB}lou-kau-mansion/#photo-essay">盧家大屋・現代相片圖解 →</a><a class="lp-more" href="/tutorials/heritage-evidence-reconstruction-labels/">學習史料審核方法 →</a><a class="lp-more" href="{PUBLIC_ENQUIRY_URL}">建築影像合作 · 網上查詢 →</a></div></article>
  </div>
</section>"""


def public_architecture_sitemap(data: dict[str, Any]) -> str:
    rows = ["  <!-- PUBLIC-ARCHITECTURE-SITEMAP-START -->"]
    for u in [data["hubCanonical"],SITE+ARCHITECTURE_ATLAS]+[x["canonical"] for x in data["articles"]]:
        rows.append(f"  <url><loc>{E(u)}</loc><lastmod>{E(data['reviewedAt'])}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority></url>")
    rows.append("  <!-- PUBLIC-ARCHITECTURE-SITEMAP-END -->")
    return "\n".join(rows)+"\n"


def render_public_demo_section(demos: list[dict[str, Any]]) -> str:
    cards = "\n".join(f'<article class="sr-public-demo"><span class="lp-label">{E(x["kind"])} · 原創概念</span><h3>{E(x["name"])}</h3><p>{E(x["description"])}</p><p class="sr-public-demo-scope">{E(x["scope"])}</p><a class="lp-btn" href="{E(x["url"])}">{E(x["action"])}</a><a class="sr-demo-enquiry" href="/{DEMO_BRIEF_ANCHORS[x["id"]]}">項目需求／電郵草稿 →</a></article>' for x in demos)
    return f"""<section class="lp-section lp-section--flush" aria-labelledby="concept-demos">
  <div class="lp-container">
    {render_chap("原創互動概念示範", "獨立可操作的公開模板。這兩個入口與已審核客戶作品、原有靜態風格卡數量分開。", "concept-demos")}
    <div class="sr-public-demo-grid">{cards}</div>
  </div>
</section>"""


# A separate procedural sample lab; never part of the 32 style cards or the 2 concept demos.
VISUAL_LAB_ROUTE = "/templates/visual-style-lab/"
VISUAL_LAB_NAME = "電影、漫畫與角色互動示意"
VISUAL_LAB_DESCRIPTION = "9款原創無聲程序示意：3電影構圖、3漫畫風格、3角色；其中2款沿用既有漫畫編號。與原32款風格卡及2個概念示範分開。"
VISUAL_LAB_IDS = frozenset({"FILM-A01","FILM-C01","FILM-E01","comic-bw-manga-panels","comic-hk-color-action","COMIC-cc13","CHAR-R01","CHAR-R02","CHAR-R10"})


def public_visual_lab() -> dict[str, Any] | None:
    """No discovery links or index entries until the exact independent lab is released."""
    folder = ROOT / VISUAL_LAB_ROUTE.strip("/")
    page = folder / "index.html"
    if not page.is_file():
        return None
    source = page.read_text(encoding="utf-8")
    assert f'<link rel="canonical" href="{SITE+VISUAL_LAB_ROUTE}">' in source
    if '<meta name="robots" content="noindex,follow">' in source:
        return None
    assert '<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">' in source
    assert "noindex" not in source.lower()
    ids = re.findall(r'data-id="([^"]+)"', source)
    assert len(ids) == len(VISUAL_LAB_IDS) and set(ids) == VISUAL_LAB_IDS
    assert all((folder / n).is_file() for n in ("visual.mjs","app.mjs","style.css"))
    return {"url": VISUAL_LAB_ROUTE, "name": VISUAL_LAB_NAME, "description": VISUAL_LAB_DESCRIPTION, "updated": "2026-12-27"}


def render_visual_lab_section(lab: dict[str, Any]) -> str:
    return f"""<section class="lp-section lp-section--flush" aria-labelledby="visual-style-samples">
  <div class="lp-container">
    {render_chap("9款原創互動示意", lab["description"], "visual-style-samples")}
    <p>可試玩拖曳、滑桿及取景，複製當前參數與核心方法。原創 Canvas 2D 概念示意；不是電影片段、客戶作品或第三方角色。</p>
    <a class="lp-btn lp-btn--pri" href="{E(lab["url"])}">探索電影、漫畫與角色示意 →</a>
  </div>
</section>"""


def visual_lab_schema(lab: dict[str, Any]) -> dict[str, Any]:
    return {"@type": "WebPage", "@id": SITE+lab["url"]+"#webpage", "name": lab["name"],
            "url": SITE+lab["url"], "description": lab["description"]}


def public_demo_schema(demos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"@type":"WebPage","@id":SITE+x["url"]+"#webpage","name":x["name"],"url":SITE+x["url"],"description":x["description"]+" "+x["scope"]} for x in demos]


def public_demo_sitemap(demo_data: dict[str, Any]) -> str:
    rows = ["  <!-- PUBLIC-DEMO-SITEMAP-START -->"]
    for x in demo_data["demos"]:
        rows.append(f"  <url><loc>{E(SITE+x['url'])}</loc><lastmod>{E(demo_data['updated'])}</lastmod><changefreq>monthly</changefreq><priority>0.6</priority></url>")
    rows.append("  <!-- PUBLIC-DEMO-SITEMAP-END -->")
    return "\n".join(rows)+"\n"


def category_label(cat: str, by_slug: dict[str, dict[str, Any]]) -> str:
    """作品分類顯示名＝對應服務嘅短名（例如 video → 短片宣傳）。"""
    return by_slug[WORK_CATEGORIES[cat]]["nav_name"]


def render_work_card(w: dict[str, Any], by_slug: dict[str, dict[str, Any]], heading: str = "h3") -> str:
    """作品卡：封面（或純文字版式）＋分類／階段／日期＋標題＋一句。

    Args:
        w: 一件作品。
        by_slug: 服務 slug → 服務資料（分類名用）。
        heading: 標題用嘅標籤（列表 h3；其他作品亦 h3）。
    Returns:
        <li> HTML（data-cat 畀 CSS 篩選用）。
    """
    href = f"/works/{E(w['slug'])}/"
    stage_cls = " lp-tag--active" if w["stage"] == "in_progress" else ""
    meta = (f'<p class="lp-wcard__meta"><span class="lp-files">{E(category_label(w["category"], by_slug))}</span>'
            f'<span class="lp-tag{stage_cls}">{E(WORK_STAGES[w["stage"]])}</span>'
            f'<time class="lp-label" datetime="{E(w["date"])}">{E(w["date"])}</time></p>')
    if w.get("cover"):
        cover = (f'<a class="lp-wcard__cover" href="{href}" tabindex="-1" aria-hidden="true">'
                 f'<img src="{E(w["cover"])}" alt="" width="{COVER_SIZE[0]}" height="{COVER_SIZE[1]}" '
                 f'loading="lazy" decoding="async"></a>')
        cls = "lp-wcard"
    else:  # 冇封面：網點底大字標題格（唔放假圖）
        cover = (f'<div class="lp-wcard__cover lp-wcard__cover--text" aria-hidden="true">'
                 f'<span>{E(w["title"])}</span></div>')
        cls = "lp-wcard lp-wcard--text"
    return (f'<li class="{cls}" data-cat="{E(w["category"])}">{cover}'
            f'<div class="lp-wcard__body">{meta}<{heading}><a href="{href}">{E(w["title"])}</a></{heading}>'
            f'<p>{E(w["summary"])}</p></div></li>')


def render_works_index(pf: dict[str, Any], data: dict[str, Any], nav: dict[str, Any]) -> str:
    """作品列表 /works/：有作品＝分類篩選＋作品卡；0 件＝「作品整理中」空狀態（noindex）。

    Args:
        pf: portfolio.json（已驗證）。
        data: services.json。
        nav: site_nav.json。
    Returns:
        完整 HTML。
    """
    contact = data["contact"]
    services = sorted(data["services"], key=lambda s: s["order"])
    by_slug = {s["slug"]: s for s in services}
    works = sorted_works(pf)
    demos = public_demo_data()["demos"]
    url = f"{SITE}/works/"
    mail_general = E(mailto(contact, contact["subject_general"]))
    cat_tags = "".join(f'<li class="lp-files">{E(category_label(c, by_slug))}</li>' for c in WORK_CATEGORIES)

    if works:
        bubble = "每件附做法。"
        # 篩選：radio＋CSS :has()；冇 JS／唔支援 :has() 時全部顯示
        counts = {c: sum(w["category"] == c for w in works) for c in WORK_CATEGORIES}
        opts = [f'<input class="lp-sr-only" type="radio" name="wf" id="wf-all" value="all" checked>'
                f'<label for="wf-all">全部 <span class="lp-label">{len(works)}</span></label>']
        for c in WORK_CATEGORIES:
            dis = " disabled" if not counts[c] else ""
            opts.append(f'<input class="lp-sr-only" type="radio" name="wf" id="wf-{c}" value="{c}"{dis}>'
                        f'<label for="wf-{c}">{E(category_label(c, by_slug))} '
                        f'<span class="lp-label">{counts[c]}</span></label>')
        cards = "\n      ".join(render_work_card(w, by_slug) for w in works)
        main_html = f"""<section class="lp-section" aria-labelledby="list">
  <div class="lp-container">
    {render_chap("全部作品", "按服務分類篩選；每件作品頁列明做法、相關服務和完成日期。", "list")}
    <div class="lp-wfilter-wrap">
    <fieldset class="lp-wfilter">
      <legend class="lp-sr-only">按分類篩選作品</legend>
      {"".join(opts)}
    </fieldset>
    <ul class="lp-wgrid">
      {cards}
    </ul>
    </div>
  </div>
</section>"""
    else:
        bubble = "看原創概念示範。"
        tut = "".join(f'<li><a href="{E(u)}">{E(page_title_of(u))}</a></li>' for u in WORKS_TUTORIALS)
        main_html = f"""<section class="lp-section" aria-labelledby="empty">
  <div class="lp-container">
    <div class="lp-page lp-wempty">
      <div class="lp-panel lp-panel--tone lp-wempty__main" data-lp-reveal>
        <span class="lp-wempty__no lp-label" aria-hidden="true">EP.00</span>
        <h2 id="empty">經授權公開的客戶作品整理中</h2>
        <p>我們正逐件整理經確認公開權利的客戶作品。現有原創概念示範可直接操作；想了解做法，也可看製作實錄：</p>
        <ul class="lp-list">{tut}</ul>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail_general}">查詢服務</a><a class="lp-btn" href="/services/">看五項服務</a></div>
      </div>
      <div class="lp-panel lp-panel--ink lp-wempty__side" data-lp-reveal>
        <b class="lp-wempty__big" aria-hidden="true">待續</b>
        <p class="lp-cap">下回預告</p>
        <p>作品經確認可以公開後，會按服務分類放在這裏，每件附做法、相關服務和完成日期。</p>
      </div>
    </div>
  </div>
</section>"""

    body = f"""<a class="lp-skip" href="#main">跳到主要內容</a>
{render_nav(nav, "works", contact, has_video=False)}
<main id="main">

<section class="lp-phero">
  <div class="lp-container">
    {render_breadcrumb([("首頁", "/"), ("作品", None)])}
    <div class="lp-page lp-phero__page">
      <div class="lp-panel lp-panel--ink lp-phero__title">
        {SPEED_LINES}
        <h1>作品</h1>
        <p class="lp-phero__lead">公開原創互動概念、製作實錄及經權利審核的作品分開列示。</p>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail_general}">查詢服務</a><a class="lp-btn" href="/services/">看五項服務</a></div>
      </div>
      <div class="lp-panel lp-panel--tone lp-phero__side lp-phero__side--text">
        <span class="lp-sfx" aria-hidden="true">沙</span>
        <p class="lp-bubble">{E(bubble)}</p>
        <ul class="lp-svc__files">{cat_tags}</ul>
      </div>
    </div>
  </div>
</section>

{render_public_architecture_section()}

{render_public_demo_section(demos)}

{main_html}

{render_cta(contact, contact["subject_general"], "想做類似的項目？", "告訴我們你的店做甚麼、想達到甚麼效果，我們按範圍報價。", "查詢服務")}

</main>

{render_footer(nav, services, contact, has_video=False)}"""

    graph = [
        {
            "@type": "CollectionPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": WORKS_TITLE,
            "description": WORKS_DESCRIPTION,
            "inLanguage": "zh-Hant",
            "isPartOf": {"@type": "WebSite", "name": "靈動智境人工智能 SMART REALM AI", "url": f"{SITE}/"},
            "hasPart": public_demo_schema(demos)+[public_architecture_schema()],
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(works),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i,
                        "item": {
                            "@type": "CreativeWork",
                            "@id": f"{SITE}/works/{w['slug']}/#work",
                            "name": w["title"],
                            "url": f"{SITE}/works/{w['slug']}/",
                            "creator": {"@id": ORG_ID},
                        },
                    }
                    for i, w in enumerate(works, 1)
                ],
            },
        },
        breadcrumb_ld([("首頁", f"{SITE}/"), ("作品", url)]),
    ]
    meta = {"title": WORKS_TITLE, "description": WORKS_DESCRIPTION, "canonical": url}
    if not works and not demos:
        meta["robots"] = "noindex, follow"  # 空狀態唔畀搜尋引擎收錄；有第一件作品自動轉 index
    return page_document(meta, body, graph)


def render_work_detail(w: dict[str, Any], works: list[dict[str, Any]], data: dict[str, Any],
                       nav: dict[str, Any]) -> str:
    """作品頁 /works/<slug>/。

    Args:
        w: 呢件作品。
        works: 全部作品（已排序，攞「其他作品」）。
        data: services.json。
        nav: site_nav.json。
    Returns:
        完整 HTML。
    """
    contact = data["contact"]
    services = sorted(data["services"], key=lambda s: s["order"])
    by_slug = {s["slug"]: s for s in services}
    url = f"{SITE}/works/{w['slug']}/"
    subject = f"查詢：想做類似「{w['title']}」｜靈動智境"
    mail = E(mailto(contact, subject))
    cat = category_label(w["category"], by_slug)
    stage = WORK_STAGES[w["stage"]]
    link_btn = (f'<a class="lp-btn" href="{E(w["link_url"])}" rel="noopener">看作品 ↗</a>'
                if w.get("link_url") else "")

    if w.get("cover"):
        cover_html = (f'<div class="lp-panel lp-wdetail__cover">'
                      f'<img src="{E(w["cover"])}" alt="{E(w["cover_alt"])}" width="{COVER_SIZE[0]}" '
                      f'height="{COVER_SIZE[1]}" decoding="async"></div>')
    else:
        cover_html = ""

    desc = "".join(f"<p>{E(p)}</p>" for p in w.get("description", []))
    svc_links = "".join(f'<li><a href="/services/{E(x)}/">{E(by_slug[x]["name"])}</a></li>' for x in w["services"])
    others = [o for o in works if o["slug"] != w["slug"]][:3]
    others_html = ""
    if others:
        others_html = f"""
<section class="lp-section lp-section--flush" aria-labelledby="others">
  <div class="lp-container">
    {render_chap("其他作品", "", "others")}
    <ul class="lp-wgrid">
      {(chr(10) + "      ").join(render_work_card(o, by_slug) for o in others)}
    </ul>
  </div>
</section>
"""

    body = f"""<a class="lp-skip" href="#main">跳到主要內容</a>
{render_nav(nav, "works", contact, has_video=False)}
<main id="main">

<section class="lp-phero">
  <div class="lp-container">
    {render_breadcrumb([("首頁", "/"), ("作品", "/works/"), (w["title"], None)])}
    <div class="lp-page lp-wdetail__head">
      <div class="lp-panel lp-panel--ink lp-wdetail__title">
        {SPEED_LINES}
        <p class="lp-wcard__meta"><span class="lp-files">{E(cat)}</span><span class="lp-tag{" lp-tag--active" if w["stage"] == "in_progress" else ""}">{E(stage)}</span><time class="lp-label" datetime="{E(w["date"])}">{E(w["date"])}</time></p>
        <h1>{E(w["title"])}</h1>
      </div>
      {cover_html}
    </div>
  </div>
</section>

<section class="lp-section" aria-label="作品內容">
  <div class="lp-container">
    <div class="lp-page lp-detail">
      <div class="lp-panel lp-block" data-lp-reveal><h2>簡介</h2><p class="lp-wdetail__summary">{E(w["summary"])}</p>{desc}</div>
      <div class="lp-panel lp-panel--tone lp-block lp-block--tone" data-lp-reveal><h2>資料</h2>
        <dl class="lp-wdetail__facts">
          <div><dt>分類</dt><dd>{E(cat)}</dd></div>
          <div><dt>相關服務</dt><dd><ul class="lp-list">{svc_links}</ul></dd></div>
          <div><dt>日期</dt><dd><time datetime="{E(w["date"])}">{E(w["date"])}</time></dd></div>
          <div><dt>階段</dt><dd>{E(stage)}</dd></div>
        </dl>
        <div class="lp-actions">{link_btn}<a class="lp-btn lp-btn--pri" href="{mail}">查詢服務</a></div>
      </div>
    </div>
  </div>
</section>
{others_html}
{render_cta(contact, subject, "想做類似的？", "告訴我們你的情況和想達到的效果，我們按範圍報價。", "查詢服務")}

</main>

{render_footer(nav, services, contact, has_video=False)}"""

    work_node: dict[str, Any] = {
        "@type": "CreativeWork",
        "@id": f"{url}#work",
        "name": w["title"],
        "description": w["summary"],
        "url": url,
        "creator": {"@id": ORG_ID},
        "dateCreated": w["date"],
        "genre": cat,
        "inLanguage": "zh-Hant",
    }
    meta = {"title": f"{w['title']}｜作品｜靈動智境", "description": w["summary"], "canonical": url}
    if w.get("cover"):
        work_node["image"] = f"{SITE}{w['cover']}"
        meta["og_image"] = f"{SITE}{w['cover']}"
    graph = [work_node, breadcrumb_ld([("首頁", f"{SITE}/"), ("作品", f"{SITE}/works/"), (w["title"], url)])]
    return page_document(meta, body, graph)


# ── 模版庫（data/templates.json，schema smartrealm.templates/v1）──────────
# 規則同私人 repo 嘅 index/export_templates.py 一致；呢度再驗一次（防禦第二層，fail-closed）
TEMPLATES_SCHEMA: str = "smartrealm.templates/v1"
TEMPLATES_TITLE: str = "模版庫｜網站風格、漫畫、短片與互動概念示範｜靈動智境"
TEMPLATES_DESCRIPTION: str = "瀏覽網站風格卡、漫畫風格卡、短片模版及獨立原創互動概念示範，選擇可操作入口或適合用途。"
# 三類：顯示名、預覽來源、預覽尺寸、標註字眼、對應服務頁、分區導言
TEMPLATE_KINDS: dict[str, dict[str, Any]] = {
    "site": {"label": "網站風格", "source": "own-demo", "size": (1200, 750), "caption": "示範內容為虛構",
             "service": "brand-website",
             "lead": "每款都附一頁示範截圖；示範頁的品牌、作品和文字全屬虛構，只用來展示版面和風格。"},
    "comic": {"label": "漫畫風格", "source": "codex-generated", "size": (480, 720), "caption": "AI 生成示意圖",
              "service": "short-video",
              "lead": "用於漫畫宣傳短片和漫畫 MV；示意圖由 AI 生成，人物為虛構。"},
    "video": {"label": "短片模版", "source": None, "size": None, "caption": None,
              "service": "short-video",
              "lead": "常見的短片做法，先以文字說明；查詢時可以告訴我們片長、用途和發佈平台。"},
}
TEMPLATE_ITEM_KEYS: frozenset[str] = frozenset({
    "public_id", "kind", "name", "one_liner", "suitable_for", "preview", "preview_width", "preview_height",
    "preview_alt", "preview_source", "caption", "query_label"})
TEMPLATE_MAX_LEN: dict[str, int] = {"name": 24, "one_liner": 80, "suitable_for": 24, "preview_alt": 60,
                                    "query_label": 40}
TEMPLATE_PREVIEW_MAX_BYTES: int = 150 * 1024
TEMPLATE_ID_RX = re.compile(r"(site|comic|video)-[a-z0-9]+(-[a-z0-9]+)*")


def validate_templates(tf: Any, roots: list[Path]) -> list[str]:
    """檢查 templates.json；任何唔合規都回錯（呼叫者會停手，唔寫任何檔）。

    Args:
        tf: templates.json 內容。
        roots: 搵預覽圖嘅根目錄（依次搵 <root>/assets/templates/<public_id>.jpg）。
    Returns:
        錯誤訊息清單；空＝通過。
    """
    if not isinstance(tf, dict):
        return ["templates.json 頂層要係物件"]
    errs: list[str] = []
    extra = set(tf) - {"schema", "revision", "updated", "groups", "items"}
    if extra:
        errs.append(f"templates.json 有未知頂層欄位：{sorted(extra)}")
    if tf.get("schema") != TEMPLATES_SCHEMA:
        errs.append(f"templates.json schema 應為 {TEMPLATES_SCHEMA}")
    rev = tf.get("revision")
    if isinstance(rev, bool) or not isinstance(rev, int) or rev < 0:
        errs.append("templates.json revision 要係 ≥0 整數")
    expect_groups = [{"kind": k, "label": v["label"]} for k, v in TEMPLATE_KINDS.items()]
    if tf.get("groups") != expect_groups:
        errs.append("templates.json groups 要係網站風格／漫畫風格／短片模版三類")
    items = tf.get("items")
    if not isinstance(items, list):
        return errs + ["templates.json items 要係陣列"]
    upd = tf.get("updated")
    if items and (not isinstance(upd, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", upd)):
        errs.append("有模版時 updated 要係 YYYY-MM-DD")
    ids: list[str] = []
    for n, it in enumerate(items, 1):
        tag = f"templates[{n}]"
        if not isinstance(it, dict):
            errs.append(f"{tag} 要係物件")
            continue
        if set(it) != TEMPLATE_ITEM_KEYS:
            errs.append(f"{tag} 欄位唔啱（多咗或少咗）")
            continue
        pid, kind = it["public_id"], it["kind"]
        if kind not in TEMPLATE_KINDS:
            errs.append(f"{tag} kind 只可以係 site／comic／video")
            continue
        if not isinstance(pid, str) or not TEMPLATE_ID_RX.fullmatch(pid) or not pid.startswith(kind + "-"):
            errs.append(f"{tag} public_id 格式錯")
            continue
        ids.append(pid)
        tag = f"templates[{pid}]"
        spec = TEMPLATE_KINDS[kind]
        errs += _text_problems(f"{tag} name", it["name"], TEMPLATE_MAX_LEN["name"])
        errs += _text_problems(f"{tag} one_liner", it["one_liner"], TEMPLATE_MAX_LEN["one_liner"])
        errs += _text_problems(f"{tag} query_label", it["query_label"], TEMPLATE_MAX_LEN["query_label"])
        sf = it["suitable_for"]
        if not isinstance(sf, list) or not 1 <= len(sf) <= 3:
            errs.append(f"{tag} suitable_for 要係 1–3 項")
        else:
            for k, v in enumerate(sf, 1):
                errs += _text_problems(f"{tag} suitable_for[{k}]", v, TEMPLATE_MAX_LEN["suitable_for"])
        if it["preview_source"] != spec["source"] or it["caption"] != spec["caption"]:
            errs.append(f"{tag} preview_source／caption 同類別唔對")
        if spec["size"] is None:  # 短片：文字卡，唔准有預覽
            if any(it[k] is not None for k in ("preview", "preview_width", "preview_height", "preview_alt")):
                errs.append(f"{tag} 短片模版只准文字卡（冇預覽）")
            continue
        if it["preview"] != f"/assets/templates/{pid}.jpg":
            errs.append(f"{tag} preview 只可以係 /assets/templates/<public_id>.jpg")
            continue
        if (it["preview_width"], it["preview_height"]) != spec["size"]:
            errs.append(f"{tag} 預覽尺寸欄唔啱")
        errs += _text_problems(f"{tag} preview_alt", it["preview_alt"], TEMPLATE_MAX_LEN["preview_alt"])
        if isinstance(it["preview_alt"], str) and spec["caption"] not in it["preview_alt"]:
            errs.append(f"{tag} preview_alt 要包含標註字眼")
        f = next((r / "assets" / "templates" / f"{pid}.jpg" for r in roots
                  if (r / "assets" / "templates" / f"{pid}.jpg").is_file()), None)
        if f is None:
            errs.append(f"{tag} 預覽檔唔存在")
            continue
        data = f.read_bytes()
        if len(data) > TEMPLATE_PREVIEW_MAX_BYTES:
            errs.append(f"{tag} 預覽超過 150KB")
        try:
            if jpeg_size(data) != spec["size"]:
                errs.append(f"{tag} 預覽實際尺寸唔啱")
        except ValueError:
            errs.append(f"{tag} 預覽唔係合法 JPEG")
    if len(ids) != len(set(ids)):
        errs.append("templates public_id 重複")
    return errs


def render_template_card(it: dict[str, Any], contact: dict[str, Any]) -> str:
    """模版卡：預覽（lazy）＋標註＋名稱＋一句用途＋適合＋「用呢款查詢」。冇預覽＝網點底文字卡。

    Args:
        it: 一項模版（已驗證）。
        contact: 聯絡資料（mailto 預填主題＝query_label）。
    Returns:
        <li> HTML。
    """
    href = E(mailto(contact, service_subject(contact, it["query_label"])))
    if it["preview"]:
        top = (f'<figure class="lp-tcard__fig"><div class="lp-tcard__img">'
               f'<img src="{E(it["preview"])}" alt="{E(it["preview_alt"])}" width="{int(it["preview_width"])}" '
               f'height="{int(it["preview_height"])}" loading="lazy" decoding="async"></div>'
               f'<figcaption class="lp-tcard__note">{E(it["caption"])}</figcaption></figure>')
    else:
        top = f'<div class="lp-tcard__text" aria-hidden="true"><span>{E(it["name"])}</span></div>'
    fit = "、".join(E(x) for x in it["suitable_for"])
    return (f'<li class="lp-tcard" id="{E(it["public_id"])}">{top}<div class="lp-tcard__body">'
            f'<h3>{E(it["name"])}</h3><p>{E(it["one_liner"])}</p>'
            f'<p class="lp-tcard__fit"><span class="lp-label">適合</span>{fit}</p>'
            f'<a class="lp-btn lp-btn--sm" href="{href}">用呢款查詢</a></div></li>')


def render_story_gallery(counts, demos, visual_lab):
    # These are navigation shortcuts, not additional inventory records.
    if not visual_lab or len(demos) < 2 or not all(counts.get(k) for k in ("site", "comic", "video")):
        return ""
    return "<section class=\"lp-section lp-section--flush\" aria-label=\"按類型探索模板\">\n  <div class=\"lp-container\">\n    <p class=\"sr-story-heading\"><strong>選一類開始試玩</strong> · 圖像示例、互動與靜態分類清楚標示</p>\n    <div class=\"sr-story-grid\">\n      <a class=\"sr-story-card\" href=\"/templates/editing-effects/\"><img src=\"/assets/templates/comic-hk-color-action.jpg\" alt=\"\" loading=\"lazy\" decoding=\"async\" width=\"640\" height=\"320\"><span><strong>剪片動態</strong><small>12款｜10動態＋2靜態 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"/templates/visual-style-lab/?id=comic-bw-manga-panels\"><img src=\"/assets/templates/comic-bw-manga-panels.jpg\" alt=\"\" loading=\"lazy\" decoding=\"async\" width=\"640\" height=\"320\"><span><strong>漫畫互動</strong><small>3款互動，2款沿用舊編號 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"#comic\"><img src=\"/assets/templates/comic-shoujo-sparkle.jpg\" alt=\"\" loading=\"lazy\" decoding=\"async\" width=\"640\" height=\"320\"><span><strong>漫畫風格圖</strong><small>原有3張靜態風格圖 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"/templates/visual-style-lab/?id=FILM-A01\"><span><strong>電影構圖</strong><small>3款程序示意；新原創電影圖候審 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"/templates/visual-style-lab/?id=CHAR-R01\"><span><strong>角色構圖</strong><small>3款程序示意；新角色圖候審 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"#site\"><span><strong>網站版式</strong><small>原有網站設計風格圖 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"#video\"><span><strong>短片設計規則</strong><small>原有文字規則，非播放預覽 →</small></span></a>\n      <a class=\"sr-story-card\" href=\"/templates/immersive-bookstore/\"><span><strong>沉浸式書店</strong><small>原創互動概念示範 →</small></span></a>\n    </div>\n  </div>\n</section>"


def render_templates_index(tf: dict[str, Any], data: dict[str, Any], nav: dict[str, Any]) -> str:
    """模版庫 /templates/：三類分區（#site、#comic、#video）；0 款＝整理中（noindex）。

    Args:
        tf: templates.json（已驗證）。
        data: services.json。
        nav: site_nav.json。
    Returns:
        完整 HTML。
    """
    contact = data["contact"]
    services = sorted(data["services"], key=lambda s: s["order"])
    by_slug = {s["slug"]: s for s in services}
    url = f"{SITE}/templates/"
    mail_general = E(mailto(contact, contact["subject_general"]))
    items: list[dict[str, Any]] = tf["items"]
    demos = public_demo_data()["demos"]
    visual_lab = public_visual_lab()
    visual_section = "\n\n" + render_visual_lab_section(visual_lab) if visual_lab else ""
    counts = {k: sum(i["kind"] == k for i in items) for k in TEMPLATE_KINDS}
    jumps = "".join(f'<li class="lp-files"><a href="#{k}">{E(v["label"])}</a></li>'
                    for k, v in TEMPLATE_KINDS.items() if counts[k])
    jumps += '<li class="lp-files"><a href="#concept-demos">原創互動概念示範</a></li>'
    if visual_lab:
        jumps += '<li class="lp-files"><a href="#visual-style-samples">9款原創互動示意</a></li>'

    sections: list[str] = []
    for k, spec in TEMPLATE_KINDS.items():
        group = [i for i in items if i["kind"] == k]
        if not group:
            continue
        svc = by_slug[spec["service"]]
        cards = "\n      ".join(render_template_card(i, contact) for i in group)
        flush = " lp-section--flush" if sections else ""
        sections.append(f"""<section class="lp-section{flush}" aria-labelledby="{k}">
  <div class="lp-container">
    {render_chap(spec["label"], spec["lead"], k)}
    <ul class="lp-tgrid lp-tgrid--{k}">
      {cards}
    </ul>
    <p class="lp-tsec__more"><a class="lp-more" href="/services/{E(svc["slug"])}/">相關服務：{E(svc["name"])} →</a></p>
  </div>
</section>""")
    if not sections:
        sections.append(f"""<section class="lp-section" aria-labelledby="empty">
  <div class="lp-container">
    <div class="lp-page lp-wempty">
      <div class="lp-panel lp-panel--tone lp-wempty__main" data-lp-reveal>
        <h2 id="empty">模版整理中</h2>
        <p>可以公開的風格卡正在整理，查詢時可以先告訴我們你喜歡的風格或參考例子。</p>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail_general}">查詢服務</a></div>
      </div>
    </div>
  </div>
</section>""")

    body = f"""<a class="lp-skip" href="#main">跳到主要內容</a>
{render_nav(nav, "templates", contact, has_video=False)}
<main id="main">

<section class="lp-phero">
  <div class="lp-container">
    {render_breadcrumb([("首頁", "/"), ("模版庫", None)])}
    <div class="lp-page lp-phero__page">
      <div class="lp-panel lp-panel--ink lp-phero__title">
        {SPEED_LINES}
        <h1>模版庫</h1>
        <p class="lp-phero__lead">每張卡是一套設計規則。選定風格，我們按規則做你的網站或短片。</p>
        <div class="lp-actions"><a class="lp-btn lp-btn--pri" href="{mail_general}">查詢服務</a><a class="lp-btn" href="/services/">看五項服務</a></div>
      </div>
      <div class="lp-panel lp-panel--tone lp-phero__side lp-phero__side--text">
        <span class="lp-sfx" aria-hidden="true">揀</span>
        <p class="lp-bubble">先揀風格。</p>
        <ul class="lp-svc__files">{jumps}</ul>
      </div>
    </div>
  </div>
</section>

{render_story_gallery(counts, demos, visual_lab)}

{render_public_demo_section(demos)}{visual_section}

{(chr(10) + chr(10)).join(sections)}

{render_cta(contact, contact["subject_general"], "揀好風格未？", "告訴我們你喜歡哪一款、想做網站還是短片，我們按範圍報價。", "查詢服務")}

</main>

{render_footer(nav, services, contact, has_video=False)}"""

    def work_node(i: dict[str, Any]) -> dict[str, Any]:
        node: dict[str, Any] = {"@type": "CreativeWork", "@id": f"{url}#{i['public_id']}", "name": i["name"],
                                "description": i["one_liner"], "genre": TEMPLATE_KINDS[i["kind"]]["label"],
                                "url": f"{url}#{i['public_id']}", "creator": {"@id": ORG_ID}}
        if i["preview"]:
            node["image"] = f"{SITE}{i['preview']}"
        return node

    graph = [
        {
            "@type": "CollectionPage",
            "@id": f"{url}#webpage",
            "url": url,
            "name": TEMPLATES_TITLE,
            "description": TEMPLATES_DESCRIPTION,
            "inLanguage": "zh-Hant",
            "isPartOf": {"@type": "WebSite", "name": "靈動智境人工智能 SMART REALM AI", "url": f"{SITE}/"},
            "hasPart": public_demo_schema(demos) + ([visual_lab_schema(visual_lab)] if visual_lab else []),
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(items),
                "itemListElement": [{"@type": "ListItem", "position": n, "item": work_node(i)}
                                    for n, i in enumerate(items, 1)],
            },
        },
        breadcrumb_ld([("首頁", f"{SITE}/"), ("模版庫", url)]),
    ]
    meta = {"title": TEMPLATES_TITLE, "description": TEMPLATES_DESCRIPTION, "canonical": url}
    if not items and not demos and not visual_lab:
        meta["robots"] = "noindex, follow"
    return page_document(meta, body, graph)


# ── 首頁 marker 區塊（LP-08）──────────────────────────────
# 首頁 index.html 係人手檔；生成器只改以下三組 marker 之間嘅內容（同 build_tutorial_hubs.py 一樣做法），
# 另外按首頁顯示字更新 <link data-lp-fonts> 字體子集連結。三組 marker 唔齊就一個字都唔郁。
HOME: Path = ROOT / "index.html"
HOME_MARKERS: dict[str, tuple[str, str]] = {
    "services": ("<!-- SERVICES-ENTRY-START -->", "<!-- SERVICES-ENTRY-END -->"),
    "works": ("<!-- WORKS-FEATURED-START -->", "<!-- WORKS-FEATURED-END -->"),
    "templates": ("<!-- TEMPLATES-ENTRY-START -->", "<!-- TEMPLATES-ENTRY-END -->"),
    "public_demos": ("<!-- PUBLIC-IMMERSIVE-DEMO-START -->", "<!-- PUBLIC-IMMERSIVE-DEMO-END -->"),
    "architecture": ("<!-- PUBLIC-ARCHITECTURE-START -->", "<!-- PUBLIC-ARCHITECTURE-END -->"),
}
HOME_INDENT: str = "    "  # marker 行縮排（喺 <div class="lp-container"> 入面）
HOME_WORKS_MAX: int = 6  # 首頁精選作品最多幾件
HOME_FONT_LINK_RX = re.compile(r'<link rel="stylesheet" data-lp-fonts href="[^"]*">')
# 首頁字體子集固定加埋 0–9：件數、序號變咗都唔使改字體連結（作品同步 PR 只准改 marker 區塊）
HOME_FONT_EXTRA: str = "0123456789"


def home_block(key: str, inner: str) -> str:
    """包一組首頁 marker（含縮排、結尾換行），畀 replace_block 用。

    Args:
        key: HOME_MARKERS 嘅 key。
        inner: marker 之間嘅 HTML（每行已含縮排）。
    Returns:
        區塊文字。
    """
    start, end = HOME_MARKERS[key]
    return f"{HOME_INDENT}{start}\n{inner}\n{HOME_INDENT}{end}\n"


def render_home_services(data: dict[str, Any], nav: dict[str, Any]) -> str:
    """首頁「四步一條龍」：四項主服務串成一條線（連服務細頁）＋其餘服務做附加格。

    Args:
        data: services.json。
        nav: site_nav.json（收費頁上線先出收費連結）。
    Returns:
        SERVICES-ENTRY marker 區塊。
    """
    ov = data["overview"]
    services = sorted(data["services"], key=lambda s: s["order"])
    by_slug = {s["slug"]: s for s in services}
    chain = ov["chain"]
    steps = render_steps(
        [{"title": c["title"], "detail": c["detail"]} for c in chain],
        labels=[f"{i + 1:02d} · {by_slug[c['service']]['nav_name']}" for i, c in enumerate(chain)],
        links=[f"/services/{c['service']}/" for c in chain],
    )
    in_chain = {c["service"] for c in chain}
    extras = []
    for s in services:
        if s["slug"] in in_chain:
            continue
        extras.append(
            f'<div class="lp-panel lp-panel--tone lp-hsvc__extra" data-lp-reveal>'
            f'<span class="lp-label">{s["order"]:02d} · 附加服務</span>'
            f'<h3>{E(s["name"])}</h3><p>{E(s["short"])}</p>'
            f'<a class="lp-more" href="/services/{E(s["slug"])}/">了解詳情 →</a></div>'
        )
    more = ['<a class="lp-more" href="/services/">看五項服務 →</a>']
    if nav_live(nav, "pricing"):
        more.append('<a class="lp-more" href="/pricing/">看收費方案 →</a>')
    all_panel = (f'<div class="lp-panel lp-panel--ink lp-hsvc__all" data-lp-reveal>'
                 f'<p class="lp-cap">可以單做一格，亦可以由頭做到尾。</p>{"".join(more)}</div>')
    i2 = HOME_INDENT
    inner = (f"{i2}{render_chap(ov['chain_title'], ov['chain_lead'])}\n"
             f"{i2}{steps}\n"
             f'{i2}<div class="lp-page lp-hsvc">\n'
             + "".join(f"{i2}  {x}\n" for x in extras + [all_panel])
             + f"{i2}</div>")
    return home_block("services", inner)


def home_featured(works: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """揀首頁精選作品：featured=true 嘅優先；一件都冇標 featured 就用最新嘅。最多 HOME_WORKS_MAX 件。

    Args:
        works: 已排序（新到舊）嘅作品。
    Returns:
        首頁要顯示嘅作品。
    """
    feat = [w for w in works if w.get("featured")]
    return (feat or works)[:HOME_WORKS_MAX]


def render_home_works(works: list[dict[str, Any]], data: dict[str, Any]) -> str:
    """首頁「精選作品」：有作品＝作品卡（最多 6 件）；0 件＝「作品整理中」＋三篇製作實錄。

    Args:
        works: 已排序作品（傳 [] 就出空狀態；計字體子集時都用空狀態版）。
        data: services.json。
    Returns:
        WORKS-FEATURED marker 區塊。
    """
    by_slug = {s["slug"]: s for s in data["services"]}
    i2 = HOME_INDENT
    picked = home_featured(works)
    if picked:
        cards = "".join(f"{i2}  {render_work_card(w, by_slug)}\n" for w in picked)
        body = f'{i2}<ul class="lp-wgrid lp-wfeat">\n{cards}{i2}</ul>'
    else:
        tut = "".join(f'<li><a href="{E(u)}">{E(page_title_of(u))}</a></li>' for u in WORKS_TUTORIALS)
        body = (f'{i2}<div class="lp-page lp-wempty">\n'
                f'{i2}  <div class="lp-panel lp-panel--tone lp-wempty__main" data-lp-reveal>'
                f'<h3>作品整理中</h3>'
                f'<p>我們正逐件整理可公開的作品。想先了解做法，可以看製作實錄：</p>'
                f'<ul class="lp-list">{tut}</ul></div>\n'
                f'{i2}  <div class="lp-panel lp-panel--ink lp-wempty__side" data-lp-reveal>'
                f'<b class="lp-wempty__big" aria-hidden="true">待續</b><p class="lp-cap">下回預告</p>'
                f'<p>作品經確認可以公開後，會放在這裏，每件附做法、相關服務和完成日期。</p></div>\n'
                f"{i2}</div>")
    more = f'{i2}<p class="lp-block__more"><a class="lp-more" href="/works/">看全部作品 →</a></p>'
    return home_block("works", f"{body}\n{more}")


def render_home_templates(tf: dict[str, Any]) -> str:
    """首頁「模版入口」：三類模版各一格，件數由 templates.json 計（唔寫死）。

    Args:
        tf: templates.json（已驗證）。
    Returns:
        TEMPLATES-ENTRY marker 區塊。
    """
    i2 = HOME_INDENT
    tones = {"site": " lp-panel--tone", "comic": "", "video": " lp-panel--cobalt"}  # 三格輪流換底，唔好三張一樣
    cells = []
    for kind, meta in TEMPLATE_KINDS.items():
        n = sum(1 for it in tf.get("items", []) if it.get("kind") == kind)
        count = f"{n} 款" if n else "整理中"
        cells.append(
            f'{i2}  <li class="lp-panel lp-tentry__item{tones.get(kind, "")}" data-lp-reveal>'
            f'<h3>{E(meta["label"])}</h3><p class="lp-label">{E(count)}</p><p>{E(meta["lead"])}</p>'
            f'<a class="lp-more" href="/templates/#{kind}">選模版 →</a></li>\n'
        )
    return home_block("templates", f'{i2}<ul class="lp-tentry">\n{"".join(cells)}{i2}</ul>')


def render_home_public_demos() -> str:
    demos = public_demo_data()["demos"]
    rows = []
    for x in demos:
        anchor = "immersive-business-web" if x["id"] == "immersive-bookstore" else "editing-effects-case"
        rows.append(f"""    <article class="sr-case-path" id="{anchor}">
      <div><p class="sr-kicker">{E(x["kind"])} · 原創概念</p><h3>{E(x["name"])}</h3><p>{E(x["description"])}</p></div>
      <div><span class="sr-status">可操作公開示範</span><p class="sr-portal-note">{E(x["scope"])}</p><a class="lp-more" href="{E(x["url"])}">{E(x["action"])} →</a><a class="lp-more" href="/templates/#concept-demos">看全部概念模板 →</a><a class="lp-more" href="{DEMO_BRIEF_ANCHORS[x["id"]]}">項目需求／電郵草稿 →</a></div>
    </article>""")
    return home_block("public_demos","\n".join(rows))


def render_home_public_architecture() -> str:
    return home_block("architecture",f"""    <div class="sr-case-path" id="macau-architecture-journal">
      <div><p class="sr-kicker">MACAU · ARCHITECTURAL STORYTELLING</p><h3>澳門建築影像誌</h3><p>六篇公開建築故事與官方資料來源，清楚標示現存建築、歷史資料與視覺演繹。盧家大屋有獨立的32秒無聲現代相片圖解；原歷史影片仍待權利與史實審核。從百科、案例及製作教學進入建築影像方案。</p><a class="lp-btn lp-btn--pri" href="{ARCHITECTURE_HUB}">探索六個建築案例</a> <a class="lp-more" href="{ARCHITECTURE_ATLAS}">搜尋澳門建築圖鑑 →</a></div>
      <ol><li><a href="https://cloudpipemo.com/macao">澳門百科 · 查閱城市知識 ↗</a></li><li><a href="#sr-case-title">大三巴牌坊 · 已核實作品成果數據 ↗</a></li><li><a href="{ARCHITECTURE_HUB}lou-kau-mansion/#photo-essay">盧家大屋 · 無聲現代相片圖解 ↗</a></li><li><a href="/tutorials/macao-cartoon-5-steps/">澳門動畫 · 另篇公開製作教學 ↗</a></li><li><a href="#contact">建築影像與三維空間 · 查詢方案 ↗</a></li></ol>
    </div>""")


def home_font_href(text: str, data: dict[str, Any]) -> str:
    """首頁字體子集連結：按首頁顯示字計，但精選作品區一律用「空狀態」版本計。

    咁樣作品增減（同步 PR）唔會改到 marker 以外嘅字體連結；首頁作品卡標題用正文字體顯示
    （landing.css `.lp-wfeat`），唔靠顯示字體子集。

    Args:
        text: 首頁全文（已更新 marker 區塊）。
        data: services.json。
    Returns:
        fonts.googleapis.com 網址（未做 HTML 轉義）。
    """
    start, end = HOME_MARKERS["works"]
    text, _ = replace_block(text, start, end, render_home_works([], data), None)
    body = text[text.find("<body"):text.rfind("</body>")]
    return font_href(body + f"<h1>{HOME_FONT_EXTRA}</h1>")


def update_home(text: str, data: dict[str, Any], nav: dict[str, Any], works: list[dict[str, Any]],
                tf: dict[str, Any]) -> tuple[str | None, list[str]]:
    """更新首頁三組 marker 區塊同字體連結。

    Args:
        text: 首頁原文。
        data: services.json。
        nav: site_nav.json。
        works: 已排序作品。
        tf: templates.json。
    Returns:
        (新內容；marker 唔齊就 None＝唔郁首頁, 警告清單)。
    """
    missing = [s for pair in HOME_MARKERS.values() for s in pair if text.count(s) != 1]
    if missing:
        return None, [f"首頁 marker 唔齊：{'、'.join(missing)}"]
    blocks = {"services": render_home_services(data, nav), "works": render_home_works(works, data),
              "templates": render_home_templates(tf), "public_demos": render_home_public_demos(), "architecture": render_home_public_architecture()}
    new = text
    for key, block in blocks.items():
        new, _ = replace_block(new, *HOME_MARKERS[key], block, None)
    warnings: list[str] = []
    m = HOME_FONT_LINK_RX.search(new)
    if m:
        link = f'<link rel="stylesheet" data-lp-fonts href="{E(home_font_href(new, data))}">'
        new = new[:m.start()] + link + new[m.end():]
    else:
        warnings.append('首頁冇 <link rel="stylesheet" data-lp-fonts …>，字體子集冇更新')
    return new, warnings


# ── 舊頁統一導覽／頁尾（LP-09）─────────────────────────────
# 人手寫嘅舊頁（正文唔郁）：只換三組 marker 區塊——head 內樣式引入、<header> 導覽、<footer> 頁尾。
# 教學 hub（tools/build_tutorial_hubs.py）亦 import 下面 shell_parts／shell_head，確保導覽頁尾同一個來源。
SHELL_PAGES: dict[str, str] = {"about.html": "about"}  # 檔（相對 repo）→ 導覽 aria-current 嘅 key
SHELL_MARKERS: dict[str, tuple[str, str]] = {
    "head": ("<!-- SITE-SHELL-HEAD-START -->", "<!-- SITE-SHELL-HEAD-END -->"),
    "nav": ("<!-- SITE-NAV-START -->", "<!-- SITE-NAV-END -->"),
    "footer": ("<!-- SITE-FOOTER-START -->", "<!-- SITE-FOOTER-END -->"),
}
SHELL_INDENT: str = "  "  # 舊頁 marker 縮排


def shell_parts(nav: dict[str, Any], data: dict[str, Any], active: str) -> dict[str, str]:
    """舊頁用嘅導覽同頁尾（同新頁同一個 render_nav／render_footer，只係加 shell class）。

    Args:
        nav: site_nav.json。
        data: services.json（聯絡、服務清單）。
        active: 當前頁 key（例如 about、tutorials）。
    Returns:
        {"nav": <header> HTML, "footer": <footer> HTML}。
    """
    contact = data["contact"]
    services = sorted(data["services"], key=lambda s: s["order"])
    return {"nav": render_nav(nav, active, contact, has_video=False, shell=True),
            "footer": render_footer(nav, services, contact, has_video=False, shell=True)}


def shell_head(display_html: str) -> str:
    """舊頁 <head> 要加嘅引入：字體子集（只含導覽／頁尾顯示字）＋ landing.css。唔載 landing.js（導覽唔使 JS）。

    Args:
        display_html: 導覽＋頁尾 HTML（用嚟計字體子集）。
    Returns:
        多行 HTML（未縮排）。
    """
    return ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" data-lp-fonts href="{E(font_href(display_html))}">\n'
            '<link rel="stylesheet" href="/assets/landing.css">')


def indent_block(start: str, end: str, inner: str, indent: str = SHELL_INDENT) -> str:
    """包一組 marker（每行加縮排、結尾換行），畀 replace_block 用。"""
    body = "\n".join(indent + ln if ln else ln for ln in inner.split("\n"))
    return f"{indent}{start}\n{body}\n{indent}{end}\n"


def update_shell_page(text: str, nav: dict[str, Any], data: dict[str, Any], active: str) -> str | None:
    """更新舊頁三組 marker（head 引入、導覽、頁尾）；marker 唔齊就回 None（唔郁、唔自動補）。

    Args:
        text: 舊頁原文。
        nav: site_nav.json。
        data: services.json。
        active: 當前頁 key。
    Returns:
        新內容；marker 唔齊回 None。
    """
    if any(text.count(m) != 1 for pair in SHELL_MARKERS.values() for m in pair):
        return None
    parts = shell_parts(nav, data, active)
    parts["head"] = shell_head(parts["nav"] + parts["footer"])
    new = text
    for key, (start, end) in SHELL_MARKERS.items():
        new, _ = replace_block(new, start, end, indent_block(start, end, parts[key]), None)
    return new


# ── 共用檔 marker 區塊 ────────────────────────────────────
def replace_block(text: str, start: str, end: str, block: str, insert_before: str | None) -> tuple[str, bool]:
    """替換 marker 區塊；marker 唔見咗就自動補返（自癒）。

    Args:
        text: 原檔內容。
        start: 開始 marker。
        end: 結束 marker。
        block: 新區塊（包 marker 本身，結尾有換行）。
        insert_before: marker 唔見咗時插喺呢個字串之前；None＝加喺檔尾。
    Returns:
        (新內容, 係咪自動補返 marker)。
    """
    i, j = text.find(start), text.find(end)
    if i >= 0 and j > i:
        line_start = text.rfind("\n", 0, i) + 1  # 由該行開頭（含縮排）開始換
        line_end = text.find("\n", j)
        line_end = len(text) if line_end < 0 else line_end + 1
        return text[:line_start] + block + text[line_end:], False
    if insert_before and insert_before in text:
        k = text.rfind(insert_before)
        return text[:k] + block + text[k:], True
    return text.rstrip("\n") + "\n" + block, True


def sitemap_block(entries: list[tuple[str, str, str]]) -> str:
    """sitemap LANDING 區塊。

    Args:
        entries: [(網址, lastmod, priority)]。
    Returns:
        區塊文字（含 marker、結尾換行）。
    """
    rows = ["  <!-- LANDING-START -->"]
    for loc, lastmod, prio in entries:
        rows += ["  <url>", f"    <loc>{E(loc)}</loc>", f"    <lastmod>{lastmod}</lastmod>",
                 "    <changefreq>monthly</changefreq>", f"    <priority>{prio}</priority>", "  </url>"]
    rows.append("  <!-- LANDING-END -->")
    return "\n".join(rows) + "\n"


def llms_block(entries: list[tuple[str, str]]) -> str:
    """llms.txt LANDING 區塊（每個網址後加一句說明）。

    Args:
        entries: [(網址, 說明)]。
    Returns:
        區塊文字（含 marker、結尾換行）。
    """
    rows = ["# LANDING-START"] + [f"- {u} ：{d}" for u, d in entries] + ["# LANDING-END"]
    return "\n".join(rows) + "\n"


# ── 主程式 ────────────────────────────────────────────────
def build(check: bool, portfolio_path: Path = PORTFOLIO_JSON, out_root: Path = ROOT) -> tuple[list[str], list[str]]:
    """生成全部輸出。

    Args:
        check: True＝只比對唔寫檔。
        portfolio_path: 作品資料（預設 data/portfolio.json；本機試版面可指定測試檔）。
        out_root: 輸出根目錄（預設 repo；試版面時指去 repo 以外，repo 一個字都唔郁）。
            sitemap／llms 一律由 repo 讀原檔，改好嘅版本寫去 out_root。
    Returns:
        (有改動／會改動嘅檔案清單, 警告清單)。
    """
    data, nav = load_json(SERVICES_JSON), load_json(NAV_JSON)
    sitemap_text = SITEMAP.read_text(encoding="utf-8")
    llms_text = LLMS.read_text(encoding="utf-8")
    locs = set(sitemap_locs(sitemap_text))
    errs = validate(data, nav, locs)
    errs += [f"空狀態教學連結 {u} 唔喺 sitemap" for u in WORKS_TUTORIALS if f"{SITE}{u}" not in locs]
    pf: Any = None
    try:
        pf = load_json(portfolio_path)
    except (OSError, ValueError) as exc:
        errs.append(f"讀唔到 portfolio：{type(exc).__name__}")
    if pf is not None:
        roots = [out_root] + ([ROOT] if out_root != ROOT else [])
        errs += validate_portfolio(pf, {s["slug"] for s in data["services"]}, roots)
    tf: Any = {"schema": TEMPLATES_SCHEMA, "revision": 0, "updated": None,
               "groups": [{"kind": k, "label": v["label"]} for k, v in TEMPLATE_KINDS.items()], "items": []}
    if TEMPLATES_JSON.is_file():  # 冇檔＝0 款（模版頁空狀態）
        try:
            tf = load_json(TEMPLATES_JSON)
        except (OSError, ValueError) as exc:
            errs.append(f"讀唔到 templates.json：{type(exc).__name__}")
            tf = None
    if tf is not None:
        roots_t = [out_root] + ([ROOT] if out_root != ROOT else [])
        errs += validate_templates(tf, roots_t)
    if errs:
        raise SystemExit("資料檢查唔過，冇生成任何檔：\n  - " + "\n  - ".join(errs))

    services = sorted(data["services"], key=lambda s: s["order"])
    works = sorted_works(pf)
    outputs: dict[str, str] = {"services/index.html": render_services_index(data, nav)}
    for s in services:
        outputs[f"services/{s['slug']}/index.html"] = render_service_detail(s, data, nav, works)
    outputs["pricing/index.html"] = render_pricing(data, nav)
    outputs["works/index.html"] = render_works_index(pf, data, nav)
    for w in works:
        outputs[f"works/{w['slug']}/index.html"] = render_work_detail(w, works, data, nav)
    outputs["templates/index.html"] = render_templates_index(tf, data, nav)

    updated = data["updated"]
    sm_entries = [(f"{SITE}/services/", updated, "0.8")] + [
        (f"{SITE}/services/{s['slug']}/", updated, "0.7") for s in services] + [
        (f"{SITE}/pricing/", updated, "0.7")]
    llms_entries = [(f"{SITE}/services/", "服務總覽（AEO／SEO／GEO 規劃、品牌網站、短片宣傳、平台設計、教學文章網站）")] + [
        (f"{SITE}/services/{s['slug']}/", f"{s['name']}服務說明") for s in services] + [
        (f"{SITE}/pricing/", "收費方案（五項服務套餐框架同單項加購，按需求報價；付款方式、合作流程、常見問題）")]
    # 作品：llms 一律列 /works/；sitemap 要有第一件作品先加（空狀態 noindex，唔入 sitemap）
    demo_data = public_demo_data()
    demos = demo_data["demos"]
    llms_entries.append((f"{SITE}/works/", "公開原創互動概念示範、製作實錄及經審核作品（概念示範與客戶作品分開）"))
    llms_entries += [(f"{SITE}/works/{w['slug']}/", f"作品：{w['title']}") for w in works]
    if works or demos:
        sm_entries.append((f"{SITE}/works/", max(pf["updated"] or "", demo_data["updated"]), "0.7"))
        sm_entries += [(f"{SITE}/works/{w['slug']}/", w["date"], "0.6") for w in works]
    # 模版庫：有模版先入 sitemap（lastmod＝資料嘅 updated，唔用今日）
    llms_entries.append((f"{SITE}/templates/", "模版庫（網站風格、漫畫風格、短片模版；每款附預覽或文字說明同適合用途）"
                         + ("" if tf["items"] else "；目前整理中")))
    if tf["items"] or demos:
        sm_entries.append((f"{SITE}/templates/", max(tf["updated"] or "", demo_data["updated"]), "0.6"))
    llms_entries += [(SITE+x["url"], x["name"]+"（原創概念示範，非客戶成果）") for x in demos]
    visual_lab = public_visual_lab()
    if visual_lab:
        sm_entries.append((SITE+visual_lab["url"], visual_lab["updated"], "0.6"))
        llms_entries.append((SITE+visual_lab["url"], visual_lab["name"]+"："+visual_lab["description"]))
    architecture = public_architecture_data()
    llms_entries.append((architecture["hubCanonical"], "澳門建築影像誌：六篇原創史料文字與公共來源；盧家大屋另有已核授權無聲相片圖解，原片仍審核"))
    llms_entries.append((SITE+ARCHITECTURE_ATLAS, "澳門建築圖鑑：完整文化局世遺22個建築文物點及8個廣場，另選錄現代及其他地標；每項附公開來源與核對日，非完整城市建築清冊"))
    llms_entries += [(x["canonical"], x["title"]+"（公開文字與來源）" + ("；獨立32秒無聲現代相片圖解" if x["slug"]=="lou-kau-mansion" else "；原影片未公開")) for x in architecture["articles"]]


    warnings: list[str] = []
    new_sitemap, healed = replace_block(sitemap_text, "<!-- LANDING-START -->", "<!-- LANDING-END -->",
                                        sitemap_block(sm_entries), "</urlset>")
    if healed:
        warnings.append("sitemap.xml 冇 LANDING marker，已喺 </urlset> 前補返")
    new_sitemap, _ = replace_block(new_sitemap, "<!-- PUBLIC-DEMO-SITEMAP-START -->", "<!-- PUBLIC-DEMO-SITEMAP-END -->", public_demo_sitemap(demo_data), "</urlset>")
    new_sitemap, _ = replace_block(new_sitemap, "<!-- PUBLIC-ARCHITECTURE-SITEMAP-START -->", "<!-- PUBLIC-ARCHITECTURE-SITEMAP-END -->", public_architecture_sitemap(architecture), "</urlset>")
    new_llms, healed = replace_block(llms_text, "# LANDING-START", "# LANDING-END", llms_block(llms_entries), None)
    if healed:
        warnings.append("llms.txt 冇 LANDING marker，已喺檔尾補返")
    outputs["sitemap.xml"] = new_sitemap
    outputs["llms.txt"] = new_llms

    # 首頁：三組 marker 齊先改（同 build_tutorial_hubs.py 一樣）；唔齊就印一句、首頁一個字都唔郁
    new_home, home_warn = update_home(HOME.read_text(encoding="utf-8"), data, nav, works, tf)
    if new_home is None:
        print("home markers not found; home not touched")
    else:
        outputs["index.html"] = new_home
    warnings += home_warn

    # 舊頁（about.html）：統一導覽／頁尾 marker；唔齊就警告、唔郁
    for rel_path, active in SHELL_PAGES.items():
        new_page = update_shell_page((ROOT / rel_path).read_text(encoding="utf-8"), nav, data, active)
        if new_page is None:
            warnings.append(f"{rel_path} 導覽／頁尾 marker 唔齊，冇更新")
        else:
            outputs[rel_path] = new_page

    changed: list[str] = []
    for rel_path, content in outputs.items():
        path = out_root / rel_path
        old = path.read_text(encoding="utf-8") if path.is_file() else None
        if old == content:
            continue  # 內容一樣就唔寫（冪等）
        changed.append(rel_path)
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")

    # 已唔再存在嘅服務／作品資料夾：只刪帶生成標記嘅 index.html（作品被撤回、改 slug 都靠呢步清走舊頁）
    for folder, keep in (("services", {s["slug"] for s in services}), ("works", {w["slug"] for w in works})):
        base = out_root / folder
        if not base.is_dir():
            continue
        for sub in sorted(p for p in base.iterdir() if p.is_dir() and p.name not in keep):
            f = sub / "index.html"
            if f.is_file() and GENERATED_COMMENT[:30] in f.read_text(encoding="utf-8")[:2000]:
                changed.append(f"{folder}/{sub.name}/index.html（刪除）")
                if not check:
                    f.unlink()
                    if not any(sub.iterdir()):
                        sub.rmdir()
    return changed, warnings


def release_gate() -> list[str]:
    """上線閘：pricing_mode=todo 而仍有 price=null → 唔准上線。

    Returns:
        阻擋原因清單；空＝可以上線。
    """
    data = load_json(SERVICES_JSON)
    if data.get("pricing_mode") != "todo":
        return []
    nulls = [f"{s['slug']}/{t['id']}" for s in data["services"] for t in s.get("tiers", []) if t.get("price") is None]
    nulls += [f"addon/{a['id']}" for a in data.get("addons", []) if a.get("price") is None]
    return [f"pricing_mode=todo，仍有 {len(nulls)} 格未定價"] if nulls else []


def main(argv: list[str] | None = None) -> int:
    """程式入口。

    Args:
        argv: 命令列參數（測試用）。
    Returns:
        結束碼：0 成功；1 --check 有差異或 --release 唔過；2 --out 指錯位置。
    """
    ap = argparse.ArgumentParser(description="官網商業頁生成器")
    ap.add_argument("--check", action="store_true", help="只比對唔寫檔；有差異 exit 1")
    ap.add_argument("--release", action="store_true", help="上線閘：未定價而 pricing_mode=todo → exit 1")
    ap.add_argument("--portfolio", type=Path, default=PORTFOLIO_JSON,
                    help="作品資料檔（預設 data/portfolio.json；本機試版面先指定其他檔）")
    ap.add_argument("--out", type=Path, default=ROOT,
                    help="輸出根目錄（預設 repo；試版面時指去 repo 以外嘅暫存資料夾）")
    args = ap.parse_args(argv)

    if args.release:
        blocked = release_gate()
        for b in blocked:
            print(f"RELEASE BLOCKED: {b}")
        if blocked:
            return 1

    out_root = args.out.expanduser().resolve()
    portfolio = args.portfolio.expanduser().resolve()
    if ROOT in out_root.parents:
        print("--out 唔可以指去 repo 入面嘅子資料夾（試版面要放 repo 以外）")
        return 2
    changed, warnings = build(check=args.check, portfolio_path=portfolio, out_root=out_root)
    for w in warnings:
        print(f"WARN: {w}")
    if args.check:
        print("無差異" if not changed else "有差異：\n  " + "\n  ".join(changed))
        return 1 if changed else 0
    print("已更新：\n  " + "\n  ".join(changed) if changed else "冇改動（已係最新）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
