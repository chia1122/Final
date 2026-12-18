"""Build the offline Traditional Chinese report for the original 40 + 40 recordings."""
from pathlib import Path
from base64 import b64encode
import csv
import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"

def rows(fn):
    with (OUT/fn).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def data(fn, mime):
    return "data:"+mime+";base64,"+b64encode((OUT/fn).read_bytes()).decode("ascii")

def image(fn,alt):
    return '<figure><img width="3200" height="1800" src="'+data(fn,"image/png")+'" alt="'+alt+'"></figure>'

def arr(rs,k):
    return np.array([float(r[k]) for r in rs])

files=rows("per_file.csv")
crow=rows("crow_control.csv")
by_name={r["file"]:r for r in files}
models=[("fixed2","固定 600、1,200 Hz"), ("harm2","追蹤 H1、H2"), ("harm5","追蹤 H1 至 H5"),
        ("free2","每框選 2 個強峰"), ("free5","每框選 5 個強峰"), ("free10","每框選 10 個強峰")]
audio_labels={"original":"原音", **dict(models)}

def examples(fn,folder,keys):
    s='<div class="sounds">'
    for key in keys:
        ratio="基準" if key=="original" else format(float(by_name[fn]["fit_"+key]),".1%")
        src=data(folder+"/"+key+".wav","audio/wav")
        label=audio_labels[key]
        s+=f'<div class="clip"><div>{label} <b>{ratio}</b></div><audio controls preload="none" aria-label="{fn} {label}" src="{src}"></audio></div>'
    return s+"</div>"

def reconstruction_table():
    body=""
    for k,label in models:
        col="fit_"+k
        vals=arr(files,col)
        a,b,c=np.percentile(vals,[25,50,75])
        control=format(np.median(arr(crow,col)),".1%") if col in crow[0] else "—"
        cls=' class="selected"' if k=="free5" else ""
        body+=f'<tr{cls}><td>{label}</td><td>{b:.1%}</td><td>{a:.1%}–{c:.1%}</td><td>{sum(vals>=.90)} / 40</td><td>{control}</td></tr>'
    return body

def pitch_table():
    rows_by_setting={}
    for row in rows("sensitivity.csv"):
        key=tuple(row[k] for k in ("min_corr","dB","gap","pick","min_Hz","max_Hz"))
        rows_by_setting.setdefault(key,[]).append(row)
    body=""
    for text,group in zip(("主設定","相關門檻 0.60","相關門檻 0.80","分段 −15 dB","分段 −25 dB","合併間隔 0.10 秒",
            "合併間隔 0.30 秒","挑峰比例 0.95","搜尋 100–1,500 Hz"),rows_by_setting.values()):
        paired=[r for r in group if int(r["first_n"])>=10 and int(r["last_n"])>=10]
        last=arr(paired,"last_Hz")
        stable=(arr(paired,"last_IQR_Hz")<arr(paired,"first_IQR_Hz")).sum()
        near=((last>=540)&(last<=660)).sum()
        body+=f'<tr><td>{text}</td><td>{np.median(last):.1f} Hz</td><td>{near} / {len(last)}</td><td>{stable} / {len(last)}</td><td>{np.nanmedian(arr(group,"H12_share")):.1%}</td></tr>'
    return body


def verify():
    # The narrative and examples below are specific to the supplied cohort.
    assert len(files)==len(crow)==40
    assert sum(arr(files,"active"))==7110 and sum(arr(files,"good_n"))==4819
    assert np.isclose(np.median(arr(files,"M90")),4.5)
    assert np.isclose(np.median(arr(files,"fit_free5")),.85675616)
    assert np.isclose(np.median(arr(crow,"fit_free5")),.56352770)
    assert np.isclose(np.nanmedian(arr(files,"last_Hz")),724.5357)
    assert np.isclose(np.median(arr(files,"H12_share")),.85264339)


