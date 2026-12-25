#!/usr/bin/env python3
"""日経RSSを取得し、関心分野で選別して ダッシュボードHTML を書き出す。
使い方: python3 build.py 出力先.html"""
import sys, os, re, json, html, unicodedata, urllib.request
from datetime import datetime, timezone, timedelta

FEED = "https://assets.wor.jp/rss/rdf/nikkei/"
FEEDS = ["news", "business", "technology", "economy"]
SITE = "https://www.nikkei.com/"
JST = timezone(timedelta(hours=9))

# [分野, 重み, 見出しの言葉]（Androidウィジェットと同じ）
TOPICS = [
    ("BPO", 6, r"BPO|業務委託|アウトソーシング|外部委託|民間委託|事務受託|コールセンター|コンタクトセンター|人材派遣|派遣会社"),
    ("自治体", 5, r"自治体|市役所|区役所|県庁|府庁|市町村|市長|町長|知事|行政|デジタル庁|マイナ(ンバー|カード|保険証)|ガバメント|公共サービス|地方創生|ふるさと納税|給付|特別市|議会"),
    ("景気", 1, r"短観|景況感|消費者物価|実質賃金|有効求人倍率|倒産"),
    ("AI・DX", 3, r"生成AI|AIエージェント|オープンAI|アンソロピック|Anthropic|OpenAI|ChatGPT|Claude|Gemini|DX|デジタル化|業務自動化|業務効率|SaaS"),
    ("AI・DX", 1, r"(^|[^A-Za-z])AI($|[^A-Za-z])"),
    ("人材", 3, r"人手不足|人材|賃上げ|離職|転職|中途採用|新卒|管理職|人事|育成|研修|リスキリング|学び直し|働き方|残業|最低賃金|雇用"),
    ("起業", 3, r"起業|創業支援|副業|フリーランス|中小企業|事業承継|スタートアップ|新興企業"),
    ("地域", 2, r"兵庫|神戸|大阪|関西|福岡|九州|北九州|熊本"),
    ("趣味", 2, r"カメラ|3Dプリンター|釣り|高速道路|名建築|近代建築|絶景"),
]
SKIP = re.compile(r"大リーグ|Jリーグ|J1|ゴルフ|競馬|プロ野球|サッカー|ラグビー|バスケ|大相撲|訃報|死去|株価材料")
ORDER = ["BPO", "自治体", "AI・DX", "人材", "起業", "地域", "景気", "趣味"]


