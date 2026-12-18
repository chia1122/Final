"""Build a self-contained, offline Traditional Chinese research report."""
from pathlib import Path
import argparse, base64
from envelope import BASE, OUT, read_csv
import numpy as np

def uri(path):
    kind = "audio/wav" if path.suffix=='.wav' else "image/png"
    return "data:"+kind+";base64,"+base64.b64encode(path.read_bytes()).decode('ascii')

def table(headers,records):
    hdr=''.join('<th>'+v+'</th>' for v in headers)
    body=''.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in r)+'</tr>' for r in records)
    return f'<div class="scroll"><table><thead><tr>{hdr}</tr></thead><tbody>{body}</tbody></table></div>'

def players(items):
    return '<div class="listen">'+''.join(f'<section><strong>{k}</strong><small>{d}</small><audio controls preload="none" aria-label="{k}" src="{uri(p)}"></audio></section>' for k,d,p in items)+'</div>'

def num(r,key):
    return f'{float(r[key]):.2f}' if r[key] else '—'

def build(root):
    rows=read_csv(OUT/'files.csv')
    pos=[r for r in rows if int(r['pulses'])]
    s=read_csv(OUT/'summary.csv')
    assert len(pos)==18 and s[0]['any_multi']=='16' and s[0]['sources']=='10'
    assert round(float(s[0]['period_ms']),2)==10.98 and round(float(s[0]['multi_of_active'])*100,1)==41.2
    assert [float(x['m90']) for x in read_csv(OUT/'controls.csv')]==[2,42,2]
    assert [int(x['pulses']) for x in read_csv(OUT/'listening.csv')]==[96,0]
    assert [int(x['pulses']) for x in pos][:2]==[97,90]
    ex=root/'ASAS_Final_Project_SoundFile'/'frog'/'1-15689-A-4.wav'
    demos=players([('原音','1-15689-A-4　／　5 秒',ex),('A　短窗包絡','3.99 ms　／　96 個規律峰',OUT/'demo_176.wav'),
                   ('B　長窗包絡','46.44 ms　／　0 個規律峰',OUT/'demo_2048.wav')])
    controls=players([('持續雙音','相同載波，頭尾淡入淡出',OUT/'continuous.wav'),('脈衝雙音','36 次脈衝，設定週期 22 ms',OUT/'pulsed.wav'),
                      ('平滑後的雙音','平滑脈衝包絡後再合成',OUT/'smoothed.wav')])
    window=[]
    for n in (2048,1024,512,176):
        rates=[np.median([float(r[k+str(n)]) for r in pos]) for k in ('multi_of_active_','multi_of_hit_')]
        window.append([f'{n:,} 點',f'{n/44.1:.2f} ms',*(f'{v:.1%}' for v in rates)])
    windows=table(['計數範圍','長度','占所有有效框','占至少有一峰的框'],window)
    labels=['主設定','RMS 約 2 ms','RMS 約 6 ms','自相關 ≥ 0.30','自相關 ≥ 0.50','峰值下限 −15 dB','峰值下限 −25 dB','間距容差 ±15%','間距容差 ±25%','至少 5 峰','至少 8 峰']
    sens=table(['單項變更','通過檔數','來源數','曾同框多峰','峰距（ms）','多峰框占比'],[
        [k,r['accepted'],r['sources'],r['any_multi'],num(r,'period_ms'),f"{float(r['multi_of_active']):.1%}"] for k,r in zip(labels,s)])
    full=table(['檔名','自相關','峰列數','峰距（ms）','半高寬（ms）','多峰框／有效框','M90','原票向'],[
        [r['file'][:-4],num(r,'acf_r'),r['runs'],num(r,'period_ms'),num(r,'fwhm_ms'),
         r['multi_2048']+' / '+r['active_frames'] if int(r['runs']) else '—',
         f"{float(r['m90']):g}",'加法' if r['vote']=='Additive' else '減法'] for r in rows])
    doc = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>蛙鳴的時間包絡與合成實驗｜ASAS</title>
