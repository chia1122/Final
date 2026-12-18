"""Create the offline Traditional Chinese research note, including WAV players."""
import base64
import io
import wave
from cricket_experiment import HERE,ROOT,OUT,read_csv,read_wav,np,SR
import controls

rows=read_csv(OUT/'per_file.csv')
votes={r['file']:r for r in read_csv(OUT/'revote_480.csv') if r['group']=='crickets'}
ctl=read_csv(OUT/'controls.csv')
events=read_csv(OUT/'events.csv')
assert len(rows)==40 and len(votes)==40
assert all(np.median([float(r[k]) for r in rows])==v for k,v in [('original',20),('residual',13),('minimum',10)])
assert sum(int(v['changed']) for v in votes.values())==6
assert sum(float(r['peak_at_5k_rate'])>.5 for r in rows)==3
DATA=ROOT/'ASAS_Final_Project_SoundFile'/'crickets'


def b64(binary):
    return base64.b64encode(binary).decode('ascii')


def figure(tag,alt):
    data=(OUT/('ASAS_cricket_'+tag+'.png')).read_bytes()
    return f'<figure><img src="data:image/png;base64,{b64(data)}" alt="{alt}"></figure>'


def player(name,x,info):
    buf=io.BytesIO()
    assert abs(x).max()<1
    with wave.open(buf,'wb') as w:
        w.setparams((1,2,SR,0,'NONE','not compressed'))
        w.writeframes(np.rint(32768*x).astype('<i2').tobytes())
    return f'<div class="sound"><strong>{name}</strong><span>{info}</span><audio controls preload="none" aria-label="{name}" src="data:audio/wav;base64,{b64(buf.getvalue())}"></audio></div>'


def recording(name,caption,info,clip=False):
    x,_=read_wav(DATA/name)
    if clip:
        seg=next(r for r in events if r['file']==name and r['threshold_dB']=='-6')
        x=x[round(float(seg['start_s'])*SR):round(float(seg['end_s'])*SR)]
    return player(caption,x,info)


def sim(snr=None):
    y=controls.tones((5000,))
    if snr is None:
        return player('單一 5 kHz 純音',.04*y,'1 秒 · 原法 M90 = 1')
    a=controls.spectrum(y)[0].sum()
    x=y+controls.noise_at_unit_power(1)*np.sqrt(a*10**(-snr/10))
    m=next(r['M90'] for r in ctl if r['SNR_dB']==str(snr) and r['seed']=='1')
    return player(f'純音加噪聲，SNR {snr} dB',.04*x,f'1 秒 · 第 1 次試驗 M90 = {float(m):g}')


def table(cols,grid,klass=''):
    head=''.join(f'<th scope="col">{v}</th>' for v in cols)
    body=''.join('<tr>'+''.join(f'<td>{v}</td>' for v in line)+'</tr>' for line in grid)
    return f'<div class="scroll {klass}"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def trial_table():
    vals=[]
    for snr in controls.SNRS_DB:
        series=[float(r['M90']) for r in ctl if r['SNR_dB']==str(snr)]
        vals.append((str(snr)+' dB',f'{np.median(series):g}',f'{min(series):g}–{max(series):g}',
                     f'<div class="bar" style="width:{np.median(series)/65*100:.3f}%"></div>'))
    return table(['訊噪比','原法 M90 中位數','10 次範圍','相對長度（0–65 帶）'],vals,'controls')


def file_table():
    entries=[]
    for r in sorted(rows,key=lambda r:-float(r['original'])):
        v=votes[r['file']]
        methods=['加' if v[k+'_prediction']=='Additive' else '減' for k in ('old','new')]
        result=methods[0] if methods[0]==methods[1] else '<b>'+' → '.join(methods)+'</b>'
        entries.append([r['file']]+[f'{float(r[k]):g}' for k in ('original','residual','minimum')]+
                       [f"{float(r[k]):.1%}" for k in ('fallback_rate','peak_at_5k_rate','share_5k')]+[result])
    return table(['ESC-50 檔名','原法','剩餘最強','最少帶數','補選框占比','主峰在 5k','5k 能量','試做'],entries,'all')


