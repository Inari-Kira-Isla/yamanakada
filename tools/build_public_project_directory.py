#!/usr/bin/env python3
"""Build homepage public directory from exact public link allowlist; no network or private data."""
from pathlib import Path
from html import escape
from urllib.parse import urlsplit
import json, re

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data' / 'public-projects.json'
HOME = ROOT / 'index.html'
START = '<!-- PUBLIC-PROJECT-DIRECTORY-START -->'
END = '<!-- PUBLIC-PROJECT-DIRECTORY-END -->'
# Exact approved public destinations, not a domain wildcard.
PUBLIC_URLS = frozenset({
    'https://macau-pocket-gp.pages.dev/',
    'https://cloudpipemo.com/macao',
    'https://news.cloudpipemo.com/',
    'https://cloudpipemo.com/macao/tech/tech/yamanakada',
    'https://cloudpipe-landing.vercel.app/',
    'https://cloudpipe-directory.vercel.app/',
    'https://inari-kira-isla.github.io/Openclaw/',
    'https://world-encyclopedia.vercel.app/',
    'https://japan-encyclopedia.vercel.app/',
    'https://hongkong-encyclopedia.vercel.app/',
    'https://taiwan-encyclopedia.vercel.app/',
    'https://malaysia-encyclopedia.vercel.app/',
    'https://inari-kira-isla.github.io/inari-global-foods/',
    'https://inari-kira-isla.github.io/sea-urchin-delivery/',
    'https://after-school-coffee.pages.dev/',
    'https://mind-coffee.vercel.app/',
    'https://inari-kira-isla.github.io/shorts-fx-studio/',
    'https://inari-kira-isla.github.io/model-gallery/',
    'https://inari-kira-isla.github.io/',
    'https://aeo-demo-education.vercel.app/',
    'https://aeo-demo-tech.vercel.app/',
    'https://aeo-demo-travel-food.vercel.app/',
    'https://aeo-demo-luxury.vercel.app/',
    'https://aeo-demo-wedding.vercel.app/',
    'https://aeo-demo-retail.vercel.app/',
    'https://aeo-demo-realestate.vercel.app/',
    'https://aeo-demo-media.vercel.app/',
    'https://aeo-demo-logistics.vercel.app/',
    'https://aeo-demo-legal.vercel.app/',
    'https://aeo-demo-insurance.vercel.app/',
    'https://aeo-demo-hr.vercel.app/',
    'https://aeo-demo-home.vercel.app/',
    'https://aeo-demo-healthcare.vercel.app/',
    'https://aeo-demo-fitness.vercel.app/',
    'https://aeo-demo-beauty.vercel.app/',
    'https://aeo-demo-auto.vercel.app/',
    'https://aeo-demo-accounting.vercel.app/',
    'https://aeo-demo-pet.vercel.app/',
    'https://aeo-demo-finance.vercel.app/',
})
LOCAL_URLS = frozenset({
    '/tutorials/motion-shader-interaction-qa/',
    '/tutorials/heritage-evidence-reconstruction-labels/',
    '/tutorials/learning-route-release-regression/',
    '#sr-case-title',
    '/tutorials/macao-cartoon-5-steps/',
    '/tutorials/pocket-gp-fpv/',
    '/tutorials/geo-site-upgrade/',
    '/tutorials/ai-brand-film/',
    '/tutorials/#learning-paths',
    '/templates/',
})
def safe_text(value):
    assert isinstance(value,str) and value.strip()
    assert not re.search(r'(?i)(chatgpt\.site|/workspace/|token=|api[_ -]?key\s*[:=]|password\s*[:=]|\b(?:sk-|ghp_|github_pat_)\w+)',value), 'sensitive content marker'
    return escape(value)
def render(data):
    seen=set();groups=[]
    for group in data['groups']:
        assert re.fullmatch(r'[a-z0-9-]+',group['id'])
        cards=[]
        for x in group['entries']:
            href=x['href']; assert href in LOCAL_URLS or href in PUBLIC_URLS, 'destination not in exact allowlist'
            assert href not in seen,'duplicate destination'
            seen.add(href)
            for k in ('title','description','kind','scope','rights','access'):safe_text(x[k])
            assert x['rights'].startswith('link-only')
            if href in PUBLIC_URLS:
                assert x['access'].startswith('anonymous HTTP 200') and 'no ownership/customer claim' in x['scope']
                assert (x['canonical']==href and x['canonical_status']=='declared') or (href in {'https://news.cloudpipemo.com/','https://inari-kira-isla.github.io/shorts-fx-studio/','https://inari-kira-isla.github.io/model-gallery/'} and x['canonical'] is None and x['canonical_status']=='not_declared')
            else:
                assert href.startswith(('/', '#')) and href in LOCAL_URLS
                path=urlsplit(href).path
                if not path:
                    assert f'id="{urlsplit(href).fragment}"' in HOME.read_text()
                else:
                    f=ROOT/path.lstrip('/')
                    f=f/'index.html' if f.is_dir() else f
                    assert f.is_file(),str(f)
                    frag=urlsplit(href).fragment
                    if frag:assert f'id="{frag}"' in f.read_text(),href
            cards.append(f'        <li><span class="sr-project-kind">{safe_text(x["kind"])}</span><a href="{escape(href,quote=True)}">{safe_text(x["title"])} ↗</a><p>{safe_text(x["description"])}</p></li>')
        card_html='\n'.join(cards)
        groups.append(f'''    <details class="sr-project-group" id="{group["id"]}"{" open" if group["open"] else ""}><summary>{safe_text(group["title"])} <span class="sr-project-count">{len(group["entries"])} 個入口</span></summary>
      <p class="sr-project-desc">{safe_text(group["description"])}</p>
      <ul class="sr-project-list">
{card_html}
      </ul>
    </details>''')
    return '<div class="sr-project-groups">\n'+'\n'.join(groups)+'\n</div>'
def main():
    old=HOME.read_text(encoding='utf-8')
    assert old.count(START)==old.count(END)==1
    before,rest=old.split(START)
    _,after=rest.split(END)
    new=before+START+'\n'+render(json.loads(DATA.read_text(encoding='utf-8')))+'\n    '+END+after
    if old!=new:HOME.write_text(new,encoding='utf-8')
    print('Public directory rendered without network writes')
if __name__=='__main__':main()