<style>
:root{--ink:#112f42;--dim:#445e70;--accent:#006f65;--line:#d6e3e4;--bg:#f2f7f6}
*{box-sizing:border-box}body{margin:0;border-top:7px solid var(--accent);background:white;color:var(--ink);font:17px/1.82 "Segoe UI","Microsoft JhengHei",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:break-word}
main{max-width:1130px;margin:auto;padding:44px 5% 66px}header{margin-bottom:24px}h1,h2,h3,summary{line-height:1.4;text-wrap:balance}h1{font-size:clamp(29px,4.4vw,48px);letter-spacing:-.02em;margin:16px 0 18px}h2{font-size:clamp(23px,3.2vw,31px);margin:42px 0 10px;border-top:1px solid var(--line);padding-top:28px}h3{font-size:21px;margin:28px 0 8px}p{margin:10px 0 16px}strong,a,.kicker{color:var(--accent)}a{text-underline-offset:.17em}
.kicker{letter-spacing:.09em;font-weight:700;font-size:14px}.lead{font-size:20px}figure{margin:26px 0 16px}img{width:100%;height:auto;display:block;border:1px solid var(--line)}small,figcaption,.note,footer{font-size:15px;color:var(--dim)}figcaption{margin:8px 0}small{display:block;margin:4px 0 12px}.listen{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:20px 0}section{padding:14px 12px;border-top:3px solid var(--accent);background:var(--bg)}audio{display:block;width:100%;height:42px}
.scroll{max-width:100%;overflow-x:auto;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:16px;white-space:nowrap}th,td{text-align:right;padding:8px 13px;border-bottom:1px solid var(--line)}tr:nth-child(even){background:#f6f9f9}th{color:white;background:#174356;font-weight:600}td:first-child,th:first-child{text-align:left}blockquote{margin:20px 0;padding:15px 25px;border-left:4px solid var(--accent);background:var(--bg);font-size:18px}summary{cursor:pointer;color:var(--accent);font-weight:700;padding:14px 0}details{border-top:1px solid var(--line);margin-top:14px}li{margin:8px 0}ol{padding-left:1.55em}footer{margin-top:32px;border-top:1px solid var(--line);padding-top:15px}
@media(max-width:760px){.listen{grid-template-columns:1fr;gap:8px}body{font-size:16px}.lead{font-size:18px}main{padding-top:24px}section{padding:10px}table{font-size:14px}td,th{padding:6px 9px}}
@media print{body{font-size:10pt}main{padding:0}h1{font-size:22pt}h2{font-size:16pt;break-after:avoid}figure,section,tr,blockquote{break-inside:avoid}th{color:var(--ink);background:#eee}table,small,figcaption{font-size:9pt}audio{display:none}.scroll{overflow:visible}.listen{display:none}td,th{padding:3px 5px}}
</style></head><body><main>
<header><div class="kicker">ASAS　／　青蛙類別補充實驗　 ·　 ESC-50　 ·　 40 段錄音</div>
<h1>46.44 ms 的分析窗會把蛙鳴的脈衝合在一起嗎？</h1>
<p class="lead"><strong>會，尤其是峰距約 10 到 15 ms 的片段。</strong>在 40 段蛙鳴中，有 18 段通過規律性篩選，其中 16 段出現過同一個音框包含多個峰的情況。建議保留原窗分析頻譜，另用約 4 ms 短窗追蹤振幅。</p></header>"""
    doc += f"""<figure><img alt="上方合成對照的陰影內有兩個峰，下方實錄有四個峰。藍線長窗的起伏比綠線短窗小。" src="{uri(OUT/'frog_envelope.png')}"><figcaption>圖 1　兩圖都顯示 160 ms。橘點是落在原始音框內的短窗包絡峰。實錄第 379 框的四個峰分別在約 4.3985、4.4095、4.4210 和 4.4319 秒。</figcaption></figure>
<h2>先聽同一段蛙鳴的節奏</h2>
<p>請先調低音量，再比較 A 和 B 的三次鳴叫，尤其是第 4.2 至 4.5 秒的快速起伏。兩版都使用單一 2,131.8 Hz 正弦波，這是原音有效框累積功率最高的 FFT 格點。兩版的包絡步距同為 0.50 ms，全檔 RMS 都調到與原音相同。</p>
{demos}
<p class="note">原音有 97 個峰屬於規律峰列。對兩版合成聲重跑相同偵測器，A 仍量到 10.98 ms 的峰距，B 沒有峰通過篩選。這是一次控制載波的示範，不能取代合成品質盲聽。原音直接取自 ESC-50，來源與署名見文末。</p>
<h2>40 段實錄中，哪些能量到規律節奏？</h2>
<p>40 個 5 秒原檔來自 21 個錄音來源。先看整段振幅變化的自相關，有 20 段超過或達到 0.40。再要求局部至少連續 6 個清楚的峰，剩下 <strong>18 段，來自 10 個來源</strong>。其餘 22 段可能受背景聲、重疊、間歇發聲或節奏變動影響，現有結果無法判斷原因。</p>
<p>先在各檔內取中位數，這 18 段的峰距中位數為 <strong>10.98 ms</strong>，四分位區間 10.48–14.47 ms，半高寬中位數為 6.32 ms。若先取同來源內的中位數，再讓 10 個來源等權，峰距為 12.60 ms。三段較慢的錄音只各有一列 6 峰，估計依據較少。</p>
<figure><img alt="18 段通過篩選錄音的逐檔峰距與多峰框占比" src="{uri(OUT/'frog_intervals.png')}"><figcaption>圖 2　14 段的峰距短於 22 ms。圖中虛線取自一種灰樹蛙的合成刺激。18 段實錄的物種與發聲狀態皆未確認。</figcaption></figure>
<h3>41.2% 和 84.0% 的分母不同</h3>
<p>先用短窗標出峰的位置，再以原分析的有效框中心計數。同一列的兩個以上峰落在範圍內，才算「多峰框」。以下各欄先逐檔求百分比，再取 18 檔中位數。較短的計數範圍沿用同一批中心，沒有重算 M90 或 LPC。</p>
{windows}
<p class="note">18 檔共有 5,932 個有效框，其中 2,370 框含至少一峰，1,951 框含同列多峰。直接合併所有框的比例為 32.9% 和 82.3%，有效框多的檔案權重較高。計數按時間範圍，沒有以 Hann 權重判定每個峰對頻譜的貢獻。縮短範圍本身就會減少峰數，短窗是否保留較多起伏另由下面的合成對照檢查。</p>
<h2>用已知的 22 ms 週期驗證量測</h2>
<p>Kuczynski 等人（2010）在科氏灰樹蛙（<i>Hyla chrysoscelis</i>）實驗一使用 36 個脈衝。每個脈衝由 1,300 Hz（−9 dB）與 2,600 Hz（0 dB）兩條鎖相正弦波合成，4 ms 上升、7 ms 下降，接著空 11 ms。這裡依參數近似合成，連續相位，曲線形狀參數自訂。第三段先對脈衝振幅平方做 46.44 ms 移動平均再開根號，接著乘回相同的兩條載波。三段整體 RMS 一致。</p>
{controls}
<p>偵測器找回 <strong>36／36 個脈衝</strong>，峰距中位數 21.95 ms，半高寬 6.24 ms。文獻的 11 ms 包含上升和下降全程。半高寬只量包絡超過峰高一半的區間，兩者不能直接比較。</p>
<p>固定 0.50 ms 步距，取脈衝雙音 0.160–0.820 秒的 RMS 序列，以第 95 與第 5 百分位的差除以兩者的和，衡量峰谷對比。3.99 ms 窗為 <strong>1.000</strong>，46.44 ms 窗為 <strong>0.062</strong>。原本每 512 點取一次框能量，每秒只有 86.13 筆，奈奎斯特頻率 43.07 Hz，低於每秒 45.45 次的節奏。此限制針對逐框能量序列，原始 WAV 仍保留足夠的時間解析度。</p>"""
    doc += f"""
<h2>兩條正弦波，為什麼 M90 會到 42？</h2>
{table(['合成對照','原 M90','改按剩餘最大值選取','固定兩頻帶','各放寬至 ±250 Hz'],[[k,f"{float(r['m90']):g}",f"{float(r['residual_first']):g}",f"{float(r['fixed_pair_share']):.2%}",f"{float(r['wide_share']):.2%}"] for k,r in zip(['持續雙音','脈衝雙音','平滑後的雙音'],read_csv(OUT/'controls.csv'))])}
<p>把兩條持續正弦波切成短脈衝，頻譜會在載波周圍出現旁帶。固定在 1,300 和 2,600 Hz 最近格點各取左右兩格，脈衝版只能涵蓋 64.72% 的頻帶內能量。放寬至各 ±250 Hz，就能涵蓋 99.45%。</p>
<p>原 M90 會先依序取完局部峰，才補剩下的高能量格點。強峰旁邊仍有能量時，許多微弱的局部峰可能搶先被計入。保持頻帶寬度與 90% 目標，改成每次取剩餘功率最大的格點，脈衝版只需 4 組。原規則另外平移 0 到 448 點、每次 64 點，得到 40–42。<strong>42 反映這次訊號和選峰順序，不能解讀為需要 42 條正弦波。</strong></p>
<p>40 檔實錄以固定兩頻帶計算，逐檔能量占比的中位數為 2.38%，以原規則各框自行選前兩個峰頻帶則為 57.59%。這是頻帶能量覆蓋率，與重建品質不同。以剩餘功率優先時，全類 M90 中位數從 10 變成 8。若要改用此定義投票，須對原 480 檔重新校準門檻。</p>
<h2>回到原本的加法與減法合成</h2>
<p>40 檔都重現原始有效框數和 M90，保留原先的加法 21 票、減法 19 票。通過規律峰列篩選的 18 檔中，15 檔原本投加法，其餘 22 檔有 6 檔投加法。偵測器偏好深谷與穩定節奏，且多檔共享來源。這項分組只能描述本批資料，無法證明加法合成更自然。</p>
<blockquote>簡報講稿　「我們保留 46.44 毫秒的窗分析頻譜，另用約 4 毫秒的窗量聲音起伏。40 段裡有 18 段能穩定量到節奏，其中 16 段出現同一框裡有好幾個峰。試聽時只換包絡窗長，就能比較節奏的變化。因此不論用加法或減法合成，都應另外處理這些快速起伏。」</blockquote>
<details><summary>量測方法與文獻適用範圍</summary>
<ol>
<li>44.1 kHz 單聲道。原流程每 512 點切一個 2,048 點音框，保留去平均後 RMS 距檔內最強框 30 dB 以內的音框。頻譜採對稱 Hann 窗，取 80 Hz–10 kHz。原 M90 用局部峰左右各兩格，已選能量不重複計算。新分析不修改原投票。</li>
<li>對原始波形逐窗去平均，再以 176 點矩形窗、22 點步距量 RMS。減去 301 點移動平均（約 150 ms，邊界補零）後，計算線性自相關並除以零延遲值。在 7–100 ms 間找最高的正局部極大值。相關值至少 0.40 才進入主分析。</li>
<li>取短窗包絡峰，峰高至少為檔內最高峰的 10%。左右各要能在 60 ms 內且遇到更高峰前降到一半，以線性插值求半高全寬。相鄰峰間距須連續 5 次都在自相關延遲的 ±20% 內，才構成一列。每檔彙整列內全部間距，忽略跨列的停頓。</li>
<li>只在同列內數峰，計數範圍含左端、不含右端。原分析窗彼此重疊，所以音框數不能當獨立樣本。各來源以檔名第二欄 CLIP_ID 辨認，來源數不能當成動物個體數。</li>
<li>Gridi-Papp（2008）以氣流驅動已安樂死樹蛙的喉部，比較開閉口時的諧波能量分布。Kuczynski 等人則用合成刺激研究傳播與辨識。這批錄音沒有可供核對的口部或鳴囊狀態，無法由 M90、峰距或波形判定。背景聲、混響或其他聲源也可能改變包絡。</li>
</ol></details>
<details><summary>11 種設定的敏感度檢查</summary>
<p>這些門檻是探索性設定。每次只改一項，通過檔數為 13–19 檔，峰距中位數為 10.48–12.97 ms。以 22 ms 上下 10% 作描述性比較，主設定沒有檔案落入此範圍。將自相關門檻降至 0.30 時，3-83527-A-4 的 23.95 ms 進入範圍，不能宣稱本批資料完全沒有接近 22 ms 的節奏。</p>
{sens}<p class="note">多峰框占比以各檔全部有效框為分母，再對該設定的通過檔案取中位數。</p></details>
<details><summary>40 檔原始票向與量測結果</summary>
{full}<p class="note">「—」代表沒有正的自相關峰或未符合連續峰條件，無法取得對應指標。票向取自原專案的 median-480 錄音表。</p></details>
<footer><strong>研究與音源</strong>
<ol><li>Gridi-Papp, M. (2008). <a href="https://pubmed.ncbi.nlm.nih.gov/18529205/">The structure of vocal sounds produced with the mouth closed or with the mouth open in treefrogs</a>. JASA 123, 2895–2902.</li>
<li>Kuczynski et al. (2010). <a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC2912757/">Sound transmission and the recognition of temporally degraded sexual advertisement signals in Cope’s gray treefrog</a>. J. Exp. Biol. 213, 2840–2850. 參見 Experiment 1、Fig. 1A。</li>
<li>Piczak, K. J. (2015). <a href="https://github.com/karolpiczak/ESC-50">ESC-50</a>，frog 類別。試聽原音 1-15689-A-4.wav 來自 reinsamba 的 <a href="https://freesound.org/people/reinsamba/sounds/15689/">tree frog.wav</a>（原作 CC BY），經 ESC-50 選段。A、B 為取其包絡後產生的合成示範。<a href="https://github.com/karolpiczak/ESC-50/blob/master/LICENSE">資料集署名</a> · <a href="https://creativecommons.org/licenses/by-nc/3.0/">CC BY-NC 3.0</a>。</li></ol></footer>
</main></body></html>"""
    (BASE/'ASAS_frog_experiment.html').write_text(doc,encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=BASE.parent)
    build(parser.parse_args().root)