def plain(s):
    s = re.sub(r"<!\[CDATA\[([\s\S]*?)\]\]>", r"\1", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def part(x, name):
    m = re.search(r"<" + name + r"[^>]*>([\s\S]*?)</" + name + ">", x)
    return plain(m.group(1)) if m else ""


def fetch():
    out = []
    for f in FEEDS:
        try:
            xml = urllib.request.urlopen(urllib.request.Request(FEED + f + ".rdf", headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "replace")
        except Exception as e:
            print("skip", f, e, file=sys.stderr)
            continue
        for x in re.findall(r"<item[\s>][\s\S]*?</item>", xml):
            url, title, d = part(x, "link"), part(x, "title"), part(x, "dc:date")
            try:
                at = datetime.fromisoformat(d.replace("Z", "+00:00"))
            except ValueError:
                continue
            if title and url.startswith(SITE):
                out.append({"url": url, "title": title, "at": at})
    return out


def judge(a):
    t = unicodedata.normalize("NFKC", a["title"])
    hit = [] if SKIP.search(t) else [h for h in TOPICS if re.search(h[2], t)]
    tags = list(dict.fromkeys(h[0] for h in hit))
    return {**a, "tags": tags, "w": sum(h[1] for h in hit)}


def main(dest):
    now = datetime.now(timezone.utc)
    seen, items = set(), []
    for a in map(judge, fetch()):
        if a["url"] in seen or a["title"] in seen or now - a["at"] > timedelta(hours=48):
            continue
        seen |= {a["url"], a["title"]}
        items.append(a)
    if not items:
        sys.exit("見出しを取得できませんでした")
    score = lambda a: a["w"] - (now - a["at"]).total_seconds() / 3600 / 12
    mine = sorted([a for a in items if a["w"]], key=score, reverse=True)[:60]
    rest = sorted([a for a in items if not a["w"]], key=lambda a: a["at"], reverse=True)[:15]
    data = [{"t": a["title"], "u": a["url"], "at": a["at"].astimezone(JST).strftime("%Y-%m-%dT%H:%M"),
             "g": a["tags"], "s": round(score(a), 2)} for a in mine + rest]
    # 過去のピックアップ: data/history.json に貯め、90日分を残す
    hp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "history.json")
    try:
        hist = json.load(open(hp, encoding="utf-8"))
    except (OSError, ValueError):
        hist = []
    known = {h["u"] for h in hist}
    hist += [{k: d[k] for k in ("t", "u", "at", "g")} for d in data if d["g"] and d["u"] not in known]
    cut = (now - timedelta(days=90)).astimezone(JST).strftime("%Y-%m-%dT%H:%M")
    hist = sorted([h for h in hist if h["at"] >= cut], key=lambda h: h["at"], reverse=True)
    os.makedirs(os.path.dirname(hp), exist_ok=True)
    json.dump(hist, open(hp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    now_urls = {d["u"] for d in data}
    past = [h for h in hist if h["u"] not in now_urls]
    stamp = now.astimezone(JST).strftime("%Y年%-m月%-d日 %H:%M")
    page = TEMPLATE.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")) \
        .replace("__PAST__", json.dumps(past, ensure_ascii=False).replace("</", "<\\/")).replace("__ORDER__", json.dumps(ORDER, ensure_ascii=False)).replace("__STAMP__", stamp) \
        .replace("__N__", str(len(mine))).replace("__ALL__", str(len(items)))
    open(dest, "w", encoding="utf-8").write(page)
    print(f"{len(mine)} picked / {len(items)} total -> {dest}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>日経ダッシュボード</title>
<meta name="claude:search" content="日経新聞の見出しから、関心分野（BPO、自治体、AI・DX、人材、起業など）に合う記事だけを選んで並べたニュースダッシュボード。分野ごとの件数を棒で示し、分野ボタンで絞り込み、見出しをクリックすると日経の記事が開く。白地に紺のアクセントの新聞風の一覧。">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;600;700&family=Noto+Serif+JP:wght@600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#0d0e18);--ink:light-dark(#14110f,#eceef6);--soft:light-dark(#5d6068,#a3a7b6);--acc:light-dark(#1d2bd8,#9aa6ff);--line:light-dark(#e2e4ea,#262838);--tint:light-dark(#eef0fd,#181b33)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Noto Sans JP",system-ui,sans-serif;overflow-x:clip}
main{max-width:1240px;margin:0 auto;padding:28px 20px 48px}
header{display:flex;flex-wrap:wrap;gap:8px 24px;align-items:end;justify-content:space-between;border-bottom:3px solid var(--ink);padding-bottom:14px}
h1{font:600 clamp(30px,5vw,46px)/1.1 "Noto Serif JP",serif;margin:0}
.meta{color:var(--soft);font-size:14px}
.top{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:32px;margin-top:24px}
@media(max-width:760px){.top{grid-template-columns:minmax(0,1fr)}}
h2{font-size:15px;margin:0 0 10px;color:var(--soft);font-weight:600}
.bars button{all:unset;cursor:pointer;display:grid;grid-template-columns:5.5em minmax(0,1fr) 2em;gap:10px;align-items:center;width:100%;padding:7px 6px;border-radius:6px;font-size:15px;min-height:36px}
.bars button:hover,.bars button[aria-pressed=true]{background:var(--tint)}
.bars button:focus-visible{outline:2px solid var(--acc)}
.bar{height:12px;background:var(--acc);border-radius:2px}
.bars b{text-align:end}
.lead a{display:block;margin-top:4px;font:600 clamp(20px,2.6vw,27px)/1.4 "Noto Serif JP",serif}
a{color:inherit;text-decoration:none}a:hover{color:var(--acc);text-decoration:underline}
.tag{display:inline-block;font-size:13px;font-weight:700;color:var(--acc);background:var(--tint);border-radius:4px;padding:1px 8px;margin-inline-end:6px}
.when{color:var(--soft);font-size:13px}
ol{list-style:none;margin:0;padding:0}
.list{margin-top:32px;columns:2 380px;column-gap:40px}
.list li{break-inside:avoid;padding:12px 0;border-top:1px solid var(--line)}
.list li a{display:block;font-weight:600;margin-top:4px}
.lead li{padding:12px 0;border-top:1px solid var(--line)}.lead li:first-child{border-top:0;padding-top:0}
.other{margin-top:36px}
.past{margin-top:48px;border-top:3px solid var(--ink);padding-top:14px}
.past h2{font:600 26px/1.2 "Noto Serif JP",serif;color:var(--ink);margin:0 0 6px}
.past input{font:inherit;font-size:16px;width:100%;max-width:420px;padding:10px 12px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);margin:8px 0 4px}
.past input:focus-visible{outline:2px solid var(--acc)}
.past h3{font-size:16px;margin:24px 0 0;padding-bottom:6px;color:var(--acc)}
.past .list{margin-top:0}
.other summary{cursor:pointer;color:var(--soft);font-size:15px;min-height:44px;display:flex;align-items:center}
</style></head><body><main>
<header><h1>関心ニュース <span id="n">__N__</span>件</h1>
<div class="meta">日経の新着 __ALL__ 件から選別 · __STAMP__ 更新</div></header>
<div class="top">
<section><h2>分野別の件数（押すと絞り込み）</h2><div class="bars" id="bars"></div></section>
<section class="lead"><h2>いま一番関心が高い記事</h2><ol id="lead"></ol></section>
</div>
<ol class="list" id="list"></ol>
<details class="other"><summary>関心分野に当たらなかった新着</summary><ol class="list" id="rest"></ol></details>
<section class="past"><h2>過去のピックアップ</h2><div class="meta" id="pmeta"></div>
<input id="q" type="search" placeholder="見出しを検索（例: 自治体 AI）" aria-label="過去の見出しを検索"><div id="past"></div></section>
</main>
<script>
{
const D=__DATA__,P=__PAST__,ORDER=__ORDER__;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const today=new Date().toLocaleDateString("sv-SE",{timeZone:"Asia/Tokyo"});
const when=a=>{const[d,t]=a.split("T");return d===today?t:+d.slice(5,7)+"/"+ +d.slice(8,10)+" "+t};
const mine=D.filter(a=>a.g.length),rest=D.filter(a=>!a.g.length);
const li=a=>`<li>${a.g.map(g=>`<span class="tag">${esc(g)}</span>`).join("")}<span class="when">${esc(when(a.at))}</span><a href="${esc(a.u)}" target="_blank" rel="noopener">${esc(a.t)}</a></li>`;
const count=ORDER.map(g=>[g,mine.filter(a=>a.g.includes(g)).length]),max=Math.max(1,...count.map(c=>c[1]));
let pick=null;
const draw=()=>{
  const sel=pick?mine.filter(a=>a.g.includes(pick)):mine,byTime=[...sel].sort((a,b)=>b.at.localeCompare(a.at));
  document.getElementById("n").textContent=sel.length;
  document.getElementById("bars").innerHTML=count.map(([g,n])=>`<button data-g="${esc(g)}" aria-pressed="${pick===g}"><span>${esc(g)}</span><span><span class="bar" style="display:block;width:${n/max*100}%"></span></span><b>${n}</b></button>`).join("");
  document.getElementById("lead").innerHTML=sel.slice(0,3).map(li).join("")||"<li>該当する記事はありません</li>";
  document.getElementById("list").innerHTML=byTime.filter(a=>!sel.slice(0,3).includes(a)).map(li).join("");
  drawPast();
};
const wk="日月火水木金土";
const drawPast=()=>{
  const q=document.getElementById("q").value.trim().split(/\s+/).filter(Boolean);
  const sel=P.filter(a=>(!pick||a.g.includes(pick))&&q.every(w=>a.t.includes(w)));
  const days=[...new Set(sel.map(a=>a.at.slice(0,10)))];
  document.getElementById("pmeta").textContent=(pick?pick+"の記事 · ":"")+sel.length+"件（最大90日分）";
  document.getElementById("past").innerHTML=days.map(d=>{const dt=new Date(d+"T00:00");return`<h3>${+d.slice(5,7)}月${+d.slice(8,10)}日（${wk[dt.getDay()]}）</h3><ol class="list">${sel.filter(a=>a.at.startsWith(d)).map(li).join("")}</ol>`}).join("")||"<p class=meta>まだ過去の記事はありません。更新のたびに貯まっていきます。</p>";
};
document.getElementById("q").addEventListener("input",drawPast);
document.getElementById("rest").innerHTML=rest.map(li).join("");
document.getElementById("bars").addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;pick=pick===b.dataset.g?null:b.dataset.g;draw()});
addEventListener("claude:export",e=>e.detail.setRows("#list",D.map(a=>({分野:a.g.join("・")||"その他",日時:a.at,見出し:a.t,URL:a.u}))));
draw();
}
</script></body></html>"""

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "index.html")