css="""
*{box-sizing:border-box} body{margin:0;color:#172e4d;background:white;font:17px/1.83 "Microsoft JhengHei","PingFang TC",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1060px;margin:auto;padding:38px 36px 68px} header{padding-bottom:22px;border-bottom:3px solid #152d4e}
.brand{display:flex;justify-content:space-between;gap:8px;font-weight:700;font-size:14px;letter-spacing:.075em;color:#2455bb}
.brand:before{content:"";border-left:7px solid #eba742}.brand span{margin-left:auto;color:#516882;letter-spacing:.035em}
h1,h2,h3{line-height:1.4;margin:0 0 .4em;letter-spacing:-.025em;text-wrap:pretty}
h1{font-size:clamp(29px,4.1vw,45px);margin-top:22px}h2{font-size:clamp(23px,3.1vw,30px)}h3{font-size:21px;margin-top:26px}
p{margin:.6em 0 1em} .lead{font-size:20px;line-height:1.78;margin-bottom:7px}
section{margin-top:34px;padding-bottom:20px;border-bottom:1px solid #ccd7e3}
em{font-family:Georgia,serif} b{color:#007461} i{display:block;font-style:normal;color:#2155b5;font-weight:700;font-size:14px;letter-spacing:.09em;margin-bottom:6px}
figure{margin:22px 0;border:1px solid #dae4ef;background:white}img{display:block;width:100%;height:auto}
aside{background:#f0f5fb;border-left:5px solid #2459b0;padding:15px 22px;margin:15px 0}
small, .tiny,footer{color:#4c6278;font-size:15px;line-height:1.75}footer{margin-top:24px}a{color:#2056af;text-underline-offset:3px}
.scroll{overflow:auto;margin:15px 0}table{border-collapse:collapse;text-align:right;width:100%;white-space:nowrap;font-size:16px}
td,th{padding:10px 13px;border-bottom:1px solid #dfe7ef}th{color:#14315c;background:#eef4fa}td:first-child,th:first-child{text-align:left}
tbody tr:hover{background:#f2f9f7}.controls td:last-child,.controls th:last-child{width:40%;text-align:left}
.bar{height:12px;background:#097d72}.controls td,.all td,.all th{padding:6px 10px}.all{max-height:510px}.all th{position:sticky;top:0}
details{margin:18px 0;padding:14px 0;border-top:1px solid #d7e0ee}summary{cursor:pointer;font-weight:700;color:#2054a8}
.players{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(265px,100%),1fr));gap:15px;margin:14px 0 22px}
.sound{display:flex;flex-direction:column;gap:4px;padding:15px 18px 17px;background:#f1f6fa;border-radius:6px}
.sound span{color:#425c73;font-size:15px;margin-bottom:6px}audio{width:100%;height:40px;margin-top:auto}
li{margin-bottom:8px}ul,ol{padding-left:1.4em}strong{font-weight:700}
@media(max-width:640px){main{padding:24px 17px}body{font-size:16px}.lead{font-size:17px}.brand{font-size:12px;letter-spacing:0}.brand span{letter-spacing:0}figure{margin-left:-12px;margin-right:-12px}th,td{font-size:14px;padding:9px}.scroll{scrollbar-width:thin}}
@media print{main{padding:0;font-size:11pt}section,footer{margin-top:14px}figure,table,aside,.sound{break-inside:avoid}h2,h3{break-after:avoid}.players{display:none}.all{max-height:none}a{text-decoration:none}details{break-inside:auto}}
"""

