#!/usr/bin/env python3
"""官網 landing 頁驗收閘（只用 Python 3 標準庫）。

用法例子：
    # 離線檢查（唔帶任何檢查旗標 = 跑晒全部離線檢查）
    python3 tools/check_landing.py
    python3 tools/check_landing.py --canonical --sitemap --llms --jsonld

    # 網址檢查：基線網址＋新頁逐個 GET（唔跟轉址），要全部 200，HTML 頁 canonical 要等於 sitemap 網址
    python3 tools/check_landing.py --urls --base https://smartrealm.vercel.app --baseline tools/sitemap_baseline.txt
    python3 tools/check_landing.py --urls --base http://localhost:3190

    # 已下架網址仍然轉址（只可對正式站／預覽站跑，本機 http.server 唔識 vercel.json）
    python3 tools/check_landing.py --redirects --base https://smartrealm.vercel.app

    # 共用檔 marker 以外內容冇郁、保護檔冇改
    python3 tools/check_landing.py --markers-only-diff origin/main --protected origin/main

結束碼：0 = 全部通過（SKIP 唔當失敗）；1 = 有 FAIL；2 = 參數錯誤。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

# ── 基本常數 ──────────────────────────────────────────────
ROOT: Path = Path(__file__).resolve().parent.parent  # repo 根目錄
SITE: str = "https://smartrealm.vercel.app"  # 正式網址（canonical 一律以此為準）
GENERATED_MARK: str = "<!-- generated:build_landing_pages"  # 生成器寫喺每個新頁檔頭嘅標記
LANDING_DIRS: tuple[str, ...] = ("services", "pricing", "works", "templates")  # 新頁所在資料夾
USER_AGENT: str = "smartrealm-check-landing/1.0 (site QA)"

# 共用檔入面嘅 marker 區塊：(檔名, 開始字串, 結束字串)
MARKERS: tuple[tuple[str, str, str], ...] = (
    ("index.html", "<!-- TUTORIAL-CATEGORIES-START -->", "<!-- TUTORIAL-CATEGORIES-END -->"),
    ("index.html", "<!-- SERVICES-ENTRY-START -->", "<!-- SERVICES-ENTRY-END -->"),
    ("index.html", "<!-- WORKS-FEATURED-START -->", "<!-- WORKS-FEATURED-END -->"),
    ("index.html", "<!-- TEMPLATES-ENTRY-START -->", "<!-- TEMPLATES-ENTRY-END -->"),
    ("sitemap.xml", "<!-- LANDING-START -->", "<!-- LANDING-END -->"),
    ("llms.txt", "# LANDING-START", "# LANDING-END"),
)

# 保護檔：landing 工作唔准改（llms.txt 例外，只准改 LANDING 區塊）
# 用 :(glob) 令 * 只配根目錄一層（例如 IndexNow key 檔），唔會誤中 tools/ 入面嘅檔
PROTECTED_PATTERNS: tuple[str, ...] = (
    "vercel.json", "middleware.js", "robots.txt", "articles/", ":(glob)google*.html",
    "BingSiteAuth.xml", ":(glob)*.txt", ".well-known/",
)

# 無來源宣稱詞（新頁可見文字唔准出現）
BANNED_PATTERNS: tuple[tuple[str, str], ...] = (
    ("首個", r"首個"),
    ("唯一", r"唯一"),
    ("領先", r"領先"),
    ("最佳", r"最佳"),
    ("第一", r"第一(?!身視角)"),
    ("No.1", r"No\.?\s?1\b"),
    ("保證", r"保證"),
    ("百分比", r"\d[\d,.]*\s*[%％]"),
)
# emoji 檢查時准用嘅符號（Unicode So／Sk 類別入面嘅例外）
EMOJI_ALLOW: frozenset[str] = frozenset("→←↑↓↗↘©®™°")


# ── 結果記錄 ──────────────────────────────────────────────
@dataclass
class CheckResult:
    """一項檢查嘅結果。

    Attributes:
        name: 檢查名（例如 "urls"）。
        status: "PASS"／"FAIL"／"SKIP"／"WARN"／"TODO"。
        summary: 一句總結（有數字）。
        details: 逐項明細（失敗網址、錯誤原因等）。
        data: 機讀資料（寫入 --json 報告）。
    """

    name: str
    status: str
    summary: str
    details: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)


# ── 共用小工具 ────────────────────────────────────────────
def norm_url(url: str) -> str:
    """將網址百分號解碼並去頭尾空白，用嚟比較 sitemap 同 canonical。

    Args:
        url: 原始網址。
    Returns:
        解碼後網址（sitemap 用百分號編碼、canonical 用中文原字，解碼後應相同）。
    """
    return urllib.parse.unquote(url.strip())


class PageParser(HTMLParser):
    """解析一頁 HTML：抽 canonical、og:url、JSON-LD、可見文字。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonicals: list[str] = []
        self.og_urls: list[str] = []
        self.jsonld_blocks: list[str] = []
        self.text_parts: list[str] = []
        self._skip_depth: int = 0  # 喺 <script>/<style> 入面就唔收可見文字
        self._in_jsonld: bool = False
        self._jsonld_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href", ""))
        elif tag == "meta" and a.get("property", "").lower() == "og:url":
            self.og_urls.append(a.get("content", ""))
        elif tag in ("script", "style", "noscript", "template"):
            self._skip_depth += 1
            if tag == "script" and a.get("type", "").lower() == "application/ld+json":
                self._in_jsonld = True
                self._jsonld_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "template") and self._skip_depth:
            self._skip_depth -= 1
            if tag == "script" and self._in_jsonld:
                self.jsonld_blocks.append("".join(self._jsonld_buf))
                self._in_jsonld = False

    def handle_data(self, data: str) -> None:
        if self._in_jsonld:
            self._jsonld_buf.append(data)
        elif not self._skip_depth:
            self.text_parts.append(data)

    @property
    def visible_text(self) -> str:
        """回傳頁面可見文字（已合併空白）。"""
        return re.sub(r"\s+", " ", " ".join(self.text_parts)).strip()


