from pathlib import Path
import csv,statistics
from decimal import Decimal,ROUND_HALF_UP
p=Path(__file__).resolve().parent
def read(name):
    with (p/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
rows=read('by_clip.csv')
group={r['group']:r for r in read('sessions.csv')}
obj={(r['id'],r['model']):r for r in read('ASAS_mammals_listening_scores.csv')}
names={'cat':'貓','dog':'狗','pig':'豬','sheep':'羊'}
models=['A8','H12','N24','P24','HY']
descr={'HY':'八峰加法＋殘差噪聲 LPC','A8':'自由八峰加法','H12':'十二諧波加法','N24':'白噪聲 LPC','P24':'脈衝 LPC','ref':'隱藏原音'}
def d(v):
    return str(Decimal(str(v)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP))
def linechart():
    s=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 672 204" role="img" aria-label="五個模型的平均相似度及最高分次數">']
    def text(x,y,v,size=13,weight=400,color='#18324c',anchor='start'):
        s.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{v}</text>')
    def bar(x,y,w,h,c):s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
    text(0,15,'合成方法',13,700)
    text(581,15,'均分',13,700,anchor='end')
    text(670,15,'最高分題數',13,700,anchor='end')
    for t in range(0,101,25):
        x=223+3.04*t
        text(x,15,str(t),12,400,'#556f83','middle')
        bar(x,23,1,172,'#d3dfe6')
    for i,k in enumerate(['HY','A8','H12','N24','P24']):
        y=43+i*34
        a=float(group['all'][k]);c='#05796d' if k=='HY' else '#5079a0'
        text(0,y+4,k,13.5,700,c)
        text(41,y+4,descr[k],13.4,600)
        bar(223,y-7,304,14,'#eaf0f3')
        bar(223,y-7,3.04*a,14,c)
        text(581,y+5,d(a),15,700,c,'end')
        text(651,y+5,str(sum(r['best']==k for r in rows))+' / 8',14,600,anchor='end')
    return ''.join(s)+'</svg>'
style=(p.parent/'report.html').read_text(encoding='utf8').split('<style>')[1].split('</style>')[0].split('.page:not')[0]+"""
header{border-top-color:#00786F}h1{font-size:27px;margin-top:18px}h2{margin:17px 0 7px;font-size:18.5px}p{font-size:14.6px;line-height:1.63}p.lead{font-size:16px;margin-bottom:10px}
td,th{padding:4px 8px;line-height:1.54;font-size:14px}td.best{background:#d6efe8;color:#005f55;font-weight:bold}
td.ref{color:#625339;background:#faf6ee} td.faint{color:#728396}
tr:nth-child(2n+3) td{border-top:1.4px solid #bfced7}
small{font-weight:normal;font-size:12px;color:#61788b}
table{margin-top:7px}p.take{margin-top:12px}
.p2 td,.p2 th{padding:6px 9px} .p2 h2{margin-top:21px} .p2 p{font-size:15px} .p2 p.small{font-size:13px} .p2 p.lead{font-size:16px}
.p2 .take{padding:12px 15px}
@media print{body{background:white}.page{margin:0}}
"""
def section(n,k):
    return f'<section class="page p{n}"><header><span>ASAS　/　動物叫聲合成</span><span>實驗 5　／　{k}</span></header><article>'
def end(n):
    return f'</article><footer><span>2026.12.18　／　1 位聽者　·　8 段錄音　·　48 筆評分</span><b>0{n}　/　02</b></footer></section>'
def table(head,rs):
    return '<table><thead><tr>'+''.join('<th>'+x+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+x+'</tr>' for x in rs)+'</tbody></table>'
t=[]
for r in rows:
    td=f'<td>{names[r["group"]]}　{r["id"]}</td><td>{r["trial"]}</td>'
    for m in models+['ref']:
        tag='ref' if m=='ref' else 'best' if m==r['best'] else 'faint' if r[m]=='0' else ''
        td+=f'<td class="{tag}">{r[m]}</td>'
    t.append(td)
matrix=table(['錄音編號','作答題序']+models+['隱藏原音'],t)
t=[]
for g in names:
    win=max(models,key=lambda k:float(group[g][k]))
    td='<td>'+names[g]+'</td>'
    for k in models:
        tag='best' if k==win else ''
        td+=f'<td class="{tag}">{d(group[g][k])}</td>'
    td+='<td>'+{'cat':'H12、HY 各一題','dog':'HY 兩題','pig':'HY、N24 各一題','sheep':'HY 兩題'}[g]+'</td>'
    t.append(td)
means=table(['動物']+models+['各題合成最高分'],t)
doc='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>ASAS｜貓、狗、豬、羊盲聽結果</title><style>'+style+'</style></head><body>'
doc+=section(1,'盲聽結果')+f"""
<h1>混合合成在八段錄音中有六段最像原音</h1>
<p class="lead">依這位聽者的評分，混合合成（HY）平均 55 分，較自由八峰加法（A8）高 26 分。兩個例外是貓叫 T01 和豬叫 T06，分別由十二諧波加法與白噪聲 LPC 得到最高分。</p>
<figure>{linechart()}</figure>
<p class="small">每題先播放參考原音，再隨機排列五個合成版本與一個隱藏原音。相似度介於 0 至 100 分，100 代表聽不出差異。隱藏原音只用來檢查評分一致性，不列入模型排名。</p>
<h2>逐題評分</h2>
{matrix}
<p class="small">綠底標出每題最高分的合成音。表格按動物與錄音編號排列，作答題序可對回盲聽頁。每個版本都有播放紀錄，所有評分都在量表範圍內，0 分也計入平均。</p>
<h2>隱藏原音反映評分波動</h2>
<p>隱藏原音與每題的參考原音完全相同，平均為 <b>79.1 分</b>，範圍 73–99 分。它在四題單獨最高、一題並列最高，另三題低於最高分的合成音。兩個版本相差幾分時，應保留判斷。</p>
<p class="take"><b>最穩定的例子是狗叫。</b>兩段混合版本分別得到 93 和 76 分，比同題第二名高 38 和 34 分。對這兩段錄音而言，保留八個強峰並加入濾波噪聲，比只保留強峰更接近聽者心中的原音。</p>
"""+end(1)
doc+=section(2,'主觀評分與客觀指標')+f"""
<h1>羊叫的脈衝優勢出現在頻譜，未反映在聽感</h1>
<p class="lead">兩段羊叫的脈衝 LPC 都得到 0 分。T08 的線性頻譜相對誤差從白噪聲驅動的 0.851 降至脈衝驅動的 0.648，但聽者給兩者相同的 0 分。另一段 T07 則是白噪聲 LPC 得 17 分。</p>
<h2>各類平均相似度</h2>
{means}
<p><b>貓叫</b>的十二諧波加法兩題都高於自由八峰加法，但只在 T01 高於混合模型。<b>豬叫</b>兩題的混合模型相對白噪聲 LPC 分別高 32 分與低 28 分，平均僅差 2 分，難以選定單一方法。</p>
<h2>原本的加法與減法推薦符合聽感嗎？</h2>
<p>只比較原來的兩個基準模型 A8 和 N24，八題有六題與投票相符。貓、狗四題皆偏加法，豬兩題皆偏白噪聲 LPC。羊兩題原先都投減法，聽者卻都給 A8 較高分，加入混合版本後則都選 HY。</p>
<h2>兩種客觀誤差能預測哪一版得分最高嗎？</h2>
{table(['同題五模型比較','最高分與最低誤差相符','兩兩排序一致'],['<td>線性頻譜相對誤差（SC）</td><td>3 / 8</td><td>54 / 71（76.1%）</td>','<td>對數頻譜距離（LSD）</td><td>6 / 8</td><td>47 / 71（66.2%）</td>'])}
<p>八題的最低 LSD 都指向混合合成，與每題固定猜 HY 的命中數相同。SC 在兩兩比較中較常與聽者排序相符。以 T01 為例，HY 的 LSD 為 {float(obj['T01','HY']['lsd_db']):.2f} dB，明顯低於 H12 的 {float(obj['T01','H12']['lsd_db']):.2f} dB，聽者卻給 HY 38 分、H12 92 分。</p>
<p class="small">使用盲聽頁實際內嵌的 5 秒 WAV 重算，匹配整檔 RMS，沿用 2,048 點 Hann 窗、512 點步距及 80 Hz–10 kHz 頻帶。每題五種合成音共十對，八題共八十對，排除九對同分。排序一致指誤差較小者得分較高。各組配對共用同一批評分，無法視為 71 次獨立試驗。</p>
<p class="take"><b>解讀範圍</b>　每類在原投多數方法的子集內，依高週期性框比例選取接近第 25、75 百分位的兩個不同來源。混合模型每框約 49 個參數，其餘版本約 24–26 個。這次結果描述一位聽者對八段選樣的評價，不能推論整個物種的最佳方法或同等成本下的優勢。</p>
"""+end(2)+'</body></html>'
(p/'report.html').write_text(doc,encoding='utf-8')
js=(p.parent/'print.cjs').read_text(encoding='utf-8').replace('ASAS_mammals_report.pdf','ASAS_mammals_listening_report.pdf').replace('ASAS_mammals_page','ASAS_listening_page').replace('pig_sheep.png','models.png')
(p/'print.cjs').write_text(js,encoding='utf-8')
