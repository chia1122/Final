"""Build the offline report and two level-matched, three-way listening tests."""
from base64 import b64encode,b64decode
from html.parser import HTMLParser
from compare import HERE,OUT,GROUPS,read_csv,read_audio,np,SR

labels={"rooster":"公雞","hen":"母雞"}
files=read_csv(OUT/"per_file.csv")
examples=read_csv(OUT/"examples.csv")
summary={(r["group"],r["metric"]):float(r["value"]) for r in read_csv(OUT/"summary.csv") if r["unit"]=="file"}
assert len(files)==80 and len(examples)==2
assert all(sum(int(r["additive"]) for r in files if r["group"]==g)==n for g,n in zip(GROUPS,[39,23]))
assert all(abs(summary[g,"free5"]-v)<.00001 for g,v in zip(GROUPS,[.856756,.748956]))
def table(rows):
    text='<div class="scroll"><table><thead><tr><th>比較項目</th><th>公雞</th><th>母雞</th></tr></thead><tbody>'
    for label,k,fmt in rows:
        vals=[format(summary[g,k],fmt) for g in GROUPS]
        text+=f'<tr><td>{label}</td><td>{vals[0]}</td><td>{vals[1]}</td></tr>'
    return text+"</tbody></table></div>"

def embed(p):
    return b64encode(p.read_bytes()).decode("ascii")

versions=[("original","原音"),("free2","自由選 2 峰"),("free5","自由選 5 峰"),("free10","自由選 10 峰"),
          ("harm2","依基頻合成 f₀、f₁"),("harm5","依基頻合成 f₀ 至 f₄")]
abc=[("reference","原音","Original"),("additive","加法合成","Additive · 5 峰"),
     ("subtractive","減法合成","Subtractive · LPC 24 階")]
assets=[]
def clip(path,label):
    assets.append(path)
    return f'<audio controls preload="metadata" aria-label="{label}" src="data:audio/wav;base64,{embed(path)}"></audio>'

def players():
    html='<div class="columns comparison">'
    panel=(HERE/"live-panel.html").read_text(encoding="utf-8")
    extra='<details class="more"><summary>其他加法版本與原始波形分數</summary><p class="note">下列四種加法版本保留舊版的共同增益，音量可能不同。分數使用調整試聽音量前的波形計算。自由選峰可獨立選擇頻率，諧波版則使用基頻的整數倍。</p><div class="columns">'
    for row in examples:
        g=row["group"]
        html+=f'<div class="bank {g}" data-group="{g}" data-animal="{labels[g]}"><div class="bankhead"><h3>{labels[g]}</h3><button type="button" class="run" hidden>依序播放 A → B → C</button></div><small>{row["file"]}</small>'
        html+=panel.format(animal=labels[g],duration="1.90" if g=="rooster" else "5.00",
                           loopname="前 1.9 秒" if g=="rooster" else "整段 5 秒")
        trio=[]
        for letter,(key,label,desc) in zip("ABC",abc):
            p=OUT/g/"ABC"/(key+".wav")
            y=read_audio(p)
            assert len(y)==5*SR and np.max(abs(y))<.91
            trio.append(y)
            html+=f'<div class="take" data-mode="{letter}　{label}"><div class="take-title"><b><i>{letter}</i>{label}</b><small>{desc}</small></div>'
            html+=clip(p,labels[g]+" "+letter+" "+label)+'</div>'
        levels=[20*np.log10(np.sqrt(np.mean(y*y))) for y in trio]
        assert np.ptp(levels)<.01
        assert np.corrcoef(trio[0],read_audio(OUT/g/"original.wav"))[0,1]>.99999
        assert np.corrcoef(trio[1],read_audio(OUT/g/"free5.wav"))[0,1]>.99999
        assert max(abs(np.corrcoef(trio[2],y)[0,1]) for y in trio[:2])<.99
        html+="</div>"
        extra+=f'<div><h3>{labels[g]}</h3><p class="note">五峰加法的原始波形解釋率為 {float(row["free5"]):.1%}。</p>'
        x=read_audio(OUT/g/"original.wav")
        assert len(x)==5*SR
        for key,label in versions[1:]:
            p=OUT/g/(key+".wav")
            y=read_audio(p)
            fit=1-np.sum((x-y)**2)/np.sum(x*x)
            assert abs(float(row[key])-fit)<1e-5
            if key=="free5": continue
            score=format(float(row[key]),".1%")
            extra+=f'<div class="player"><b>{label}</b><span>{score}</span>'+clip(p,labels[g]+" "+label)+'</div>'
        extra+="</div>"
    return html+"</div>"+extra+"</div></details>"

