"""Generate the offline listening sheet from the rendered WAVs and measurements."""
import base64,csv
from synthesize import BASE,KEYS,NAMES,SOURCES,fname,FS,N,HOP,K,ORDER,read,lpc_coeff
import numpy as np

with (BASE/'measures.csv').open(encoding='utf-8-sig') as f:
    metrics={(row['clip'],row['method']):row for row in csv.DictReader(f)}
labels=['參考音','加法合成','減法合成']
descs=[
    ('4.5 kHz', '成組短鳴', '聽每組短鳴的起音、停頓，以及連續幾聲的音高變化。','0.10–3.10 秒'),
    ('5 kHz', '背景已減弱', '這段和下一段來自同一時間。先聽突出的鳴聲，再比較保留背景後的差異。','0.30–3.30 秒'),
    ('5 kHz', '保留環境聲', '留意鳴聲之間持續的沙沙聲，以及兩種合成如何處理這層聲音。','0.30–3.30 秒'),
    ('2.35 kHz','較低的長顫音','聽長音內部細小的脈動，對照持續發聲時的顆粒感。','0.34–3.34 秒')]
order=[KEYS[i] for i in [0,1,3,2]]

def embed_file(name):
    return (BASE/name).read_text(encoding='utf-8')

def excitation(i,key):
    seed=1621+KEYS.index(key)
    samples=len(read(fname(key,'Reference')))
    size=samples+(-samples)%HOP+8192
    noise=np.random.default_rng(seed).standard_normal(size).astype('<f8')
    encoded=base64.b64encode(noise.tobytes()).decode('ascii')
    return f'<script type="application/octet-stream" id="excitation-{i+1}" data-seed="{seed}">{encoded}</script>'