html=f"""<!DOCTYPE html><html lang="zh-Hant-TW"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>蟋蟀鳴聲的 5 kHz 主峰與 M90｜ASAS 實驗補充</title><style>{css}</style></head><body><main>
<header><div class="brand">ASAS　／　聲音分析與合成<span>ESC-50　·　40 段錄音　·　38 個來源</span></div>
<h1>蟋蟀鳴聲有窄頻主峰，為什麼 M90 仍達 20？</h1>
<p class="lead">用原本的程式規則重算，40 檔的 M90 中位數確實是 <b>20</b>。只改每一步選取頻帶的順序，中位數就降到 <b>13</b>。再看同一段錄音，5 kHz 附近的鳴聲愈突出，主峰有時也會更穩定。兩個實驗分別檢查了計算方式與錄音內容。</p></header>
<section><i>01　／　從錄音開始</i><h2>在同一個檔案裡聽整段與局部</h2>
<p>Jonsson 等人研究雙斑蟋蟀（<em>Gryllus bimaculatus</em>），觀察到前翅摩擦時各部位耦合，振動集中於約 5 kHz 的載波，圖 3B 的例子為 5.125 kHz <a href="#s1">[1]</a>。本專案的 M90 則逐框累計 80 Hz–10 kHz 內 90% 的能量。最強峰落在哪裡，與剩餘能量有多分散，是兩個可以分開測量的問題。</p>
<p class="tiny">請先調低音量。下列音檔取自專案，播放不需要網路。兩個版本的增益相同，選段直接從原波形裁切。</p>
<div class="players">{recording('5-210540-A-13.wav','完整錄音','5 秒　·　5-210540-A-13.wav')}{recording('5-210540-A-13.wav','5 kHz 附近最強的一段','0.522–0.813 秒　·　22 個重疊音框',True)}</div>
{figure('event','左側頻譜標出 0.522–0.813 秒區間。主峰四分位距從 323 降到 59 Hz，原法 M90 從 20 降到 12。')}
<p>在這段約 0.29 秒的聲音裡，主峰中位數為 <b>4,996 Hz</b>，主峰頻率的四分位距由 323 縮至 59 Hz。4.5–5.5 kHz 的能量占比中位數由 55.2% 升至 88.0%。原法 M90 由 20 降至 12，改用剩餘最強格點則由 18 降至 8.5。錄音者 Sclolex 表示現場也有其他夜行生物 <a href="#s3">[3]</a>。頻譜圖中約 3.5 kHz 還有持續的水平帶，來源未能辨識。</p>
<aside><strong>選段方式會影響解讀。</strong> 用 4.5–5.5 kHz 的絕對功率挑選時段，會偏向該頻段較強的片段。評分仍保留原分析頻帶。這是單檔示範，沒有獨立標記可確認單隻或單次鳴叫。</aside>
</section>
<section><i>02　／　全體錄音</i><h2>40 段中，只有 3 段的主峰在過半音框落於 5 kHz 附近</h2>
<p>把「附近」定為 4.5–5.5 kHz。逐框在整個分析範圍內找最高功率的格點，再數每檔有多少音框落入此區間。若將範圍縮至 ±250 Hz，符合者有 2 檔，放寬到 ±1 kHz 則有 6 檔。這些範圍是本實驗的比較設定，無法供物種鑑定。</p>
{figure('5kHz','兩段錄音的頻譜。77.8% 及 81.7% 的音框最強峰在 4.5–5.5 kHz，該頻帶功率占比中位數只有 55.2% 及 59.5%。')}
<p>以右圖為例，349/427 框的主峰在參考頻帶中，但該頻帶只涵蓋典型音框約六成能量。錄音者 Znalac 描述了林間群鳴和微弱海浪聲 <a href="#s4">[4]</a>。這份背景資料支持現場可能有多個聲源，仍不能分辨每條頻率來自哪個個體。</p>
<div class="players">{recording('4-163697-A-13.wav','群鳴錄音','5 秒　·　4-163697-A-13.wav')}{recording('5-216213-A-13.wav','選峰順序影響最大的錄音','5 秒　·　5-216213-A-13.wav')}</div>
<details><summary>檢查三段錄音的強音區間與選段門檻</summary>
<p>對符合「過半音框」的 3 檔，取距該檔參考頻帶最高功率 6 dB 內、至少連續 3 框的區間，從中挑參考頻帶功率總和最高者。區間邊界由首框起點與末框終點定義。使用原有效音框，未重新切框。</p>
{table(['錄音來源 ID','區間（秒）','框數','主峰中位數','原法整段 → 局部','剩餘最強整段 → 局部'],[
('210540','0.522–0.813','22','4,996 Hz','20 → 12','18 → 8.5'),
('163697','0.975–1.057','4','5,006 Hz','31 → 30.5','29 → 22.5'),
('216216','0.348–0.418','3','4,565 Hz','91 → 93','4 → 3')])}
<p>後兩例的區間只有 4、3 個重疊框，數值較不穩定。來源 210540 改用 −10、−6、−3 dB 門檻時，原法 M90 分別為 13、12、11.5。來源 216216 在 −3 dB 找不到連續 3 框。完整區間參見 events.csv。</p></details>
</section>
<section><i>03　／　算法驗證</i><h2>原程式會把主峰旁的能量留到最後</h2>
<p>先用同一份功率譜比較兩種順序。<strong>原法</strong>先列出所有局部峰，按峰高依序選取，每次涵蓋中心左右各 2 個格點，已選部分歸零。整張清單用完仍不到 90%，才從剩餘最大值補選。<strong>對照法</strong>每次歸零後立即尋找剩餘功率最大的格點，頻帶寬度不變。</p>
{figure('frame196','5-216213-A-13.wav 第 196 框，原法第 97 帶涵蓋 93.70%，改選剩餘最強點時第 2 帶即達 93.52%。')}
<p>第 196 框的主峰在 2,369 Hz。右側 2,433 Hz 仍有很大能量，但它位於斜坡上，沒有列入局部峰清單。原法在兩次選取之間多跑了 95 個小峰，只多涵蓋約 0.17 個百分點。直接選取剩餘最強點，第二步就跨過 90%。這個例子說明了為何不宜把 M90 解釋成振盪器數量或發聲個體數。</p>
{figure('M90','40 段配對比較。改變選峰順序有 37 段下降、3 段持平，高於 90 的五段均降至 2–7。')}
{table(['檢查條件','原法','剩餘最強','可自由放置的最少帶數'],[
('40 檔各自等權','20','13','10'),('先在同來源內取中位數，再比較 38 個來源','20','13.5','10.5'),('各檔音量最大的連續 0.5 秒','17.5','10.5','8'),('各檔 5 kHz 附近功率最高的連續 0.5 秒','21','11.5','8.5')])}
<p>同一列都用相同音框。最後一欄以動態規劃尋找可自由放置、互不重疊的 5 格頻帶，作為理想下界。它不要求中心為局部峰。原法和對照法的中位數相差 7 帶，逐檔做差後的降幅中位數是 2 帶，兩者的統計順序不同。</p>
<p>只取音量最大的半秒，原法有 18 檔下降、13 檔不變、9 檔上升。這些成對差異的中位數是 0。直接挑最大聲的片段，無法穩定取得單獨的鳴聲。</p>
</section>
<section><i>04　／　模擬對照</i><h2>只有一個載波，加上噪聲也能得到 M90 約 20</h2>
<p>用相同的分析程式測量合成訊號。純音、兩個等幅純音、四個等幅純音的 M90 依序為 1、2、4。再讓單一 5 kHz 載波每 40 ms 發聲 20 ms，設 2 ms 平滑起落，M90 仍為 1。此結果只適用於這組頻率、包絡和窗長。</p>
<div class="players">{sim()}{sim(10)}{sim(7)}</div>
<p>固定 5 kHz 正弦波，逐步增加 80 Hz–10 kHz 的帶限白噪聲。當訊噪比為 7 dB，10 次試驗的原法 M90 中位數是 <b>21</b>。此時載波約占兩個成分各自功率和的 83.4%，要達 90% 就必須再納入分散於其他頻率的能量。</p>
{trial_table()}
<p class="tiny">每次合成 1 秒，10 組固定亂數種子，各訊噪比共用相同的噪聲樣本。訊噪比用混合前兩個成分的頻帶內累積功率計算。播放版使用相同載波振幅並量化為 16 位元。評分使用浮點波形。這個對照證明噪聲能產生相似數值，不能反推實錄訊噪比，也無法排除群鳴或其他聲源。</p></section>
<section><i>05　／　合成策略</i><h2>減法仍占多數，優勢縮小</h2>
<p>從 12 類共 480 檔重算剩餘最強格點法，保留原本的 LPC 包絡誤差。全體 M90 中位數由 10 變成 9，LPC 門檻維持 2.955431 dB。沿用原規則，M90 除以其門檻小於或等於 LPC 誤差除以其門檻時投加法，否則投減法。</p>
{table(['設定','全體加／減','蟋蟀加／減','蟋蟀減法比例','蟋蟀兩項同時通過或未過'],[
('原法，門檻 10','246／234','10／30','75.0%','17'),
('剩餘最強，固定門檻 10','269／211','16／24','60.0%',str(sum((float(v['new_m90'])<=10)==(float(v['lpc_error_db'])<=float(v['lpc_limit_db'])) for v in votes.values()))),
('剩餘最強，重估門檻 9','254／226','16／24','60.0%','13')])}
<p>重估後 12 類的多數方向都維持一致，22/480 檔改票。其中 6 段蟋蟀由減法改為加法，涵蓋 5 個來源。以來源等權時，蟋蟀的減法占比為 60.5%。票數表示優先試做的方向，沒有實測兩種合成的聽感優劣。</p>
<aside><strong>可放入期末報告的結論</strong><br>雙斑蟋蟀的窄頻載波與環境錄音較高的 M90 可以同時成立。40 段蟋蟀錄音依原法得到 M90 中位數 20，改變選峰順序後降為 13。合成對照顯示，單一載波加上寬頻噪聲也能產生相近的高值。現有資料可確認算法對結果的影響，尚無法分離群鳴、背景噪聲及物種差異各自的貢獻。建議對載波穩定的片段試做正弦載波搭配振幅包絡，再評估是否需要加入濾波噪聲。</aside>
<details><summary>查看 40 檔結果與改票名單</summary><p class="tiny">依原 M90 排序。補選框指原法需要用完全部候選峰後繼續補選的音框。「主峰在 5k」是主峰位於 4.5–5.5 kHz 的音框比例。「5k 能量」為該帶功率占比的檔內中位數。票向按原法與重估門檻的對照法比較。</p>{file_table()}</details>
<details><summary>分析參數、重現檢查與資料限制</summary><ul>
<li>只讀取 crickets 目錄直接包含的 40 個獨立 WAV 檔，排除精選副本。各長 5 秒，44.1 kHz、16 位元單聲道。依檔名第二欄 CLIP_ID 合併後有 38 個來源，163607、204352 各含兩個片段。這些來源無法換算成動物個體數。</li>
<li>窗長 2,048 點，位移 512 點。未加窗的去平均功率至少為該檔最大值的千分之一，再乘對稱 Hann 窗，取 80 Hz–10 kHz 的 461 格。每格約 21.53 Hz，5 格約 107.67 Hz。每框先累計能量，再對每檔取中位數。16,955/17,080 框通過，37/40 檔保留全部 427 框。逐檔有效框數與原法 M90 都和原始 MATLAB 表一致。</li>
<li>連續半秒的比較在 0.05 秒網格上滑動，候選至少含 20 個完整有效框。分別最大化時域平方和與框內 4.5–5.5 kHz 的平均絕對功率。所有條件都用同一批原有效框，不重設音量門檻。</li>
<li>13/40 檔的 2 kHz 以下能量占比中位數超過 50%。另有 11/40 檔的分析頻帶能量不到非直流單邊頻譜總和的一半（以框間中位數計）。ESC-50 說明部分原始錄音有頻帶限制 [2]，因此低頻占比和頻帶外能量不能直接指認為背景噪聲。</li>
<li>在 2–8 kHz 搜尋相隔至少 300 Hz、各自中心左右 2 格合計至少占分析能量 10% 的兩個局部峰。4/40 檔有過半框符合此探索條件。諧波、調變或同時發聲皆可能造成多峰，無法估算個體數。</li>
<li>音框互相重疊。表內是描述性比較，未將重疊框當成獨立樣本。若要量化個體與背景的因果貢獻，需要物種確定、個體可辨識的錄音和分開錄製的背景聲。</li></ul></details>
</section><footer><h3>文獻與試聽素材</h3>
<ol><li id="s1">Jonsson et al. (2021). <a href="https://doi.org/10.3389/fevo.2021.647786">Tenors Not Sopranos</a>. <em>Frontiers in Ecology and Evolution</em>, 9, 647786. 參見圖 3B 及前翅摩擦時的振動量測。</li>
<li id="s2">Piczak (2015). <a href="https://doi.org/10.1145/2733373.2806390">ESC: Dataset for Environmental Sound Classification</a>。參見 <a href="https://github.com/karolpiczak/ESC-50">ESC-50 資料集與限制</a>、<a href="https://github.com/karolpiczak/ESC-50/blob/master/LICENSE">逐檔來源與授權</a>。本頁使用專案已有的 5 秒片段供非商業課堂研究。</li>
<li id="s3">Sclolex，<a href="https://freesound.org/people/Sclolex/sounds/210540/">crickets.wav</a>，CC0。另擷取 0.522–0.813 秒試聽。</li>
<li id="s4">Znalac，<a href="https://freesound.org/people/Znalac/sounds/163697/">Crickets Orchestra.flac</a>，CC0。</li>
<li>RSilveira_88，<a href="https://freesound.org/people/RSilveira_88/sounds/216213/">Crickets_04.wav</a>，<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>。使用 ESC-50 已剪輯、轉單聲道與取樣率轉換的版本。</li></ol>
</footer></main></body></html>"""
(HERE/'ASAS_cricket_experiment.html').write_text(html,encoding='utf-8')
print('Built',len(html.encode('utf-8')),'bytes')