light="color-scheme:light;--bg:#fff;--fg:#162b51;--muted:#50617b;--blue:#1856bd;--teal:#006e67;--border:#cbd6e5;--head:#192d5a;--stripe:#f3f7fb;--hint:#eff6fc;--top:#192d5a;--day:block;--night:none"
dark="color-scheme:dark;--bg:#101923;--fg:#edf3fc;--muted:#becde0;--blue:#8ebeff;--teal:#66e0ca;--border:#3d516a;--head:#29405d;--stripe:#192636;--hint:#1c2d43;--top:#8ebeff;--day:none;--night:block"
page="""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>公雞與母雞｜即時調整正弦波數量與 LPC 階數 · ASAS</title>
<style>
:root{@@LIGHT@@}
@media screen and (prefers-color-scheme:dark){:root{@@DARK@@}}
@media screen{
 :root:has(.theme input[value=light]:checked){@@LIGHT@@}
 :root:has(.theme input[value=dark]:checked){@@DARK@@}
}
*{box-sizing:border-box}html,body{background-color:var(--bg);color:var(--fg)}
body{margin:auto;max-width:1100px;padding:32px 5vw;font:17px/1.78 "Microsoft JhengHei","PingFang TC",system-ui,sans-serif}
header{border-top:5px solid var(--top);padding-top:14px}.label{color:var(--blue);font-weight:700;letter-spacing:.06em;font-size:15px}
.topline{display:flex;align-items:center;flex-wrap:wrap;justify-content:space-between;gap:10px}
.theme{display:none}
@supports selector(:has(*)){.theme{display:inline-flex;gap:3px;padding:3px;border:1px solid var(--border);background:var(--stripe);border-radius:10px;font-size:14px;line-height:1.4}}
.theme label{position:relative;cursor:pointer}.theme input{position:absolute;opacity:0;width:1px;height:1px}
.theme span{display:block;padding:7px 13px;border-radius:7px;color:var(--fg);font-weight:600}
.theme input:checked+span{background:var(--blue);color:var(--bg)}
.theme input:focus-visible+span,:focus-visible{outline:3px solid var(--teal);outline-offset:3px}
.theme label:hover span{text-decoration:underline;text-underline-offset:3px}
h1,h2,h3{line-height:1.4;text-wrap:balance}h1{font-size:clamp(28px,3.6vw,39px);margin:12px 0}h2{font-size:clamp(22px,3vw,28px);margin:38px 0 12px}h3{margin:12px 0}
p{margin:10px 0}strong,a,a:visited{color:var(--blue)}nav{display:flex;gap:8px 18px;flex-wrap:wrap;font-size:15px;margin:15px 0}a{text-underline-offset:.25em}
img{width:100%;display:var(--day);height:auto;border:1px solid var(--border);margin:21px 0}img.night{display:var(--night)}
table{border-collapse:collapse;width:100%;font-size:16px;font-variant-numeric:tabular-nums}.scroll{overflow-x:auto;margin:15px 0}
td,th{padding:9px 16px;white-space:nowrap;text-align:right;border-bottom:1px solid var(--border)}td:first-child,th:first-child{text-align:left;white-space:normal}
th{background:var(--head);color:white}td{background:var(--bg);color:var(--fg)}td:nth-child(2){color:var(--blue)}td:nth-child(3){color:var(--teal)}tr:nth-child(even) td{background:var(--stripe)}
small,.note,footer{color:var(--muted);font-size:15px;font-weight:400}.columns{display:grid;grid-template-columns:1fr 1fr;gap:12px 32px}.columns>div{min-width:0}
.comparison{gap:18px;margin:18px 0}.bank{--accent:var(--blue);border:1px solid var(--border);border-top:4px solid var(--accent);border-radius:10px;padding:16px 20px 9px}
.bank.hen{--accent:var(--teal)}.bankhead,.take-title{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:5px 8px}
.bankhead h3{color:var(--accent);margin:0;font-size:24px}.bank>small{display:block;font-size:14px;margin:0 0 12px}
.run{background:var(--accent);color:var(--bg);border:0;font:inherit;font-weight:700;font-size:14px;border-radius:7px;min-height:40px;padding:7px 13px;cursor:pointer}
.run:hover{text-decoration:underline;text-underline-offset:3px}.take{border-top:1px solid var(--border);padding:12px 0 9px}.take-title{font-size:16px}
.take-title i{display:inline-block;font:700 14px/25px system-ui;text-align:center;width:25px;background:var(--stripe);color:var(--accent);border-radius:5px;margin-right:8px}
.take-title small{font-size:14px}.take.playing .take-title i{background:var(--accent);color:var(--bg)}.take.playing b{color:var(--accent)}
.status{font-size:14px;color:var(--muted)}.status:not(:empty){padding:4px 0}
.more{margin-top:12px;padding-top:10px}section{scroll-margin-top:16px}#listen h2{margin-top:27px}
@media(max-width:820px){.comparison{grid-template-columns:1fr}.bank{padding:14px 15px 6px}}
.player{border-top:1px solid var(--border);padding:9px 0;font-size:16px}.player span{float:right;color:var(--blue);font-weight:bold}.columns>div+div span{color:var(--teal)}
audio{display:block;width:100%;height:43px;margin:5px 0;color-scheme:inherit}details,footer{border-top:1px solid var(--border);margin:24px 0;padding-top:16px}summary{font-weight:bold;cursor:pointer;color:var(--blue)}
li{margin:9px 0}ul{padding-left:1.4em}.callout{color:var(--fg);background:var(--hint);border-left:4px solid var(--blue);padding:12px 16px;margin:18px 0}
@media(max-width:670px){.columns{grid-template-columns:1fr}td,th{padding:7px 9px;font-size:14px}body{font-size:16px;padding-top:18px}img{width:109%;margin-left:-4.5%}.topline{gap:12px}}
@media print{nav,.columns,.theme{display:none}figure,table{break-inside:avoid}h2{break-after:avoid}th{background:white;color:var(--fg)}}
@@LIVE_CSS@@
</style></head><body>
<header><div class="topline"><div class="label">ASAS　/　ESC-50　　公雞 40 段・母雞 40 段</div>
<div class="theme" role="radiogroup" aria-label="顯示模式">
<label><input type="radio" name="theme" value="auto" checked><span>跟隨系統</span></label>
<label><input type="radio" name="theme" value="light"><span>淺色</span></label>
<label><input type="radio" name="theme" value="dark"><span>深色</span></label>
</div></div>
<h1>公雞與母雞的叫聲合成比較</h1>
<nav><a href="#listen">即時試聽</a><a href="#spectral">頻譜與基頻</a><a href="#score">加法重建結果</a><a href="#limits">敏感度與限制</a></nav></header>
<section id="listen"><h2>01　原音、加法與減法合成</h2>
<p class="instructions" hidden>點 <b>B 加法</b> 或 <b>C 減法</b> 開始播放，拖動滑桿就能聽到變化。點 <b>A 原音</b> 可從同一位置對照。兩組參數可以分開調整。</p>
<p class="legacy-tip">這裡可試聽原音、5 個正弦波的加法合成及 24 階 LPC 減法合成。若看不到滑桿，請下載 HTML，用 Chrome 或 Edge 開啟並允許 JavaScript。</p>
@@PLAYERS@@
<p class="note">公雞可比較長音的音高和尾音，母雞可比較短促叫聲的起音和間隔。滑桿只改變這兩段示範，後面的 80 段錄音統計維持原實驗設定。</p>
<details class="more"><summary>試聽操作與合成參數</summary>
<ul>
<li>單獨播放時，點選波形可跳到指定位置。公雞叫聲集中在開頭，預設循環前 1.9 秒。取消循環可聽完整 5 秒。連播會採用目前設定，依序播放三段完整音檔，每段間隔 0.3 秒。下載 WAV 會匯出目前選取版本的完整 5 秒。</li>
<li>兩類各按五峰解釋率由低到高排列，選第 20 檔。A、B、C 在每組內匹配整段均方根音量（RMS）。互動版統一比原試聽檔降低 4 dB，為不同參數的波峰預留空間。聽感音量仍可能有差異。</li>
<li><b>B　加法合成</b>　每個有效音框自由選 1–32 個強峰，預設 5 個。頻率取自原錄音的頻譜，調整數量時重新估計振幅與相位，再將正弦波相加。這些強峰不限定為基頻的整數倍。</li>
<li><b>C　減法合成</b>　LPC 可選 2–64 階，預設 24 階。以估計的 f₀ 產生連續相位的脈衝列，再混入白噪聲。週期性越高，脈衝占比越大。改變階數時，保持激勵固定，用選定階數的逐框 LPC 全極點濾波器重新濾波，依原音的短時能量調整增益，使用 Hann 窗重疊相加。激勵不含原音波形或完整 LPC 殘差。</li>
<li>44.1 kHz 單聲道，窗長 2,048 點，步長 512 點。自相關法估計 LPC，極點半徑乘以 0.999。自相關峰從 0.35 到 0.90 時，脈衝功率權重從 0 線性增加至 1。白噪聲種子為公雞 20261218、母雞 20261219。</li>
</ul></details>
<p class="note">減法合成僅用於這兩段示範。新聲源相位與原音不同，因此不以逐樣本波形分數判斷聽感優劣。下方 80 段錄音的統計仍是加法合成實驗。</p></section>
<section id="spectral"><h2>02　聲音的能量分布</h2>
<p>在這批錄音中，每框用 5 個強峰做加法合成，公雞的整段波形解釋率中位數是 <strong>85.7%</strong>，母雞為 <strong>74.9%</strong>。母雞錄音中，接近週期性振動的音框較少。若只分析這些音框，兩組所需的頻帶數更接近。</p>
<img width="3200" height="1800" src="data:image/png;base64,@@IMAGE@@" alt="公雞和母雞五峰整段波形解釋率相差 10.8 個百分點。只比較高週期性框時，M90 分別為 3 和 4。">
<img class="night" width="3200" height="1800" src="data:image/png;base64,@@NIGHT@@" alt="公雞和母雞五峰整段波形解釋率相差 10.8 個百分點。只比較高週期性框時，M90 分別為 3 和 4。">
<p>每段長 5 秒。每檔先算音框中位數或框數占比，再跨 40 檔取中位數，讓每段錄音的權重相同。原報告推薦先試加法合成的錄音，公雞有 39 段、母雞有 23 段。</p>
@@FEATURES@@
<p>本報告由 0 開始編號，f₀ 是基頻，f₁ = 2f₀，f₂ = 3f₀。高週期性框指正規化自相關至少為 0.70 的有效音框。同一段錄音的 f₀、f₁ 能量占比，是將兩個頻帶的功率相加，再除以 80 Hz–10 kHz 總功率。</p>
<p class="note">此處估計基頻使用各檔全部高週期性框，與先前公雞實驗只看主啼聲後半的 724.5 Hz 採用不同時間範圍。拓寬搜尋範圍至 100–1,500 Hz，公雞和母雞的中位數變成 748.1、676.3 Hz，顯示基頻估計受選框及倍頻誤判影響。</p></section>
<section id="score"><h2>03　比較完整 5 秒的加法重建波形</h2>
<p>波形解釋率 = 1 − Σ(原音 − 合成音)² / Σ原音²。每段原音與重建音逐樣本比較，再取各組中位數。完全重合為 100%，輸出靜音為 0%。</p>
@@FITS@@
<p>兩組 80 檔從 2 峰增加到 5 峰、再增加到 10 峰，分數都提高。公雞有 13 / 40 段使用 5 峰便達到 90%，母雞為 2 / 40 段。母雞五峰分數的中間 50% 落在 71.1%–85.4%，與公雞的 78.8%–92.1% 有重疊。</p>
<div class="callout"><b>試做建議</b>　公雞可從 5 峰開始。母雞可先辨認週期明顯的部分，再比較 5 峰與 10 峰。母雞原先獲加法推薦的 23 檔，五峰整段分數中位數是 83.7%，另 17 檔為 71.5%。兩段減法示範無法代表全部錄音的合成效果。</div></section>
<section id="limits"><h2>04　哪些音框拉開了差距？</h2>
<p>為比較不同片段，保留同一份五峰合成音，把原音與殘差都分框。在 80 Hz–10 kHz 內逐框算 1 − 殘差功率 / 原音功率，再取檔內與組內中位數。此處每框等權，整段波形分數則較受大音量片段影響。</p>
@@MATCH@@
<p>所有有效框的兩組差距是 17.0 個百分點，只看高週期性框時縮小至 11.0 個百分點。提高音量門檻也會改變結果。由 −30 dB 提高至 −10 dB 時，M90 由公雞 4.5、母雞 9 降至 3.5 和 5。自動篩選仍無法區分背景聲、重疊叫聲和發聲型態。</p>
<h3>若只改評分頻帶，結果如何？</h3>
<p>維持完整 5 秒，僅保留 80 Hz–10 kHz 評分，公雞與母雞分別為 85.8% 和 77.3%，差距仍有 8.5 個百分點。母雞錄音 4-197103-A-6.wav 的 M90 僅 2，卻有 71.3% 的總能量低於 80 Hz。該檔全頻分數為 27.8%，限於分析頻帶後為 94.6%。這段低頻的來源尚未確認。</p>
<h3>M90 適合預測哪種重建表現？</h3>
<p>公雞的 M90 與整段五峰分數呈負相關（Spearman ρ = −0.91），母雞為 −0.43。改用與 M90 相同的頻帶、有效框及逐框中位數，兩組分別為 −0.93 和 −0.92。M90 與自由選峰共用找峰方式，這是同批資料的關聯分析。</p>
<details><summary>資料來源、重現設定及限制</summary><ul>
<li>資料取自專案 ESC-50 的 rooster 與 hen，涵蓋 33 與 28 個錄音來源。排除跨類重複的來源 134049、234879，再將每個來源的檔案中位數等權彙整，五峰分數為公雞 86.0%（31 個來源）、母雞 74.9%（26 個來源）。來源數不能換算成個體數。</li>
<li>44.1 kHz 單聲道，以 2,048 點對稱 Hann 窗、512 點步長分析。去平均後 RMS 不低於檔內最大值 −30 dB 的為有效音框。80 檔重算的有效框數與 M90 皆吻合原專案。LPC 包絡誤差與加法推薦沿用原統計。公雞有效框共 7,110，母雞共 12,450。</li>
<li>M90 依局部峰功率由高到低取峰值左右各 2 格，重疊去重，直到累積分析頻帶 90% 功率。頻帶數與正弦波數不可直接互換。基頻採未加窗音框，搜尋 150–1,000 Hz，取達最高自相關峰 90% 的最短延遲並內插。以 0.70 為高週期門檻，兩組各 40 檔均有至少 10 個高週期性框。</li>
<li>自由選峰以三點拋物線內插對數功率，諧波版採當框基頻候選值。各版均用全部有效框，以 Hann 加權最小平方法估計振幅與相位，經窗函數重疊相加並正規化。各框獨立估參數，無跨框軌跡約束。相同峰數的自由選峰和諧波模型參數量不同。</li>
<li>結果描述這批錄音類別。叫聲用途、收音及背景條件未配對控制，無法將差異直接歸因於性別，波形解釋率也不等同聽感相似度。</li>
</ul></details></section><footer>ASAS Final Project　·　資料取自 <a href="https://github.com/karolpiczak/ESC-50">ESC-50</a> 專案錄音。示範音檔來自 1-34119-A-1.wav 與 2-127109-A-6.wav。試聽、圖表與分析資料均可離線使用。</footer></body></html>"""
items={
    "FEATURES":[("M90（頻帶數）","M90","g"),("LPC 包絡誤差（dB）","LPC_dB",".2f"),("高週期性框占有效框比例","periodic",".1%"),
       ("估計基頻 f₀（Hz，高週期性框）","f0_Hz",".1f"),("f₀、f₁ 合計能量占比（高週期性框）","f0f1_good",".1%"),
       ("五個強峰頻帶能量覆蓋率（全部有效框）","band5",".1%")],
    "FITS":[(label,key,".1%") for key,label in versions[1:]],
    "MATCH":[("全部有效框的 M90","M90","g"),("高週期性框的 M90","M90_periodic","g"),
        ("五峰解釋率，全部有效框","matched5",".1%"),("五峰解釋率，高週期性框","matched5_periodic",".1%")]}