engine='\n'.join(embed_file(f) for f in ['synth-common.js','additive.js','lpc.js','processor.js'])
def frame_example(key):
    """Use the synthesizer's actual frame grid, loading and pole contraction."""
    x=read(fname(key,'Reference'))
    buf=np.pad(x,(N//2,N//2+(-len(x))%HOP))
    frames=np.lib.stride_tricks.sliding_window_view(buf,N)[::HOP]
    y=frames-frames.mean(axis=1,keepdims=True)
    j=int(np.argmax((y*y).mean(axis=1)))
    coefs=lpc_coeff(y[j])[1:]*.999**np.arange(1,ORDER+1)
    assert len(coefs)==24 and np.isfinite(coefs).all()
    values=''.join(f'<div><dt>b<sub>{k}</sub></dt><dd>{v:.7f}</dd></div>'
                   for k,v in enumerate(coefs,1))
    peaks=[float(metrics[key,version]['spectral_peak_hz']) for version in NAMES]
    seed=1621+KEYS.index(key)
    return f"""<details class="example">
    <summary>本段實測主峰與 LPC 係數</summary>
    <div class="peaks">{''.join(f'<div>{label}<strong>{hz:,.2f} Hz</strong></div>' for label,hz in zip(labels,peaks))}</div>
    <p>上方數值取自各版本 3 秒內所有完整音框的累加功率譜。合成時會逐框估計頻率與濾波器係數，沒有將主峰鎖定在標題的頻率。</p>
    <h3>減法合成範例　<span>白噪聲種子 {seed}</span></h3>
    <p>選取參考音去平均後 RMS 最高的合成音框。第 {j+1} 框的中心位於本段第 {j*HOP/FS:.4f} 秒。下列為這一框實際套用的濾波器分母係數，已包含極點收縮，常數項 b<sub>0</sub> = 1。</p>
    <dl class="coeffs">{values}</dl><a href="#parameters">查看四組共用的合成設定 ↓</a></details>"""


def settings():
    return f"""<section id="parameters" class="parameters" aria-labelledby="paramtitle">
    <div class="title"><h2 id="paramtitle">合成參數與方法</h2><a href="#top">回到試聽 ↑</a></div>
    <p>即時試聽可調整每框的正弦波上限 K 與 LPC 階數 P。每組錄音使用固定的一段白噪聲，調整階數時沿用相同的激勵訊號。兩種合成方法共用參考音的音量起伏。</p>
    <div class="methods">
    <div class="plus"><h3>加法合成 <span>Additive</span></h3>
    <p>找出頻譜中的局部峰，估計各峰的頻率、振幅與相位，再將正弦波相加。</p>
    <dl>
    <div><dt>正弦波數量</dt><dd>每框上限 K 可選 1–32 條，預設 <b>{K}</b> 條</dd></div>
    <div><dt>選峰範圍</dt><dd>80 Hz–10 kHz</dd></div>
    <div><dt>峰值門檻</dt><dd>距該框帶內最強峰 70 dB 以內</dd></div>
    <div><dt>最小峰距</dt><dd>內插前至少 3 格，約 {3*FS/N:.2f} Hz</dd></div>
    <div><dt>頻率估計</dt><dd>對數功率三點拋物線內插，修正上限為 ±0.5 格</dd></div>
    <div><dt>振幅與相位</dt><dd>Hann 加權最小平方法，正規化項 10<sup>−8</sup>I</dd></div>
    </dl></div>
    <div class="minus"><h3>減法合成 <span>Subtractive</span></h3>
    <p>用參考音估計時變濾波器，讓新產生的白噪聲通過濾波器，形成接近鳴聲的頻譜輪廓。</p>
    <dl>
    <div><dt>激勵訊號</dt><dd>高斯白噪聲，平均 0、變異數 1</dd></div>
    <div><dt>濾波器</dt><dd>LPC 全極點濾波器。P 可選 2–64 階，預設 <b>{ORDER} 階</b></dd></div>
    <div><dt>係數估計</dt><dd>全頻帶自相關與 Yule–Walker 方程，逐框更新</dd></div>
    <div><dt>自相關 FFT</dt><dd>{2*N:,} 點，正規化後主對角線加 10<sup>−9</sup></dd></div>
    <div><dt>極點收縮</dt><dd>b<sub>k</sub> = a<sub>k</sub> × 0.999<sup>k</sup>，減少振鈴</dd></div>
    <div><dt>濾波 FFT</dt><dd>8,192 點，反轉換後取中央 {N:,} 點</dd></div>
    </dl></div></div>
    <div class="equation"><b>減法濾波器</b><span>H(z) = 1 / (1 + ∑<sub>k=1</sub><sup>P</sup> b<sub>k</sub> z<sup>−k</sup>)</span></div>
    <p class="explain">a<sub>k</sub> 由參考音估計，b<sub>k</sub> 是濾波時使用的係數。可在滑桿下方展開查看一框的數值。激勵訊號獨立產生，沒有使用原音的 LPC 殘差。</p>
    <h3>共同分析與播放設定</h3>
    <dl class="shared">
    <div><dt>音訊格式</dt><dd>{FS:,} Hz，16 位元 PCM，單聲道 WAV。每版 3 秒，連播間隔 0.5 秒。</dd></div>
    <div><dt>分析窗長</dt><dd>{N:,} 點（{1000*N/FS:.2f} ms），對稱 Hann 窗。合成時以中心對齊，兩端補零，每框去平均。</dd></div>
    <div><dt>音框位移</dt><dd>{HOP} 點（{1000*HOP/FS:.2f} ms），重疊率 {1-HOP/N:.0%}。兩法採用加窗後的正規化重疊相加（Overlap-Add）。</dd></div>
    <div><dt>頻譜分析</dt><dd>{N:,} 點 FFT，每格約 {FS/N:.2f} Hz。此解析度用於加法選峰及頻譜距離量測。</dd></div>
    <div><dt>振幅包絡</dt><dd>以 176 點（約 4 ms）計算短時 RMS，每 44 點（約 1 ms）更新一次，再線性內插。</dd></div>
    <div><dt>音量控制</dt><dd>參考包絡除以合成包絡，分母下限 0.075。以 89 點 Hann 窗平滑增益，合成音首尾各漸變 3 ms。</dd></div>
    <div><dt>整段音量</dt><dd>每個 3 秒版本對齊至約 −26 dBFS RMS，連播時另加兩段靜音。</dd></div>
    </dl></section>"""

def audio(key,version,title):
    wav=fname(key,version)
    data=base64.b64encode(wav.read_bytes()).decode()
    return f'<audio controls preload="none" aria-label="{title}" src="data:audio/wav;base64,{data}"></audio>'

def section(i):
    name=order[i]
    hz,title,desc,time=descs[i]
    clips=''.join(f'<div><strong>{label}</strong>{audio(name,mode,title+" "+label)}</div>' for mode,label in zip(NAMES,labels))
    return f"""<section id="clip-{i+1}">
    <div class="title"><span>0{i+1}</span><h2>{title}　<em>{hz}</em></h2><small>5-{SOURCES[name][0]}-A-13.wav　{time}</small></div>
    <p>{desc}</p>
    <div class="times"><span>0 s　參考音</span><span>3.5 s　加法合成</span><span>7 s　減法合成</span></div>
    {audio(name,'Compare',title+' 三版連播')}
    <details {'open' if i==0 else ''}><summary>分開聽每個版本</summary><div class="tracks">{clips}</div></details>
    {frame_example(name)}
    </section>"""

def measurement(i):
    key=order[i]
    a,b=[float(metrics[key,method]['mean_LSD_dB']) for method in NAMES[1:]]
    return f'<tr><td>{descs[i][1]}</td><td>{a:.2f}</td><td>{b:.2f}</td></tr>'

style="""
*{box-sizing:border-box}
body{color:#16304b;background:#f4f7fa;margin:0;font:17px/1.7 "Microsoft JhengHei","PingFang TC",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:960px;margin:0 auto;padding:34px 24px 64px}
header{padding:6px 4px 17px}h1,h2,h3,p{margin:0}h1{font-size:clamp(28px,5vw,40px);line-height:1.4;letter-spacing:-.02em;margin:12px 0}
header p,section p{color:#4b6175}header b{color:#1454af;letter-spacing:.11em;font-size:14px;border-left:5px solid #eaad47;padding-left:12px}
section{background:#fff;border:1px solid #dce4ee;padding:23px 28px 16px;margin:12px 0 19px;border-radius:14px;break-inside:avoid}
.title{display:flex;align-items:center;gap:15px;flex-wrap:wrap;margin-bottom:5px}.title span{font-size:16px;font-weight:bold;color:#2752b0}
h2{font-size:25px;line-height:1.4}em{color:#516981;font-size:19px;font-style:normal}
small{font-size:14px;letter-spacing:.01em;color:#506276;margin-left:auto}
.times,.tracks{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5%;margin:19px 0 3px}
.times span{color:#34516d;border-top:4px solid #72899e;font-size:15px;padding-top:5px;font-weight:bold}
.times span:nth-child(2){border-color:#2a61bb;color:#2156ac}.times span:nth-child(3){border-color:#078575;color:#007568}
audio{display:block;width:100%;height:43px;margin:8px 0 10px}
details{padding:9px 0 2px}summary{font-weight:bold;color:#2356a3;cursor:pointer;font-size:16px}
.tracks{gap:16px;margin-top:12px;font-size:15px}.tracks>div{min-width:0}
.tracks audio{height:39px}.tracks>div:nth-child(2){color:#2156ac}.tracks>div:last-child{color:#007568}
footer{padding:0 5px;font-size:15px;color:#4b6175}footer p{margin-top:10px}a{color:#214f9e}
table{width:100%;border-collapse:collapse;margin:15px 0}td,th{border-bottom:1px solid #cedae7;text-align:right;padding:7px}td:first-child,th:first-child{text-align:left}
@media(max-width:720px){main{padding:18px 12px}section{padding:17px 13px 12px}.title{gap:7px}small{width:100%;font-size:13px}h2{font-size:22px}body{font-size:16px}.tracks{display:block}.times span{font-size:12px;white-space:nowrap}.times{gap:3%}em{font-size:16px}}
html{scroll-padding-top:12px}
.intro{display:flex;align-items:center;gap:9px 24px;flex-wrap:wrap;font-size:15px;margin-top:16px;border-top:1px solid #cedae7;padding-top:12px}
.intro a,.parameters .title a{margin-left:auto;font-size:15px;font-weight:700;text-underline-offset:4px}
.intro strong:first-child,.plus h3{color:#2156ac}
.intro strong:nth-child(2),.minus h3{color:#007568}
.example{border-top:1px solid #e6edf4;margin-top:6px;font-size:15px}
.example summary{color:#435f74}.example a{text-underline-offset:3px}
.peaks{display:grid;grid-template-columns:repeat(3,1fr);margin:14px 0 10px;gap:9px}
.peaks>div{background:#f2f6fa;text-align:center;padding:10px 3px;color:#456078;border-radius:6px}
.peaks strong{display:block;font-size:17px;color:#16304b}
.parameters h3,.example h3{margin:20px 0 5px;font-size:18px}
h3 span{font-size:14px;color:#536980;font-weight:500}
.methods{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin:22px 0}
.methods>div{border-top:3px solid #2a61bb;min-width:0}.methods .minus{border-color:#078575}
.methods h3{margin-top:10px;font-size:19px}.methods p,.shared,.methods dl,.explain{font-size:15px}
dl{margin:10px 0}dd,dt{margin:0}
dl>div{display:grid;grid-template-columns:7.3em minmax(0,1fr);padding:9px 0;gap:9px;border-top:1px solid #e0e7ee}
dt{font-weight:700;color:#354f68}
.coeffs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));column-gap:20px;font-size:14px}
.coeffs>div{display:flex;justify-content:space-between;align-items:baseline;gap:4px;padding:6px 0}
.coeffs dd{font-family:Consolas,monospace}
.equation{display:flex;align-items:baseline;gap:4px 25px;flex-wrap:wrap;background:#eef7f5;color:#075d54;padding:10px 16px;margin:15px 0 9px}
.equation span{font-family:Cambria,Georgia,serif;font-size:19px}
sup,sub{line-height:0}.parameters{break-inside:auto}
@media(max-width:800px){.intro{display:grid;gap:6px}.intro a{margin:0}.methods{grid-template-columns:1fr;gap:15px}.coeffs{grid-template-columns:repeat(2,minmax(0,1fr))}.peaks{gap:4px}.peaks strong{font-size:14px}.peaks>div{font-size:13px}.equation span{font-size:16px}.parameters dl>div{grid-template-columns:6.1em minmax(0,1fr)}}
@media(max-width:370px){.coeffs{grid-template-columns:1fr}.peaks{grid-template-columns:1fr}.peaks strong{display:inline;margin-left:10px}.parameters dl>div{display:block}.parameters dd{margin-top:3px}.times span{font-size:11px}}
"""
page=f"""<!doctype html><html lang="zh-Hant-TW"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>蟋蟀鳴聲即時合成｜ASAS</title>
<style>{style}\n{embed_file('studio.css')}</style></head><body><main>
<header id="top"><div class="jumplinks"><b>ASAS　/　聲音分析與合成</b><a href="#fixed">預設對照</a><a href="#parameters">合成參數</a></div>
<h1>蟋蟀鳴聲即時合成</h1>
<p>請先調低音量。按下播放後拖曳滑桿，會自動切換到對應的合成聲，並從同一時間點繼續播放。</p></header>
{embed_file('studio.html')}
<noscript>即時合成需要 JavaScript。你仍可展開下方的預設試聽，或下載 HTML 後用瀏覽器開啟。</noscript>
<details class="archive" id="fixed"><summary>預設試聽與對照　K = {K}，P = {ORDER}</summary>
<p>以下保留原始 Python 合成版本，固定使用每框最多 {K} 條正弦波與 {ORDER} 階 LPC。連播依序為參考音、加法、減法，各 3 秒，中間停半秒。上方的參數調整不會改動這些固定範例。</p>
{''.join(section(i) for i in range(4))}
</details>
{settings()}
<footer><details><summary>預設版本的對數頻譜距離（LSD）與量測參數</summary>
<p>第 1、2、4 組參考音經降噪，第 3 組保留環境聲。兩種 5 kHz 版本的參考資料來自同一段錄音。</p>
<table><thead><tr><th>對數頻譜距離（dB）</th><th>加法</th><th>減法</th></tr></thead><tbody>{''.join(measurement(i) for i in range(4))}</tbody></table>
<p>各版只與同組參考音比較。量測使用未補零的完整音框，保留去平均後 RMS 距參考音最強框 30 dB 以內的音框。以參考音在 80 Hz–10 kHz 內所有音框的最大格點功率為基準，兩版共用 −70 dB 下限。逐框計算各格點功率 dB 差的均方根，再跨框平均。數值越低，兩者的頻譜越接近，聽感仍需另行比較。</p></details>
<p>試聽來源為 <a href="https://github.com/karolpiczak/ESC-50/blob/master/LICENSE">ESC-50</a> 的非商業課堂研究片段。RSilveira_88 的 <a href="https://freesound.org/people/RSilveira_88/sounds/216216/">Crickets_01</a> 與 <a href="https://freesound.org/people/RSilveira_88/sounds/216213/">Crickets_04</a>（<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>），以及 Sclolex 的 <a href="https://freesound.org/people/Sclolex/sounds/210540/">crickets.wav</a>（CC0）。本頁提供裁切、調整音量及重新合成的版本。</p>
</footer></main>
{''.join(excitation(i,k) for i,k in enumerate(order))}
<script>
document.addEventListener("play",function(e){{
  if (e.target.tagName==="AUDIO") document.querySelectorAll("audio").forEach(function(player){{
    if (player!==e.target && !player.paused) player.pause();
  }});
}},true);
document.querySelector('a[href="#fixed"]').onclick=()=>document.getElementById('fixed').open=true;
function createEngine(){{
'use strict';
{engine}
return processor();
}}
{embed_file('studio.js')}
</script></body></html>"""
(BASE/'ASAS_cricket_listening.html').write_text(page,encoding='utf-8')

