#!/usr/bin/env python3
"""YMK-017 掃描：列出 articles/*.html 內疑似冇來源嘅宣稱句子（A 絕對化／B 機構數據／C 案例見證／D 百分比數字）。
用法：python3 scripts/ymk017_scan.py [articles目錄]
輸出：file:line [類別] 句子（唯讀，不改檔）
"""
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

# 各類別正則
PATTERNS: Dict[str, re.Pattern] = {
    "A": re.compile(
        r"唯一|首個|首个|首家|第一個|第一个|第一家|領先|领先|领跑|首屈一指|"
        r"\bthe only\b|\bonly (?:platform|company|AI)|\bfirst\b|\bleading\b|\bleader\b|\bpioneer|"
        r"[uú]nic[oa]\b|\bprimeir[oa]|\blíder|\bpioneir|\bliderança|\blider\b", re.I),
    "B": re.compile(
        r"Gartner|McKinsey|麥肯錫|麦肯锡|Stanford|史丹佛|斯坦福|\bIDC\b|PwC|普華永道|德勤|Deloitte|Statista|"
        r"世界經濟論壇|世界经济论坛|World Economic Forum|Forrester|\bBCG\b|Accenture|埃森哲|Harvard|哈佛|"
        r"HubSpot|Salesforce|\bMIT\b|Bloomberg|Reuters|IBM|OpenAI 調查|"
        r"研究顯示|研究显示|調查顯示|调查显示|研究指出|報告指出|报告指出|據統計|据统计|根據.{0,12}(?:報告|报告|研究|調查|调查)|"
        r"according to|study (?:shows|found)|survey|estudo|pesquisa|segundo (?:a|o|um)", re.I),
    "C": re.compile(
        r"學員|学员|客戶反|客户反|客戶回饋|客户反馈|客戶見證|用後|用后|使用後|使用后|案例|個案|个案|"
        r"case study|testimonial|feedback from|customer said|depoimento|caso de sucesso|estudo de caso|"
        r"before.{0,6}after|前後|前后|某間|某家|一間|一家.{0,8}(?:公司|企業|企业|商戶|商户|店)"),
    "D": re.compile(r"\d+(?:\.\d+)?\s?[%％]|\d+\s?(?:倍|成)\b|百分之"),
}
SPLIT = re.compile(r"(?<=[。！？!?；;])|(?<=\.)\s+")
TAG = re.compile(r"<[^>]+>")


def scan_file(path: Path) -> List[Tuple[int, str, str]]:
    """掃描單一檔案，回傳 (行號, 類別, 句子) 清單。"""
    hits: List[Tuple[int, str, str]] = []
    in_style = False
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if "<style" in line:
            in_style = True
        if in_style:
            if "</style>" in line:
                in_style = False
            continue
        text = TAG.sub(" ", line)
        for sent in SPLIT.split(text):
            s = sent.strip()
            if len(s) < 4:
                continue
            for cat, pat in PATTERNS.items():
                if pat.search(s):
                    hits.append((n, cat, s[:220]))
    return hits


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "articles")
    total: Dict[str, int] = {k: 0 for k in PATTERNS}
    for f in sorted(root.glob("*.html")):
        for n, cat, s in scan_file(f):
            total[cat] += 1
            print(f"{f.name}:{n} [{cat}] {s}")
    print("# TOTAL " + " ".join(f"{k}={v}" for k, v in total.items()))


if __name__ == "__main__":
    main()
