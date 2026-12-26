#!/usr/bin/env python3
"""由 tutorials/categories.json 重新生成教學 hub 頁同首頁「教學分類」卡。

輸出：
    tutorials/<slug>/index.html   每個分類嘅 hub 頁
    tutorials/index.html          全部教學總覽
    index.html                    只改 <!-- TUTORIAL-CATEGORIES-START/END --> 之間；marker 唔齊就唔郁首頁

LP-09 起：
    - 導覽同頁尾由 tools/build_landing_pages.py 嘅 shell_parts／shell_head 產生（正本 tools/site_nav.json），
      同 about.html、新商業頁同一個來源，唔再人手抄。
    - 唔出 emoji 圖示；分類色用 class（hub 頁喺 <head> 內 <style> 生成，首頁用 assets/landing.css 嘅
      .cat-card--<slug>，生成前核對顏色一致，唔一致就停、乜都唔寫）。

用法：python3 tools/build_tutorial_hubs.py
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import sys
from typing import Any

ROOT: pathlib.Path = pathlib.Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True  # import 生成器時唔好留 tools/__pycache__/ 喺 repo
sys.path.insert(0, str(ROOT / "tools"))
import build_landing_pages as blp  # noqa: E402  導覽／頁尾單一來源

DATA: dict[str, Any] = json.loads((ROOT / "tutorials" / "categories.json").read_text(encoding="utf-8"))
SITE: str = DATA["site"]
E = html.escape
LANDING_CSS: pathlib.Path = ROOT / "assets" / "landing.css"
HOME_START, HOME_END = "<!-- TUTORIAL-CATEGORIES-START -->", "<!-- TUTORIAL-CATEGORIES-END -->"
BACK_HREF: str = "/#tutorial-categories"  # 返回首頁教學分類錨點

# hub 頁共用樣式（正文樣式同 LP-09 之前一樣；導覽／頁尾樣式改由 landing.css 提供）
BASE_CSS: str = """    :root {{ --cat: {color}; --cat-soft: {soft}; --bg: #fafafa; --text: #1e293b; --text-light: #475569; --card-bg: #ffffff; --border: #e2e8f0; --accent: #6366f1; }}
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: 'Noto Sans TC', system-ui, sans-serif; background: var(--bg); color: var(--text); line-height: 1.8; overflow-wrap: anywhere; overflow-x: hidden; }}
    a {{ color: var(--cat); }}
    .hero {{ background: var(--cat); color: #fff; padding: 48px 16px 40px; }}
    .hero .inner {{ max-width: 1080px; margin: 0 auto; }}
    .kicker {{ display: inline-block; border: 1px solid rgba(255,255,255,0.85); border-radius: 4px; padding: 2px 10px; font-size: 0.8rem; letter-spacing: 0.08em; margin-bottom: 18px; }}
    .hero h1 {{ font-size: 1.9rem; font-weight: 900; line-height: 1.35; margin-bottom: 12px; }}
    .hero .lead {{ font-size: 1.05rem; max-width: 640px; }}
    .wrap {{ max-width: 1080px; margin: 0 auto; padding: 40px 16px 64px; }}
    .wrap h2 {{ font-size: 1.3rem; margin-bottom: 20px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 20px; }}
    .tcard {{ display: block; background: var(--card-bg); border: 1px solid var(--border); border-top: 4px solid var(--cat); border-radius: 12px; padding: 22px; text-decoration: none; color: var(--text); transition: transform .2s, box-shadow .2s; }}
    .tcard:hover {{ transform: translateY(-3px); box-shadow: 0 8px 24px rgba(0,0,0,0.08); }}
    .tcard .tag {{ display: inline-block; background: var(--cat); color: #fff; font-size: 0.75rem; border-radius: 4px; padding: 0 8px; margin-bottom: 10px; }}
    .tcard h3 {{ font-size: 1.05rem; line-height: 1.5; margin-bottom: 8px; }}
    .tcard .date {{ font-size: 0.85rem; color: var(--text-light); }}
    .btn {{ display: inline-block; background: var(--cat); color: #fff; text-decoration: none; border-radius: 8px; padding: 10px 20px; font-weight: 700; margin-top: 8px; }}
    .btn:hover {{ text-decoration: underline; }}
    .empty {{ background: var(--cat-soft); border: 1px dashed var(--cat); border-radius: 12px; padding: 40px 20px; text-align: center; }}
    .empty p {{ font-size: 1.1rem; margin-bottom: 12px; }}
    .others {{ margin-top: 48px; }}
    .others__label {{ margin-bottom: 8px; color: var(--text-light); }}
    .others a {{ display: inline-block; margin: 0 8px 8px 0; padding: 4px 14px; border-radius: 999px; border: 1px solid var(--border); background: #fff; text-decoration: none; font-size: 0.9rem; color: var(--cat); }}
    .px {{ position: absolute; left: -9999px; }}
    @media (max-width: 600px) {{ .hero h1 {{ font-size: 1.5rem; }} .grid {{ grid-template-columns: 1fr; }} }}
{cat_css}"""

INDEX_EXTRA_CSS: str = """    .hero { background: #1e293b; }
    .sec { margin-bottom: 48px; }
    .sec h2 { color: var(--cat); display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; }
    .sec h2 small { font-size: 0.85rem; font-weight: 400; color: var(--text-light); }
    .sec .more { display: inline-block; margin-top: 14px; font-size: 0.95rem; }
"""

INDEX_TITLE: str = "AI 實戰學院｜全部教學"
INDEX_DESC: str = "靈動智境 AI 實戰學院：初級、中級、專業分級學習，涵蓋 AI 工具、創意影像、網站設計及互動原型；保留全部教學分類與文章。"


def cat_css() -> str:
    """每個分類一個色 class（.cat-<slug>），代替 inline style。"""
    return "\n".join(f'    .cat-{c["slug"]} {{ --cat: {c["color"]}; --cat-soft: {c["color_soft"]}; }}'
                     for c in DATA["categories"])


def shell() -> dict[str, str]:
    """導覽、頁尾、head 引入（全部嚟自 build_landing_pages.py，正本 tools/site_nav.json）。

    Returns:
        {"nav", "footer", "head"}，每段未縮排。
    """
    nav = blp.load_json(blp.NAV_JSON)
    data = blp.load_json(blp.SERVICES_JSON)
    parts = blp.shell_parts(nav, data, "tutorials")
    parts["head"] = blp.shell_head(parts["nav"] + parts["footer"])
    return parts


def indent(text: str, pad: str = "  ") -> str:
    """每行加縮排（空行唔加）。"""
    return "\n".join(pad + ln if ln else ln for ln in text.split("\n"))


def cards(c: dict[str, Any], ts: list[dict[str, Any]]) -> str:
    """一個分類嘅教學卡（已排序）。"""
    return "\n".join(
        f'    <a class="tcard" href="{E(t["url"])}"><span class="tag">{E(c["name"])}</span>'
        f'<h3>{E(t["title"])}</h3><span class="date">{E(t["date"])}</span></a>' for t in ts)


def page(*, title: str, desc: str, url: str, robots: str, jsonld: dict[str, Any], css: str,
         kicker: str, h1: str, lead: str, main: str, pixel_path: str, sh: dict[str, str], extra_head: str = "") -> str:
    """組成一頁 hub HTML。

    Args:
        title: <title> 前半（會加「| 靈動智境」）。
        desc: meta description（未轉義）。
        url: canonical 完整網址。
        robots: robots meta。
        jsonld: JSON-LD 物件。
        css: <style> 內容。
        kicker: 首屏細標籤文字。
        h1: 主標。
        lead: 導言（未轉義）。
        main: <main> 內容 HTML。
        pixel_path: 追蹤像素 p= 參數。
        sh: shell() 結果。
    Returns:
        完整 HTML。
    """
    ld = json.dumps(jsonld, ensure_ascii=False, indent=2).replace("\n", "\n  ")
    d = E(desc, quote=True)
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  {blp.MOVE_SCRIPT}
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | 靈動智境</title>
  <meta name="description" content="{d}">
  <meta name="robots" content="{robots}">
  <meta name="author" content="Joe｜建築AI男">
  <link rel="canonical" href="{url}">
  <link rel="llms-txt" href="{SITE}/llms.txt">
  <meta property="og:title" content="{title} | 靈動智境">
  <meta property="og:description" content="{d}">
  <meta property="og:image" content="{SITE}/images/og-image.jpg">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{url}">
  <meta property="og:locale" content="zh_TW">
  <meta property="og:site_name" content="靈動智境人工智能 SMART REALM AI">
  <script type="application/ld+json">
  {ld}
  </script>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@300;400;500;700;900&display=swap" rel="stylesheet">
{indent(sh["head"])}
{extra_head}  <style>
{css}
  </style>
</head>
<body>
<!-- 首屏用 <div>：頁面得一個 <header>（統一導覽），避免兩個 banner landmark -->
<a class="lp-skip" href="#main">跳到主要內容</a>
{sh["nav"]}
<nav class="lp lp-shell lp-back" aria-label="返回">
  <div class="lp-container"><a href="{BACK_HREF}">&larr; 返回教學分類</a></div>
</nav>

<div class="hero">
  <div class="inner">
    <span class="kicker">{E(kicker)}</span>
    <h1>{E(h1)}</h1>
    <p class="lead">{E(lead)}</p>
  </div>
</div>

<main class="wrap" id="main">
{main}
</main>

{sh["footer"]}
<img class="px" src="https://client-ai-tracker.inariglobal.workers.dev/yamanakada/pixel.gif?p={pixel_path}" width="1" height="1" alt="" loading="eager">
</body>
</html>
"""


def hub(c: dict[str, Any], sh: dict[str, str]) -> str:
    """一個分類嘅 hub 頁。"""
    ts = sorted(c["tutorials"], key=lambda t: t["date"], reverse=True)
    if ts:
        body = f'  <div class="grid">\n{cards(c, ts)}\n  </div>'
    else:
        body = f'  <div class="empty"><p>準備中，陸續上架</p><a class="btn" href="{BACK_HREF}">睇其他分類</a></div>'
    others = "\n".join(f'    <a class="cat-{o["slug"]}" href="../{o["slug"]}/">{E(o["name"])}</a>'
                       for o in DATA["categories"] if o["slug"] != c["slug"])
    main = (f'  <h2>{E(c["name"])}　共 {len(ts)} 篇</h2>\n{body}\n'
            f'  <div class="others">\n    <p class="others__label">其他分類</p>\n{others}\n  </div>')
    url = f'{SITE}/tutorials/{c["slug"]}/'
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f'{c["name"]}教學',
          "description": c["description"], "inLanguage": "zh-Hant", "url": url,
          "isPartOf": {"@type": "WebSite", "name": "靈動智境人工智能 SMART REALM AI", "url": SITE + "/"},
          "mainEntity": {"@type": "ItemList", "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "name": t["title"], "url": SITE + t["url"]}
              for i, t in enumerate(ts)]}}
    return page(title=f'{c["name"]}教學', desc=c["description"], url=url,
                robots="index, follow" if ts else "noindex, follow", jsonld=ld,
                css=BASE_CSS.format(color=c["color"], soft=c["color_soft"], cat_css=cat_css()),
                kicker="教學分類", h1=f'{c["name"]}教學', lead=c["description"], main=main,
                pixel_path=f'/tutorials/{c["slug"]}/', sh=sh)


PATHS = json.loads((ROOT / "tutorials" / "learning-paths.json").read_text(encoding="utf-8"))
LABELS = {"tutorial":"站內教學","template":"公開模版","service":"服務案例／參考","preparing":"教學準備中","reference":"公開參考資料"}
EXTERNAL_HOSTS = {"inari-kira-isla.github.io","help.openai.com","docs.grok.com","modelcontextprotocol.io","docs.openclaw.ai","developers.google.com","www.w3.org"}

def learning_paths() -> str:
    """Generate static, indexable role/level curriculum; local JS only enhances self-checks."""
    from urllib.parse import urlsplit
    levels = {l["id"]:l["name"] for l in PATHS["levels"]}
    titles = {x["id"]:x["title"] for t in PATHS["tracks"] for x in t["path"]}
    tutorial_titles = {x["url"]:x["title"] for cat in DATA["categories"] for x in cat["tutorials"]}
    local_titles = {"/templates/#site":"網站設計模版","/templates/":"模版總覽","/services/brand-website/":"品牌網站服務介紹","/services/content-site/":"內容網站服務介紹","/services/short-video/":"短片服務介紹","/tutorials/code/":"程式設計教學（準備中）"}
    seen = set()
    sections = []
    for t in PATHS["tracks"]:
        milestones = []
        for x in t["path"]:
            xid = x["id"]
            assert re.fullmatch(r"[A-Za-z0-9-]+",xid) and xid not in seen
            assert all(r in seen for r in x["requires"]) and x["level"] in levels and x["checks"]
            seen.add(xid)
            refs = []
            for ref in x["study"]:
                u=ref["url"]
                k=ref["kind"]
                if k=="reference":
                    parsed=urlsplit(u)
                    assert parsed.scheme=="https" and parsed.hostname in EXTERNAL_HOSTS and not parsed.username
                    title=ref["title"]
                else:
                    assert u in tutorial_titles or u in local_titles
                    title=tutorial_titles.get(u,local_titles.get(u))
                label = ("公開歷史資料索引（內容待核）" if k=="reference" and "inari-kira-isla.github.io" in u else "官方參考文件（實作需另驗）" if k=="reference" else LABELS[k])
                note=f'<small>{E(ref["note"])}</small>' if ref.get("note") else ''
                refs.append(f'<li><small>{E(label)}</small><a href="{E(u,quote=True)}">{E(title)}</a>{note}</li>')
            study='<ul class="sr-study">'+''.join(refs)+'</ul>' if refs else ''
            req='、'.join(titles[r] for r in x["requires"]) or '無'
            checks=''.join(f'<label><input type="checkbox" data-check="{j}" disabled><span>{E(v)}</span></label>' for j,v in enumerate(x["checks"]))
            deliver=f'<p><strong>交付物：</strong>{E(x["deliverable"])}</p>' if x.get("deliverable") else ''
            objectives=f'<p><strong>目標：</strong>{E("；".join(x["objectives"]))}</p>' if x.get("objectives") else ''
            milestones.append(f'<article class="sr-milestone" id="{xid}" data-track="{t["id"]}" data-level="{x["level"]}" data-requires="{",".join(x["requires"])}"><span class="sr-difficulty">{levels[x["level"]]}</span><h4>{E(x["title"])}</h4><p class="sr-micro">{xid} · {E(x["time"])}<br>前置練習：{E(req)}</p>{objectives}{study}<p class="sr-practice"><strong>實作：</strong>{E(x["exercise"])}</p>{deliver}<details class="sr-checks"><summary>作品驗收清單（{len(x["checks"])} 項）</summary>{checks}</details><p class="sr-stage">自查尚未載入</p></article>')
        sections.append(f'<section class="sr-path-track" id="track-{t["id"]}" data-track="{t["id"]}"><h3>{E(t["name"])}</h3><p class="sr-audience">{E(t["audience"])}</p><div class="sr-path-grid">'+"\n".join(milestones)+'</div></section>')
    level_list=''.join(f'<li><b>{E(l["name"])}</b><span>{E(l["goal"])}</span></li>' for l in PATHS["levels"])
    nav=''.join(f'<a href="#track-{t["id"]}" data-role-link="{t["id"]}">{E(t["name"])}</a>' for t in PATHS["tracks"])
    filters=''.join(f'<option value="{l["id"]}">{E(l["name"])}</option>' for l in PATHS["levels"])
    return f"""<section class="sr-paths" id="learning-paths" aria-labelledby="sr-heading">
<div class="sr-path-intro"><div class="sr-path-eyebrow">SMART REALM AI · LEARNING</div><h2 id="sr-heading">{E(PATHS["headline"])}</h2><p>{E(PATHS["description"])}</p><ol class="sr-level-overview">{level_list}</ol></div>
<details class="sr-assess" id="sr-assessment" hidden>
  <summary>不知從哪個程度開始？3 題自我評估（選填）</summary>
  <p>按自己目前能獨立做到的事回答，不是考試或認證，不會自動完成任何練習。</p>
  <form id="sr-assess-form">
    <fieldset><legend>1. 我能清楚定義要做的作品、輸入、限制與驗收要求。</legend><div class="sr-answer"><label><input type="radio" name="sr-q1" value="yes"> 能獨立做到</label><label><input type="radio" name="sr-q1" value="no"> 尚需指引</label></div></fieldset>
    <fieldset><legend>2. 我能核對第一手來源，並對自己的草稿或互動作品做實際測試及修正。</legend><div class="sr-answer"><label><input type="radio" name="sr-q2" value="yes"> 能獨立做到</label><label><input type="radio" name="sr-q2" value="no"> 尚需指引</label></div></fieldset>
    <fieldset><legend>3. 我能由需求到交付，整理來源、版本、權限、品質驗收及回退方式，使他人可以重現。</legend><div class="sr-answer"><label><input type="radio" name="sr-q3" value="yes"> 能獨立做到</label><label><input type="radio" name="sr-q3" value="no"> 尚需指引</label></div></fieldset>
    <div class="sr-assess-actions"><button type="submit" class="sr-path-secondary">查看建議程度</button><button type="reset" class="sr-path-secondary">清除答案／重選</button></div>
    <p id="sr-assess-result" aria-live="polite"></p><button type="button" class="sr-path-secondary" id="sr-assess-apply" disabled>套用建議難度</button>
  </form>
  <p class="sr-micro">答案不會儲存或發送。可隨時改選下面的難度，之前的練習自查不受影響。</p>
</details>
<h3>你想先做成甚麼？</h3><nav class="sr-role-nav" aria-label="學習方向">{nav}</nav>
<div class="sr-progress"><label>難度 <select id="sr-level"><option value="all">全部</option>{filters}</select></label><output id="sr-path-progress" aria-live="polite">學習自查載入中</output><button type="button" class="sr-path-secondary" id="sr-show-all" hidden>全部方向</button><a id="sr-next" href="#learning-paths" hidden>繼續練習</a></div>
<noscript><p>你仍可閱讀全部練習及教材；開啟 JavaScript 方可使用篩選及本機自查。</p></noscript>
{"".join(sections)}
<p class="sr-path-notice">自查只儲存在目前瀏覽器，並不會發送至伺服器；正式發布、工具使用權及素材許可需自行核對。下方保留原有教學分類。</p><a class="sr-path-secondary" href="#all-tutorials">查看全部教學文章</a></section><h2 id="all-tutorials">全部原有教學</h2>"""


def index_page(sh: dict[str, str]) -> str:
    """tutorials/index.html：全部分類同教學總覽（資料全部嚟自 categories.json）。"""
    secs: list[str] = []
    items: list[dict[str, Any]] = []
    for c in DATA["categories"]:
        ts = sorted(c["tutorials"], key=lambda t: t["date"], reverse=True)
        if ts:
            body = (f'  <div class="grid">\n{cards(c, ts)}\n  </div>\n'
                    f'  <a class="more" href="{c["slug"]}/">查看「{E(c["name"])}」全部教學 &rarr;</a>')
            items += [{"@type": "ListItem", "position": len(items) + i + 1, "name": t["title"], "url": SITE + t["url"]}
                      for i, t in enumerate(ts)]
        else:
            body = '  <div class="empty"><p>即將推出</p></div>'
        secs.append(f'<section class="sec cat-{c["slug"]}" id="{c["slug"]}">\n'
                    f'  <h2>{E(c["name"])}<small>{len(ts)} 篇</small></h2>\n{body}\n</section>')
    url = f"{SITE}/tutorials/"
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": INDEX_TITLE, "description": INDEX_DESC,
          "inLanguage": "zh-Hant", "url": url,
          "isPartOf": {"@type": "WebSite", "name": "靈動智境人工智能 SMART REALM AI", "url": SITE + "/"},
          "mainEntity": {"@type": "ItemList", "itemListElement": items}}
    css = BASE_CSS.format(color="#1e293b", soft="#f1f5f9", cat_css=cat_css()) + "\n" + INDEX_EXTRA_CSS.rstrip("\n")
    return page(title=INDEX_TITLE, desc=INDEX_DESC, url=url, robots="index, follow", jsonld=ld, css=css,
                kicker="教學總覽", h1=INDEX_TITLE, lead=INDEX_DESC, main=learning_paths() + "\n" + "\n".join(secs),
                pixel_path="/tutorials/", sh=sh, extra_head='  <link rel="stylesheet" href="/assets/learning-paths.css">\n  <script src="/assets/learning-paths.js" defer></script>\n')


def home_cards() -> str:
    """首頁教學分類卡（marker 內容）：冇 emoji、冇 inline style，色由 landing.css .cat-card--<slug> 提供。"""
    out = ["""      <a class="cat-card cat-card--learningpath" href="/tutorials/#learning-paths">
        <h3>AI 實戰學院｜分級學習路線</h3>
        <p>按你的工作目標，由基礎練習走到完整作品與品質驗收。</p>
        <div class="sr-home-levels"><span>初級 · 先做一個練習</span><span>中級 · 組合實戰技巧</span><span>專業 · 建立交付規格</span></div>
        <span class="cat-count">選擇角色，開始學習 &rarr;</span>
      </a>"""]
    for c in DATA["categories"]:
        n = len(c["tutorials"])
        status = f"{n} 篇教學" if n else "準備中，陸續上架"
        out.append(f'''      <a class="cat-card cat-card--{c["slug"]}" href="tutorials/{c["slug"]}/">
        <h3>{E(c["name"])}</h3>
        <p>{E(c["description"])}</p>
        <span class="cat-count">{status}</span>
      </a>''')
    return "\n".join(out)


def check_home_css() -> list[str]:
    """核對 landing.css 每個分類都有 .cat-card--<slug> { --cat: <同 JSON 一樣嘅色>; }。

    Returns:
        錯誤清單（空＝一致）。
    """
    css = LANDING_CSS.read_text(encoding="utf-8")
    errs = []
    for c in DATA["categories"]:
        rx = rf'\.cat-card--{re.escape(c["slug"])}\s*\{{\s*--cat:\s*{re.escape(c["color"])}\s*;'
        if not re.search(rx, css, re.I):
            errs.append(f'assets/landing.css 冇 .cat-card--{c["slug"]} {{ --cat: {c["color"]}; }}')
    return errs


def write_if_changed(path: pathlib.Path, content: str) -> None:
    """內容唔同先寫（冪等，唔郁檔案時間）。"""
    if not path.is_file() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8", newline="\n")
    print("wrote", path)


def main() -> None:
    """生成全部 hub 頁同首頁分類卡。"""
    errs = check_home_css()
    if errs:
        raise SystemExit("分類色同 landing.css 唔一致，冇生成任何檔：\n  - " + "\n  - ".join(errs))
    sh = shell()
    for c in DATA["categories"]:
        d = ROOT / "tutorials" / c["slug"]
        d.mkdir(parents=True, exist_ok=True)
        write_if_changed(d / "index.html", hub(c, sh))
    write_if_changed(ROOT / "tutorials" / "index.html", index_page(sh))
    idx = ROOT / "index.html"
    s = idx.read_text(encoding="utf-8")
    if s.count(HOME_START) == 1 and s.count(HOME_END) == 1:
        pre, rest = s.split(HOME_START, 1)
        _, post = rest.split(HOME_END, 1)
        write_if_changed(idx, pre + HOME_START + "\n" + home_cards() + "\n      " + HOME_END + post)
        print("updated home cards")
    else:
        print("home markers not found; home not touched")


if __name__ == "__main__":
    main()