def parse_page(text: str) -> PageParser:
    """解析 HTML 字串。

    Args:
        text: HTML 原文。
    Returns:
        已 feed 完嘅 PageParser。
    """
    p = PageParser()
    p.feed(text)
    p.close()
    return p


def read(path: Path) -> str:
    """以 UTF-8 讀檔。

    Args:
        path: 檔案路徑。
    Returns:
        檔案內容。
    """
    return path.read_text(encoding="utf-8")


def generated_pages() -> list[Path]:
    """搵出所有由 build_landing_pages.py 生成嘅新頁（檔頭有生成標記）。

    Returns:
        排好序嘅 index.html 路徑清單；生成器未有時係空清單。
    """
    pages: list[Path] = []
    for d in LANDING_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("index.html")):
            if GENERATED_MARK in read(f)[:2000]:
                pages.append(f)
    return pages


def expected_canonical(page: Path) -> str:
    """由檔案位置推算應有 canonical（資料夾頁一律有斜線結尾）。

    Args:
        page: 例如 services/aeo-seo-geo/index.html。
    Returns:
        例如 https://smartrealm.vercel.app/services/aeo-seo-geo/。
    """
    rel = page.relative_to(ROOT).parent.as_posix()
    return f"{SITE}/" if rel == "." else f"{SITE}/{rel}/"


def url_to_local(url: str) -> Path | None:
    """將正式站網址對返 repo 入面嘅檔案（用於離線比 canonical）。

    Args:
        url: sitemap 網址。
    Returns:
        本機檔案路徑；對唔到就回傳 None。
    """
    path = norm_url(urllib.parse.urlsplit(url).path)
    if path.endswith("/"):
        cand = [ROOT / path.lstrip("/") / "index.html"]
    elif Path(path).suffix:
        cand = [ROOT / path.lstrip("/")]
    else:
        cand = [ROOT / (path.lstrip("/") + ".html"), ROOT / path.lstrip("/") / "index.html"]
    for c in cand:
        if c.is_file():
            return c
    return None