template="""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>公雞啼聲的諧波與加法重建實驗｜ASAS</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#192d4f;background:#fff;font-family:system-ui,"Microsoft JhengHei",sans-serif;font-size:17px;line-height:1.78}
main{max-width:1100px;margin:0 auto;padding:32px 5vw 55px}header{border-top:6px solid #192d5a;padding-top:20px;border-bottom:1px solid #d3dfea;padding-bottom:18px}
.label{font-weight:700;color:#1354b6;letter-spacing:.08em;font-size:14px}h1,h2,h3,p,figure{margin:0}h1{font-size:clamp(29px,4.4vw,45px);line-height:1.33;letter-spacing:-.024em;margin:13px 0}
header p{font-size:19px}nav{display:flex;flex-wrap:wrap;gap:8px 23px;margin-top:16px;font-size:15px}
a,summary{color:#1051ae;text-underline-offset:4px}section{margin-top:42px}h2{font-size:clamp(23px,3vw,30px);line-height:1.42;margin:12px 0 17px}
h3{font-size:20px;margin:24px 0 6px}p{margin:9px 0}strong{color:#114d9f}figure{margin:24px 0 16px;border:1px solid #dce5f1}img{display:block;width:100%;height:auto}
.sub,small,footer{font-size:15px;color:#52637a}.take{padding:12px 20px;background:#f2f7ff;border-left:4px solid #1555bd;margin:20px 0}.take b{color:#12499a}
.scroll{overflow-x:auto;margin:16px 0 6px}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:16px;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:10px 14px;border-bottom:1px solid #dfe7ef}th:first-child,td:first-child{text-align:left}th{background:#1a315a;color:white;font-weight:500}
.selected{background:#e8f2ff;color:#104eac;font-weight:700}tr:hover td{background:#f4f8ff}.sounds{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,255px),1fr));gap:14px 22px;margin:15px 0 20px}
.clip{border-top:2px solid #dce5f1;padding-top:9px;min-width:0}.clip div{font-size:15px;font-weight:600;display:flex;justify-content:space-between;align-items:center}.clip b{color:#1354b6;font-size:17px}
audio{display:block;width:100%;height:42px;margin:7px 0}details{border-block:1px solid #dfe7ef;padding:14px 0;margin-top:19px}summary{font-weight:700;cursor:pointer}
ol,ul{padding-left:1.5em}li{margin:10px 0}footer{margin-top:38px;padding-top:18px;border-top:1px solid #d3dfea;overflow-wrap:anywhere}
@media(max-width:640px){main{padding:20px 5vw 40px}body{font-size:16px}header p{font-size:17px}th,td{padding:8px 10px}figure{margin-inline:-4vw}}
@media print{main{padding:0}body{font-size:11pt}nav,.sounds,audio{display:none}figure,table,.take{break-inside:avoid}h2,h3{break-after:avoid}}
</style></head>
<body><main>
<header><div class="label">ASAS　/　ESC-50　　公雞 40 段・烏鴉 40 段</div>
<h1>重建公雞啼聲，需要追蹤幾個頻率？</h1>
<p>每框選 5 個強峰合成，公雞的整段波形解釋率中位數達 <strong>85.7%</strong>，烏鴉為 56.4%。在公雞錄音中，M90 越小，這種重建方法的誤差通常越低。直接固定在 600 和 1,200 Hz，公雞的中位數僅 0.7%。</p>
<nav><a href="#f0">基頻與穩定度</a><a href="#pair">諧波對照</a><a href="#fit">加法重建</a><a href="#listen">試聽</a><a href="#methods">方法與限制</a></nav></header>
<section id="f0"><div class="label">01　/　文獻對照</div><h2>啼聲後半段的基頻會穩定在 600 Hz 嗎？</h2>
<p><a href="https://doi.org/10.1098/rsos.171286">Muyshondt 等人（2017）</a>記錄一隻公雞多次啼叫。第 3.2 節與圖 5 描述的啼聲週期，後半段基頻約 600 Hz，第一、第二諧波最突出。本次用 ESC-50 錄音檢查這些現象在不同錄音中有多常見，未測量絕對聲壓。</p>
<p>40 段公雞錄音中，有 26 段在最後 2.5 秒完全沒有通過音量門檻的音框。因此，每檔先找能量最高的發聲區間，再依時間分成前、後半。前後半各有至少 10 個高週期性音框的共有 39 段。</p>
<div class="scroll"><table><thead><tr><th>對照項目</th><th>本批錄音</th><th>解讀</th></tr></thead><tbody>
<tr><td>後半段基頻中位數</td><td>724.5 Hz</td><td>跨檔中間 50% 為 636.6–797.8 Hz</td></tr>
<tr><td>後半段接近 600 Hz</td><td>11 / 39</td><td>本次將「接近」定為 540–660 Hz</td></tr>
<tr><td>後半段基頻四分位距縮小</td><td>21 / 39</td><td>檔內四分位距的中位數由 60.1 降至 39.1 Hz</td></tr>
<tr><td>同時接近 600 Hz 且四分位距縮小</td><td>6 / 39</td><td>同時符合兩項條件的錄音占少數</td></tr>
</tbody></table></div>
<p class="sub">基頻由短時自相關估計。四分位距（IQR）表示中間 50% 估計值的跨度，縮小代表相對較集中。區間切分與 ±10% 範圍都是本實驗設定。換用 ±5% 時有 6 段符合，±15% 時有 14 段符合。</p>
<details><summary>變更基頻搜尋與分段條件後，結論是否相同？</summary>
<p>每次只變動一項設定。各設定下，後半段基頻中位數介於 721.6–738.1 Hz。四分位距縮小的檔數較受演算法影響，無法推論公雞啼聲後半段普遍較穩定。</p>
<div class="scroll"><table><thead><tr><th>設定</th><th>後半基頻</th><th>接近 600 Hz</th><th>IQR 縮小</th><th>H1 + H2 占比</th></tr></thead><tbody>@@SENS@@</tbody></table></div>
<p class="sub">前 3 欄結果使用可配對的錄音。末欄用各檔全部通過週期性門檻的音框計算，與前後半的切分無關。</p></details></section>
<section id="pair"><div class="label">02　/　頻譜對照</div><h2>基頻相近，能量也可能落在不同諧波</h2>
<p>基頻記為 H1，第二、第三諧波的頻率分別為基頻的 2 倍與 3 倍。在 7,110 個有效音框中，4,819 個通過週期性門檻（67.8%）。只看這些框，H1 與 H2 附近的能量占比中位數為 <strong>85.3%</strong>，12 / 40 檔達到 90%。若對所有有效框都套用估計基頻，中位數降至 <strong>58.8%</strong>，其中包含基頻不明確的音框。</p>
<p>在 18 / 40 檔中，超過一半的高週期性音框，其兩個最強峰分別落在 H1、H2 附近。兩個頻帶合計能量高，也可能是其中一條特別強。</p>
@@SPEC@@
<p class="sub">兩段為事後挑選的示例。當最強峰頻率除以估計基頻後，與整數階次的差距不超過 0.1，便計入該諧波。圖中的占比限主要發聲區間後半段，與下方完整 5 秒的重建分數分開計算。</p>
<h3>對照 A　／　第二諧波突出</h3><p class="sub">4-164021-A-1.wav　·　主要區間 1.46–4.40 秒，後半段從 2.93 秒開始。下方百分比為該檔的整段波形解釋率。</p>@@A@@
<h3>對照 B　／　第三諧波突出</h3><p class="sub">2-81270-A-1.wav　·　主要區間 1.94–4.11 秒，後半段從 3.02 秒開始。試聽只留 H1、H2 時，原本突出的高音還剩多少。</p>@@B@@
</section>
<section id="fit"><div class="label">03　/　逐框加法合成</div><h2>M90 能否預測重建效果？</h2>
<p>原報告中，公雞逐檔 M90 的第 20、21 個值分別為 4 和 5，因此中位數是 4.5。依原本規則，每框取最強的 2、4、5 個峰頻帶，能量覆蓋率的中位數依序為 77.4%、90.1%、91.5%。每個頻帶包含多個頻格，一個正弦波未必能還原整個頻帶。</p>
<p>為了直接驗證，我們將各版本合成為波形，逐樣本與原音比較。<strong>波形解釋率 = 1 − Σ(原音 − 重建音)² / Σ原音²</strong>。100% 表示波形完全相同，0% 與輸出靜音的平方誤差相同。逐檔計算完整 5 秒，再取中位數。此數值不代表辨識率或聽感相似度。</p>
<div class="scroll"><table><thead><tr><th>每框採用的頻率</th><th>公雞中位數</th><th>公雞 Q1–Q3</th><th>公雞達 90%</th><th>烏鴉中位數</th></tr></thead>
<tbody>@@FIT@@</tbody></table></div><p class="sub">烏鴉僅比較不限制諧波階次的版本。所有版本都逐框估計振幅與相位。自由選峰可獨立調整每個頻率，參數量與固定或諧波模型不同。</p>
@@RESULT@@
<p>公雞 40 段從 2 峰增加到 5 峰時，全部錄音的波形解釋率都提高，逐檔增幅中位數為 8.4 個百分點。從 5 峰增加到 10 峰再提高 2.8 個百分點。由此可把 5 峰當作優先試聽的版本，仍有 27 檔未達 90%。</p>
<p>把同一來源的多段錄音先取中位數，再按來源等權計算，5 峰的結果為公雞 86.0%（33 個來源）、烏鴉 56.9%（28 個來源）。公雞的 M90 與 5 峰分數的 Spearman 等級相關由 −0.91 變為 −0.89。每個來源可能包含多隻動物。</p>
<details><summary>為什麼不能把公雞的相關性直接套用到烏鴉？</summary>
<p>烏鴉的逐檔 M90 與整段 5 峰波形解釋率幾乎無關（ρ = 0.01）。例如 M90 同為 5 的 2-109231-A-9 和 3-117293-A-9，分數各為 16.0% 與 83.4%。</p>
<p>整段平方誤差受強音影響較大，涵蓋所有頻率。改用與 M90 相同的有效音框、Hann 窗和 80 Hz–10 kHz，逐框計算 1 減去殘差功率與原音功率之比，再取檔內中位數，公雞與烏鴉的分數分別是 83.9% 與 57.5%，ρ 分別為 −0.93 與 −0.79。這次同時改變頻帶與彙整方式，無法單獨歸因於其中一項。</p></details>
</section>
<section id="listen"><div class="label">04　/　簡報開場原音</div><h2>同一段公雞啼聲，聽聽六種重建方式</h2>
<p>5-194930-A-1.wav 的 M90 為 4。主要發聲區間約 0.79–2.33 秒，前半與後半的基頻中位數約 638、539 Hz。建議先比較原音、固定雙頻與追蹤 H1、H2，再聽自由選峰的 2、5、10 峰版本。</p>
@@DEMO@@
<p class="sub">每組版本共用同一增益以避免削波，保留版本間音量差。播放前請先調低音量。百分比為該檔完整波形的分數。這是具名示範，未做等響度盲聽。</p></section>
<section id="methods"><div class="label">05　/　重現與解讀</div><h2>實驗方法與限制</h2><ol>
<li><b>資料。</b>沿用專案的 ESC-50 公雞和烏鴉各 40 段單聲道 WAV，每段 5 秒、44.1 kHz。全部 80 檔的有效框數和 M90 均與原始統計表一致。無重複加入精選副本。</li>
<li><b>分框與頻帶。</b>每框 2,048 點，每 512 點移動一次。保留去平均後 RMS 距檔內峰值 30 dB 以內的框，乘對稱 Hann 窗後分析 80 Hz–10 kHz。局部峰依功率排序，選峰時取左右各 2 格並去重，累計達 90% 即得 M90。各檔先取框間中位數，再跨檔取中位數。</li>
<li><b>基頻估計。</b>以未加窗去平均音框搜尋 150–1,000 Hz 的正規化自相關局部峰，挑選達最高峰 90% 的最短延遲並作拋物線內插。相關值至少 0.70 才納入高週期性分析。八度誤判、其他聲源或背景聲都可能影響估計。H1、H2 以各自最近頻格及左右各 2 格的功率計算，分母為分析頻帶內總功率。判斷兩大峰是否分別命中 H1、H2 時也採此範圍。</li>
<li><b>發聲區間。</b>以 −20 dB 另選較強框，合併間隔不超過 0.20 秒的片段，選取總框能量最大的一段。依首框起點、末框終點取時間中點，僅統計段內符合音量與週期性門檻的框。2-96460-A-1.wav 前、後半分別只有 7、6 框，排除於配對分析，保留於合成。自動分段未經人工啼聲邊界標註。</li>
<li><b>波形重建。</b>使用所有有效框。諧波版在週期較弱的框也採用當框候選基頻。自由選峰版對峰值的對數功率做三點拋物線內插。各版皆以 Hann 加權最小平方法估計正弦與餘弦係數，經 Hann 窗重疊相加與窗和正規化，非有效框輸出為零。每框重新估參數，沒有跨框連續軌跡約束。評分在輸出 WAV 調整增益之前進行。</li>
<li><b>研究範圍。</b>這是同一批錄音上的擬合檢查。自由選峰沿用 M90 的找峰方式，兩者共享分析資訊。尚未以獨立錄音測試、控制參數成本比較減法合成，或進行盲聽。因此結果支持公雞優先試做少數強峰加法合成，無法判定哪種合成方式聽起來更自然。</li>
</ol>
<div class="take"><b>簡報可用結論</b><br>在 40 段公雞錄音中，M90 越小，每框用 5 個強峰進行加法重建的誤差通常越低。即使兩段啼聲的基頻都接近 600 Hz，主導能量的諧波仍可能不同，因此合成時值得隨時間選取強峰。</div></section>
<footer>文獻依據　Muyshondt, Claes, Aerts &amp; Dirckx (2017). <a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC5717687/">Sound attenuation in the ear of domestic chickens (Gallus gallus domesticus) as a result of beak opening</a>. <i>Royal Society Open Science</i>, 4, 171286, §3.2, Fig. 5.<br>
資料來源　Piczak (2015), <a href="https://github.com/karolpiczak/ESC-50">ESC-50</a>。試聽取自專案的 5-194930-A-1、4-164021-A-1 與 2-81270-A-1。原始錄音與重建音以課堂研究示範為用途。<br>檔內所列的門檻、合成方法與統計數字均為本次專案設定與量測。</footer>
</main></body></html>"""

if __name__=="__main__":
    verify()
    for k,v in {
        "SENS":pitch_table(), "FIT":reconstruction_table(),
        "A":examples("4-164021-A-1.wav","audio_H2",["original","harm2","free5"]),
        "B":examples("2-81270-A-1.wav","audio_H3",["original","harm2","free5"]),
        "DEMO":examples("5-194930-A-1.wav","audio",list(audio_labels)),
        "SPEC":image("ASAS_rooster_harmonics.png","兩段基頻相近的公雞，前兩條諧波能量占比為 94.9% 與 21.6%。"),
        "RESULT":image("ASAS_rooster_fit.png","M90 與公雞 5 峰重建呈負相關，各模型按類別的中位數見表。")
    }.items():
        template=template.replace("@@"+k+"@@",v)
    assert "@@" not in template and template.count("<audio")==13
    (HERE/"ASAS_rooster_experiment.html").write_text(template,encoding="utf-8")