for key,rows in items.items():
    page=page.replace("@@"+key+"@@",table(rows))
fig=OUT/"ASAS_rooster_vs_hen.png"
night=OUT/"ASAS_rooster_vs_hen_dark.png"
page=page.replace("@@LIGHT@@",light).replace("@@DARK@@",dark).replace("@@NIGHT@@",embed(night))
page=page.replace("@@IMAGE@@",embed(fig)).replace("@@PLAYERS@@",players())
def source(name):
    return (HERE/name).read_text(encoding="utf-8")
page=page.replace("@@LIVE_CSS@@",source("live.css"))
engine=source("live-core.js").replace("/* INSERT_ENGINES */",source("live-add.js")+"\n"+source("live-lpc.js"))
packed="".join(f'<script type="application/octet-stream" data-model="{g}">{embed(OUT/"live"/(g+".bin"))}</script>' for g in GROUPS)
page=page.replace("</body>",packed+"<script>"+engine+"\n"+source("listen.js")+"</script></body>")
assert "@@" not in page
class Check(HTMLParser):
    def __init__(self):
        super().__init__()
        self.embeds=[]
        self.ids=set()
        self.targets=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ("audio","img"):
            self.embeds.append(b64decode(a["src"].split(",",1)[1],validate=True))
        if "id" in a: self.ids.add(a["id"])
        if tag=="a" and a["href"].startswith("#"): self.targets.add(a["href"][1:])
check=Check()
check.feed(page)
assert check.targets==check.ids and len(check.ids)==4
assert len(assets)==len(set(assets))==14
ordered=[OUT/g/"ABC"/(k+".wav") for g in GROUPS for k,_,_ in abc]
ordered.extend(OUT/g/(k+".wav") for g in GROUPS for k,_ in versions if k not in ("original","free5"))
assert check.embeds==[p.read_bytes() for p in ordered]+[fig.read_bytes(),night.read_bytes()]
(HERE/"ASAS_rooster_vs_hen.html").write_text(page,encoding="utf-8")
print("Verified 10 additive scores, two aligned ABC sets, 14 embedded WAVs, both chart themes and cross-links.")