def sitemap_locs(text: str) -> list[str]:
    """抽出 sitemap 全部 <loc>。

    Args:
        text: sitemap.xml 內容。
    Returns:
        網址清單（保持原有編碼）。
    """
    return [html.unescape(m) for m in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", text)]


def block_between(text: str, start: str, end: str) -> str | None:
    """取兩個 marker 之間嘅內容。

    Args:
        text: 全文。
        start: 開始 marker。
        end: 結束 marker。
    Returns:
        中間內容；任何一個 marker 唔存在就回傳 None。
    """
    i, j = text.find(start), text.find(end)
    if i < 0 or j < 0 or j < i:
        return None
    return text[i + len(start):j]


def load_baseline(path: Path) -> list[str]:
    """讀基線網址檔（# 開頭係註解）。

    Args:
        path: 基線檔路徑。
    Returns:
        網址清單。
    """
    return [ln.strip() for ln in read(path).splitlines() if ln.strip() and not ln.startswith("#")]


def pages_for(args: argparse.Namespace) -> list[Path]:
    """決定內容類檢查要掃邊啲頁：預設＝生成新頁；--home 加埋首頁；--pages 直接指定。

    Args:
        args: 命令列參數。
    Returns:
        頁面路徑清單。
    """
    if args.pages:
        return [Path(p).resolve() for p in args.pages]
    pages = generated_pages()
    if args.home:
        pages.append(ROOT / "index.html")
    return pages


def rel(p: Path) -> str:
    """顯示用相對路徑。"""
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


# ── HTTP（唔跟轉址）────────────────────────────────────────
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """令 urllib 唔自動跟轉址，3xx 直接以 HTTPError 拋出，方便記錄真實狀態碼。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def fetch(url: str, timeout: float = 20.0) -> tuple[int, dict[str, str], bytes]:
    """GET 一個網址（唔跟轉址）。

    Args:
        url: 目標網址。
        timeout: 逾時秒數。
    Returns:
        (狀態碼, 表頭(小寫鍵), 內容)；網絡錯誤時狀態碼為 0，內容放錯誤訊息。
    """
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, b""
    except Exception as e:  # 網絡／DNS／逾時
        return 0, {}, str(e).encode()


def rebase_url(url: str, base: str) -> str:
    """將正式站網址換成 --base 指定嘅主機（例如本機預覽）。

    Args:
        url: 正式站網址。
        base: 目標 base URL。
    Returns:
        換咗主機嘅網址。
    """
    parts = urllib.parse.urlsplit(url)
    return base.rstrip("/") + parts.path + (("?" + parts.query) if parts.query else "")


# ── 各項檢查 ──────────────────────────────────────────────
def check_urls(args: argparse.Namespace) -> CheckResult:
    """A1／A2：基線網址＋新頁（sitemap LANDING 區塊）全部 200，HTML 頁 canonical＝sitemap 網址。"""
    baseline = load_baseline(Path(args.baseline))
    landing_block = block_between(read(ROOT / "sitemap.xml"), "<!-- LANDING-START -->", "<!-- LANDING-END -->")
    extra = [u for u in sitemap_locs(landing_block or "") if u not in baseline]
    urls = baseline + extra
    rows: list[dict[str, Any]] = []
    not200: list[str] = []
    canon_bad: list[str] = []
    for i, url in enumerate(urls):
        if i:
            time.sleep(args.delay)  # 每個請求之間停一停，唔好轟炸網站
        target = rebase_url(url, args.base)
        code, headers, body = fetch(target)
        row: dict[str, Any] = {"url": url, "fetched": target, "status": code, "canonical": None, "canonical_ok": None}
        if code != 200:
            not200.append(f"{code}  {url}" + (f"  → {headers.get('location')}" if headers.get("location") else ""))
        elif "html" in headers.get("content-type", ""):
            p = parse_page(body.decode("utf-8", "replace"))
            canon = p.canonicals[0] if p.canonicals else ""
            ok = len(p.canonicals) == 1 and norm_url(canon) == norm_url(url)
            row.update(canonical=canon, canonical_ok=ok)
            if not ok:
                canon_bad.append(f"{url}\n      canonical={p.canonicals or '（冇）'}")
        rows.append(row)
        if args.verbose:
            print(f"  [{i + 1}/{len(urls)}] {code} {url}", file=sys.stderr)
    n200 = sum(r["status"] == 200 for r in rows)
    html_checked = sum(r["canonical_ok"] is not None for r in rows)
    status = "PASS" if not not200 and not canon_bad else "FAIL"
    summary = (f"{len(urls)} 個網址（基線 {len(baseline)}＋新頁 {len(extra)}）：200＝{n200}，非 200＝{len(not200)}；"
               f"canonical 檢查 {html_checked} 頁，對唔上＝{len(canon_bad)}")
    details = [f"非 200：{x}" for x in not200] + [f"canonical 不符：{x}" for x in canon_bad]
    return CheckResult("urls", status, summary, details, {"base": args.base, "rows": rows})


def check_redirects(args: argparse.Namespace) -> CheckResult:
    """A3：vercel.json 入面已下架網址仍回 301／308 去目的地（唔跟轉址）。"""
    redirects = json.loads(read(ROOT / "vercel.json")).get("redirects", [])
    bad: list[str] = []
    rows: list[dict[str, Any]] = []
    for i, r in enumerate(redirects):
        if i:
            time.sleep(args.delay)
        target = args.base.rstrip("/") + r["source"]
        code, headers, _ = fetch(target)
        loc = headers.get("location", "")
        dest_path = urllib.parse.urlsplit(urllib.parse.urljoin(target, loc)).path if loc else ""
        ok = code in (301, 308) and dest_path == r["destination"]
        rows.append({"source": r["source"], "status": code, "location": loc, "ok": ok})
        if not ok:
            bad.append(f"{code} {norm_url(r['source'])} → {loc or '（冇 Location）'}")
    good = len(redirects) - len(bad)
    return CheckResult("redirects", "PASS" if not bad else "FAIL",
                       f"{len(redirects)} 條轉址：正確 {good}，錯 {len(bad)}", bad, {"rows": rows})


def check_canonical(args: argparse.Namespace) -> CheckResult:
    """A4（一半）：每個生成頁 canonical＝og:url＝正式網址＋路徑＋斜線。"""
    pages = generated_pages()
    bad: list[str] = []
    for pg in pages:
        p = parse_page(read(pg))
        exp = expected_canonical(pg)
        if p.canonicals != [exp]:
            bad.append(f"{rel(pg)}：canonical={p.canonicals} 應為 {exp}")
        if p.og_urls and p.og_urls != [exp]:
            bad.append(f"{rel(pg)}：og:url={p.og_urls} 應為 {exp}")
    return CheckResult("canonical", "PASS" if not bad else "FAIL",
                       f"生成頁 {len(pages)} 個，錯 {len(bad)}" + ("（生成器未有，0 頁）" if not pages else ""), bad)


def check_sitemap(args: argparse.Namespace) -> CheckResult:
    """A4：LANDING 區塊 <loc>＝生成頁 canonical（一一對應）；另離線核對 sitemap 每個網址對應本機檔 canonical。"""
    text = read(ROOT / "sitemap.xml")
    details: list[str] = []
    # (1) LANDING 區塊 vs 生成頁
    block = block_between(text, "<!-- LANDING-START -->", "<!-- LANDING-END -->")
    pages = generated_pages()
    want = {norm_url(expected_canonical(p)) for p in pages if "noindex" not in read(p)[:4000]}
    have = {norm_url(u) for u in sitemap_locs(block or "")}
    if block is None and pages:
        details.append("sitemap.xml 冇 LANDING 區塊，但已有生成頁")
    for u in sorted(want - have):
        details.append(f"生成頁唔喺 sitemap LANDING 區塊：{u}")
    for u in sorted(have - want):
        details.append(f"LANDING 區塊有網址但冇對應生成頁（或該頁 noindex）：{u}")
    # (2) 全 sitemap 離線核對：每個 <loc> 對到本機檔，且 canonical 一致
    locs = sitemap_locs(text)
    offline_bad = 0
    for u in locs:
        f = url_to_local(u)
        if f is None:
            details.append(f"sitemap 網址對唔到本機檔：{norm_url(u)}")
            offline_bad += 1
            continue
        if f.suffix != ".html":
            continue  # llms.txt 等非 HTML 唔檢 canonical
        canon = parse_page(read(f)).canonicals
        if len(canon) != 1 or norm_url(canon[0]) != norm_url(u):
            details.append(f"canonical≠loc：{norm_url(u)}  canonical={canon}")
            offline_bad += 1
    dup = len(locs) - len(set(map(norm_url, locs)))
    if dup:
        details.append(f"sitemap 有 {dup} 個重複網址")
    summary = (f"sitemap 共 {len(locs)} 個 <loc>，離線核對錯 {offline_bad}；"
               f"LANDING 區塊 {'未有' if block is None else str(len(have)) + ' 個'}，生成頁 {len(pages)} 個")
    return CheckResult("sitemap", "PASS" if not details else "FAIL", summary, details)


def check_llms(args: argparse.Namespace) -> CheckResult:
    """A5：每個生成頁網址都喺 llms.txt 出現。"""
    text = norm_url(read(ROOT / "llms.txt"))
    pages = generated_pages()
    miss = [expected_canonical(p) for p in pages if norm_url(expected_canonical(p)) not in text]
    return CheckResult("llms", "PASS" if not miss else "FAIL",
                       f"生成頁 {len(pages)} 個，llms.txt 缺 {len(miss)}", [f"缺：{u}" for u in miss])


def _walk(obj: Any) -> Iterable[dict[str, Any]]:
    """遞歸行晒 JSON 入面所有 dict。"""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def _types(node: dict[str, Any]) -> list[str]:
    """取 @type（可能係字串或清單）。"""
    t = node.get("@type", [])
    return [t] if isinstance(t, str) else list(t)


def check_jsonld(args: argparse.Namespace) -> CheckResult:
    """B2／D3：JSON-LD 可解析、有 @context／@type；Offer 唔准有空／假 price；BreadcrumbList position 由 1 連續。"""
    pages = pages_for(args)
    bad: list[str] = []
    blocks_n = 0
    for pg in pages:
        for k, raw in enumerate(parse_page(read(pg)).jsonld_blocks, 1):
            blocks_n += 1
            where = f"{rel(pg)} 第 {k} 段"
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as e:
                bad.append(f"{where}：JSON 解析失敗（{e.msg}，第 {e.lineno} 行）")
                continue
            tops = data if isinstance(data, list) else [data]
            for top in tops:
                if not isinstance(top, dict) or "@context" not in top:
                    bad.append(f"{where}：頂層冇 @context")
                if isinstance(top, dict) and "@type" not in top and "@graph" not in top:
                    bad.append(f"{where}：頂層冇 @type")
            for node in _walk(data):
                types = _types(node)
                if "Offer" in types and "price" in node:
                    pv = node["price"]
                    if pv is None or str(pv).strip().upper() in ("", "TODO", "0", "0.0", "NULL"):
                        bad.append(f"{where}：Offer「{node.get('name', '?')}」price 係空／假值 {pv!r}")
                if "BreadcrumbList" in types:
                    pos = [it.get("position") for it in node.get("itemListElement", []) if isinstance(it, dict)]
                    if pos != list(range(1, len(pos) + 1)):
                        bad.append(f"{where}：BreadcrumbList position 唔連續 {pos}")
    note = "（生成器未有，0 頁；可用 --home／--pages 指定）" if not pages else ""
    return CheckResult("jsonld", "PASS" if not bad else "FAIL",
                       f"{len(pages)} 頁 {blocks_n} 段 JSON-LD，錯 {len(bad)}{note}", bad)


def check_todo_price(args: argparse.Namespace) -> CheckResult:
    """D1／D2：收費頁 TODO-PRICE 註解數＝services.json 入面 price 為 null 嘅格數，且每格有可見 .price-value。"""
    svc, pricing = ROOT / "data" / "services.json", ROOT / "pricing" / "index.html"
    if not svc.is_file() or not pricing.is_file():
        return CheckResult("todo-price", "SKIP", "data/services.json 或 pricing/index.html 未存在（收費頁工作點先有）")
    d = json.loads(read(svc))
    nulls = sum(t.get("price") is None for s in d.get("services", []) for t in s.get("tiers", []))
    nulls += sum(a.get("price") is None for a in d.get("addons", []))
    page = read(pricing)
    todo = page.count("<!-- TODO-PRICE:")
    shown = len(re.findall(r'class="[^"]*\bprice-value\b', page))
    bad = []
    if todo != nulls:
        bad.append(f"TODO-PRICE 註解 {todo} 個 ≠ services.json null 格 {nulls} 個")
    if shown < nulls:
        bad.append(f"可見 .price-value {shown} 個 < 應有 {nulls} 個")
    return CheckResult("todo-price", "PASS" if not bad else "FAIL",
                       f"null 格 {nulls}；TODO-PRICE {todo}；.price-value {shown}", bad)


def check_banned(args: argparse.Namespace) -> CheckResult:
    """B7：可見文字冇無來源宣稱詞、冇 emoji（Unicode So／Sk，准用少量箭咀符號）。"""
    pages = pages_for(args)
    hits: list[str] = []
    for pg in pages:
        text = parse_page(read(pg)).visible_text
        for label, pat in BANNED_PATTERNS:
            for m in re.finditer(pat, text):
                ctx = text[max(0, m.start() - 12):m.end() + 12]
                hits.append(f"{rel(pg)}：宣稱詞「{label}」…{ctx}…")
        emo = sorted({ch for ch in text if unicodedata.category(ch) in ("So", "Sk") and ch not in EMOJI_ALLOW})
        if emo:
            hits.append(f"{rel(pg)}：emoji／符號 {' '.join(emo)}")
    note = "（生成器未有，0 頁）" if not pages else ""
    return CheckResult("banned", "PASS" if not hits else "FAIL", f"{len(pages)} 頁，命中 {len(hits)}{note}", hits)


def check_external(args: argparse.Namespace) -> CheckResult:
    """B6：冇外部 <script src>、冇 <iframe>、冇 sendBeacon、冇 fetch 去外部 http。"""
    pages = pages_for(args)
    own = urllib.parse.urlsplit(SITE).netloc
    hits: list[str] = []
    for pg in pages:
        t = read(pg)
        for src in re.findall(r"<script\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)", t, re.I):
            host = urllib.parse.urlsplit(urllib.parse.urljoin(SITE + "/", src)).netloc
            if host != own:
                hits.append(f"{rel(pg)}：外部 script {src}")
        if re.search(r"<iframe\b", t, re.I):
            hits.append(f"{rel(pg)}：有 <iframe>")
        if "sendBeacon" in t:
            hits.append(f"{rel(pg)}：有 sendBeacon")
        for m in re.findall(r"fetch\(\s*[\"'`](https?:[^\"'`]+)", t):
            hits.append(f"{rel(pg)}：fetch 外部 {m}")
    note = "（生成器未有，0 頁）" if not pages else ""
    return CheckResult("external", "PASS" if not hits else "FAIL", f"{len(pages)} 頁，命中 {len(hits)}{note}", hits)


def check_markers(args: argparse.Namespace) -> CheckResult:
    """marker 完整：index.html 四組、sitemap／llms LANDING 區塊都成對、次序啱、各只出現一次。"""
    bad: list[str] = []
    for fname, start, end in MARKERS:
        t = read(ROOT / fname)
        ns, ne = t.count(start), t.count(end)
        if ns != 1 or ne != 1:
            bad.append(f"{fname}：{start} ×{ns}、{end} ×{ne}（應各 1）")
        elif t.find(start) > t.find(end):
            bad.append(f"{fname}：{start} 喺 {end} 之後")
    return CheckResult("markers", "PASS" if not bad else "FAIL",
                       f"{len(MARKERS)} 組 marker，有問題 {len(bad)}", bad)


def _strip_blocks(text: str, fname: str) -> str:
    """刪走某檔所有 marker 區塊（連 marker 本身），淨低區塊以外內容。"""
    for f, start, end in MARKERS:
        if f == fname:
            text = re.sub(r"[ \t]*" + re.escape(start) + r".*?" + re.escape(end) + r"[ \t]*\n?", "", text, flags=re.S)
    return text


def check_markers_only_diff(args: argparse.Namespace) -> CheckResult:
    """C2：同 <ref> 比，index.html／sitemap.xml／llms.txt 嘅 marker 以外內容一字不差。"""
    ref = args.markers_only_diff
    bad: list[str] = []
    for fname in sorted({m[0] for m in MARKERS}):
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{fname}"], capture_output=True, text=True)
        if r.returncode:
            bad.append(f"{fname}：git show {ref} 失敗：{r.stderr.strip()}")
            continue
        if _strip_blocks(r.stdout, fname) != _strip_blocks(read(ROOT / fname), fname):
            bad.append(f"{fname}：marker 以外內容同 {ref} 唔同")
    return CheckResult("markers-only-diff", "PASS" if not bad else "FAIL", f"對比 {ref}：有差 {len(bad)} 個檔", bad)


def check_protected(args: argparse.Namespace) -> CheckResult:
    """A7：同 <ref> 比，保護檔（vercel.json、middleware.js、robots.txt、articles/、驗證檔、*.txt）冇改；llms.txt 例外。"""
    ref = args.protected
    r = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", ref, "--", *PROTECTED_PATTERNS],
                       capture_output=True, text=True)
    if r.returncode:
        return CheckResult("protected", "FAIL", f"git diff 失敗：{r.stderr.strip()}")
    changed = [f for f in r.stdout.splitlines() if f and f != "llms.txt"]
    return CheckResult("protected", "PASS" if not changed else "FAIL", f"對比 {ref}：保護檔改動 {len(changed)} 個",
                       [f"改咗：{f}" for f in changed])


def _porcelain() -> list[str]:
    """回傳 git status --porcelain 嘅行（未提交改動）。"""
    r = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True)
    return [ln for ln in r.stdout.splitlines() if ln]


def check_generators(args: argparse.Namespace) -> CheckResult:
    """A6／A8：生成器冪等——連跑兩次 build_landing_pages.py，再跑 build_tutorial_hubs.py，工作區唔應有新改動。

    注意：呢項會真係執行生成器（會寫檔）；開始前工作區要乾淨，先分得清係咪生成器造成嘅改動。
    """
    before = _porcelain()
    if before:
        return CheckResult("generators", "SKIP", f"工作區有 {len(before)} 個未提交改動，冇跑（請先 commit／stash）")
    ran: list[str] = []
    for script, times in (("build_landing_pages.py", 2), ("build_tutorial_hubs.py", 1)):
        path = ROOT / "tools" / script
        if not path.is_file():
            ran.append(f"{script}：未存在，跳過")
            continue
        for _ in range(times):
            r = subprocess.run([sys.executable, str(path)], cwd=ROOT, capture_output=True, text=True)
            if r.returncode:
                return CheckResult("generators", "FAIL", f"{script} 執行失敗（exit {r.returncode}）",
                                   (r.stderr or r.stdout).strip().splitlines()[-5:])
        ran.append(f"{script}：跑 {times} 次")
    after = _porcelain()
    return CheckResult("generators", "PASS" if not after else "FAIL",
                       f"{'；'.join(ran)}；之後未提交改動 {len(after)} 個", after)


def check_numbers(args: argparse.Namespace) -> CheckResult:
    """E1：列出新頁可見文字入面所有數字（WARN，交人逐個對來源，機器判斷唔到真假）。"""
    pages = pages_for(args)
    rows: list[str] = []
    for pg in pages:
        text = parse_page(read(pg)).visible_text
        for m in re.finditer(r"\d[\d,.:/]*", text):
            rows.append(f"{rel(pg)}：{m.group()}  …{text[max(0, m.start() - 15):m.end() + 15]}…")
    status = "WARN" if rows else "PASS"
    return CheckResult("numbers", status, f"{len(pages)} 頁，數字 {len(rows)} 個（要人手對來源）", rows)


def check_contrast(args: argparse.Namespace) -> CheckResult:
    """B8：對比度。TODO——等設計系統 CSS 同 token 對照表定稿先做（色票表要跟最新設計方向重定）。"""
    return CheckResult("contrast", "TODO", "未實作：需要設計系統 CSS 同正式 token 對照表")


# ── 主程式 ────────────────────────────────────────────────
OFFLINE_CHECKS: dict[str, Any] = {
    "canonical": check_canonical,
    "sitemap": check_sitemap,
    "llms": check_llms,
    "jsonld": check_jsonld,
    "todo_price": check_todo_price,
    "banned": check_banned,
    "external": check_external,
    "markers": check_markers,
    "numbers": check_numbers,
    "contrast": check_contrast,
}


def build_parser() -> argparse.ArgumentParser:
    """建立命令列參數。"""
    ap = argparse.ArgumentParser(description="官網 landing 頁驗收閘（純標準庫）")
    g = ap.add_argument_group("檢查項（唔揀＝跑晒全部離線檢查）")
    g.add_argument("--urls", action="store_true", help="基線＋新頁網址全部 200，canonical＝sitemap（要 --base）")
    g.add_argument("--redirects", action="store_true", help="vercel.json 轉址仍回 301／308（要 --base，只對正式站／預覽站）")
    g.add_argument("--canonical", action="store_true", help="生成頁 canonical／og:url 正確")
    g.add_argument("--sitemap", action="store_true", help="sitemap LANDING 區塊＝生成頁；全 sitemap 離線核 canonical")
    g.add_argument("--llms", action="store_true", help="生成頁都喺 llms.txt")
    g.add_argument("--jsonld", action="store_true", help="JSON-LD 解析／Offer 無假價／麵包屑連續")
    g.add_argument("--todo-price", dest="todo_price", action="store_true", help="收費頁 TODO-PRICE 數＝null 格數")
    g.add_argument("--banned", action="store_true", help="無來源宣稱詞、emoji")
    g.add_argument("--external", action="store_true", help="外部 script／iframe／beacon／fetch")
    g.add_argument("--markers", action="store_true", help="共用檔 marker 成對存在")
    g.add_argument("--numbers", action="store_true", help="列出新頁數字（交人對來源）")
    g.add_argument("--contrast", action="store_true", help="對比度（TODO）")
    g.add_argument("--markers-only-diff", metavar="REF", help="共用檔 marker 以外內容同 REF 一樣")
    g.add_argument("--protected", metavar="REF", help="保護檔同 REF 比冇改")
    g.add_argument("--generators", action="store_true", help="生成器冪等（會真係跑生成器）")
    o = ap.add_argument_group("選項")
    o.add_argument("--base", help="網址檢查用嘅 base URL，例如 https://smartrealm.vercel.app 或 http://localhost:3190")
    o.add_argument("--baseline", default=str(ROOT / "tools" / "sitemap_baseline.txt"), help="基線網址檔")
    o.add_argument("--delay", type=float, default=0.5, help="網址請求之間停幾多秒（預設 0.5）")
    o.add_argument("--home", action="store_true", help="內容類檢查加埋首頁 index.html")
    o.add_argument("--pages", nargs="+", help="內容類檢查直接指定頁面檔")
    o.add_argument("--json", metavar="FILE", help="將結果寫成 JSON 報告")
    o.add_argument("--verbose", action="store_true", help="網址檢查逐個顯示進度")
    return ap


def main(argv: list[str] | None = None) -> int:
    """程式入口。

    Args:
        argv: 命令列參數（測試用；預設讀 sys.argv）。
    Returns:
        結束碼：0 通過、1 有失敗、2 參數錯誤。
    """
    args = build_parser().parse_args(argv)
    selected = [name for name in OFFLINE_CHECKS if getattr(args, name)]
    online = [n for n in ("urls", "redirects") if getattr(args, n)]
    git_checks = [n for n in ("markers_only_diff", "protected") if getattr(args, n)] + (
        ["generators"] if args.generators else [])
    if online and not args.base:
        print("錯誤：--urls／--redirects 要配 --base", file=sys.stderr)
        return 2
    if not (selected or online or git_checks):
        selected = list(OFFLINE_CHECKS)  # 冇揀任何檢查 → 跑晒離線檢查

    funcs = {"urls": check_urls, "redirects": check_redirects, "markers_only_diff": check_markers_only_diff,
             "protected": check_protected, "generators": check_generators, **OFFLINE_CHECKS}
    results: list[CheckResult] = []
    for name in online + selected + git_checks:
        res = funcs[name](args)
        results.append(res)
        print(f"[{res.status:4}] {res.name}: {res.summary}")
        for d in res.details[:200]:
            print(f"       - {d}")
        if len(res.details) > 200:
            print(f"       …（仲有 {len(res.details) - 200} 項，見 --json）")

    if args.json:
        Path(args.json).write_text(json.dumps(
            {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "argv": argv if argv is not None else sys.argv[1:],
             "results": [r.__dict__ for r in results]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if any(r.status == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
