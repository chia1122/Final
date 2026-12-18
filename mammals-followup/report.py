"""Produce accessible HTML, the report's Markdown chapter, and the paired-data figure."""
from experiment import BASE,OUT,rows,np,GROUPS,MODELS
from statistics import median
import html,re

data=rows(OUT/'paired.csv')
names=dict(cat='貓',dog='狗',pig='豬',sheep='羊')
med={(r['group'],r['model']):r for r in rows(OUT/'model_medians.csv')}
feat={r['group']:r for r in rows(OUT/'group_summary.csv') if r['subset']=='all'}
select={r['group']:r for r in rows(OUT/'selection_noise.csv')}
pig='#B04F24';sheep='#00786F';ink='#18324C';muted='#506980'
def plot():
    s=['<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="原投減法的豬羊錄音逐檔比較" viewBox="0 0 672 416" width="672" height="416" style="font-family:Arial,Microsoft JhengHei,sans-serif;background:white">']
    def text(x,y,v,size=13,c=ink,w=400,a='start'):
        s.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{a}">{html.escape(v)}</text>')
    def line(x,y,x2,y2,c='#DFE6EA',width=1):
        s.append(f'<path d="M{x} {y} L{x2} {y2}" stroke="{c}" stroke-width="{width}"/>')
    for i,(key,title,a,b,ticks,unit,desc) in enumerate([
        ('band5','前五個峰值頻帶的功率占比',.3,.9,[.3,.4,.5,.6,.7,.8,.9],'%','越高，能量越集中'),
        ('acf_pass','高週期性音框占比',0,.50,[0,.1,.2,.3,.4,.5],'%','正規化自相關峰值 ≥ 0.70'),
        ('N_minus_P_sc','線性頻譜相對誤差差值（SC）',-.5,.5,[-.5,-.25,0,.25,.5],'','負值偏白噪聲，正值偏脈衝'),
        ('N_minus_P_lsd_db','對數頻譜距離差值（LSD，dB）',-12,2,[-12,-10,-8,-6,-4,-2,0,2],'dB','負值偏白噪聲，正值偏脈衝')]):
        y=i*104
        if i>0:line(0,y-1,672,y-1)
        text(0,y+18,title,14,ink,700)
        text(575,y+18,desc,12,muted,400,'end')
        text(668,y+18,'中位數',12,muted,400,'end')
        def X(v):return 73+(v-a)/(b-a)*502
        for t in ticks:
            x=X(t)
            line(x,y+27,x,y+77,'#748D9E' if t==0 and i>=2 else '#E2E9EC',1.7 if t==0 and i>=2 else 1)
            label=f'{t:.0%}' if unit=='%' else f'{t:g}'.replace('-','−')
            text(x,y+94,label,11.5,muted,400,'middle')
        for j,(g,c) in enumerate((('pig',pig),('sheep',sheep))):
            vals=sorted(float(r[key]) for r in data if r['prediction']=='Subtractive' and r['group']==g)
            yy=y+39+j*25
            text(1,yy+4,names[g],14,c,700)
            text(22,yy+4,f'n={len(vals)}',11.5,muted)
            prev=[]
            for v in vals:
                x=X(v)
                for off in [0,-5.9,5.9,-8.7,8.7,-3,3]:
                    if all((x-u)**2+(off-h)**2>=34.7 for u,h in prev):break
                prev.append((x,off))
                s.append(f'<circle cx="{x:.2f}" cy="{yy+off}" r="3.3" fill="{c}" opacity="0.65" stroke="#fff" stroke-width="0.5"/>')
            center=median(vals)
            x=X(center)
            line(x,yy-10,x,yy+10,'white',5.2)
            line(x,yy-10,x,yy+10,ink,2.8)
            v=f'{center:.1%}' if unit=='%' else (f'{center:+.3f}' if not unit else f'{center:+.2f}').replace('-','−')
            text(668,yy+5,v,15,c,700,'end')
    return ''.join(s)+'</svg>'

style="""
@page{size:A4;margin:0}
*{box-sizing:border-box}body{margin:0;background:#e4ecef;color:#18324c;font:15px/1.63 Arial,"Microsoft JhengHei","Noto Sans CJK TC",sans-serif;font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{position:relative;width:210mm;height:297mm;background:white;padding:13mm 16mm 16mm;margin:14px auto;break-after:page}
.page:last-child{break-after:auto}
header,footer{display:flex;justify-content:space-between;align-items:center;color:#506980;font-size:12.5px;letter-spacing:.04em}
header{border-top:4px solid #18324c;padding-top:9px}
header span:first-child{font-weight:bold;color:#00786F;letter-spacing:.09em}
footer{position:absolute;bottom:10mm;left:16mm;right:16mm;border-top:1px solid #abbcc9;padding-top:7px}
h1,h2,h3,p{margin:0}h1{font-size:28px;line-height:1.36;letter-spacing:-.4px;margin:19px 0 10px}h2{font-size:18.5px;margin:19px 0 5px;line-height:1.45}
p{margin:6px 0;text-align:justify}b,strong{font-weight:700}p.lead{font-size:16.5px;color:#204460;line-height:1.65;margin-bottom:15px}
p.small{font-size:13px;color:#486174;line-height:1.62;text-align:left}
p.take{border-left:4px solid #0B8077;padding:9px 15px;background:#EDF7F5;margin:15px 0 10px;line-height:1.65}
figure{margin:12px 0 7px}svg{display:block;width:100%;height:auto}table{width:100%;border-collapse:collapse;font-size:14px;margin:9px 0 7px;text-align:right}
td,th{padding:6px 8px;border-bottom:1px solid #dce5eb;white-space:nowrap}th{font-size:13px;color:#244966;background:#ebf1f5;font-weight:700}
td:first-child,th:first-child{text-align:left;font-weight:bold}
td.best{color:#006860;font-weight:700;background:#edf8f6}a{color:#006d64;text-decoration:none}
.page:not(:first-child) h2{margin:14px 0 4px;font-size:18px}
.page:not(:first-child) p{font-size:14.25px;line-height:1.55;margin:5px 0}
.page:not(:first-child) p.lead{font-size:16px;line-height:1.58;margin-bottom:12px}
.page:not(:first-child) p.small{font-size:13px;line-height:1.53}
.page:not(:first-child) p.take{margin-top:12px}
.page:not(:first-child) table{margin:7px 0 5px;line-height:1.48}
.page:not(:first-child) td,.page:not(:first-child) th{padding:3.9px 8px}
.page:nth-child(2) td,.page:nth-child(2) th{padding:3.4px 8px}
@media print{body{background:white}.page{margin:0}}
"""
pages=[];md=[];buf=[]
def block(h,m):
    buf.append(h);md.append(m)
def start(n,section,title,lead):
    buf.clear();buf.append(f'<section class="page"><header><span>ASAS　/　動物叫聲合成</span><span>{section}</span></header><article>')
    if n==1:md.append('# 貓、狗、豬、羊的聲學特徵與合成驗證')
    block(f'<h1>{title}</h1>',f'## {title}')
    p(lead,'lead')
def end(i):
    buf.append(f'</article><footer><span>ESC-50　／　哺乳類四類錄音　·　160 段　·　106 個來源</span><b>0{i}　/　03</b></footer></section>')
    pages.append(''.join(buf))
def p(v,kind=''):
    block(f'<p class="{kind}">'+v.replace('**','<b>',1).replace('**','</b>',1)+'</p>',v)
def h(v):block(f'<h2>{v}</h2>',f'### {v}')
def table(headers,body,best=()):
    t='<table><thead><tr>'+''.join('<th>'+x+'</th>' for x in headers)+'</tr></thead><tbody>'
    table_md=['| '+' | '.join(headers)+' |','|---|'+'---:|'*(len(headers)-1)]
    for i,row in enumerate(body):
        t+='<tr>'+''.join(('<td class="best">' if (i,j) in best else '<td>')+x+'</td>' for j,x in enumerate(row))+'</tr>'
        table_md.append('| '+' | '.join(row)+' |')
    block(t+'</tbody></table>','\n'.join(table_md))
def fmt(v,pattern='.1%'):return format(float(v),pattern).replace('-','−')

start(1,'研究發現　／　豬與羊','同樣推薦減法合成，該用哪種聲源？','豬叫和羊叫的能量分布相近，但週期性不同。讓同一組 24 階 LPC 濾波器分別接受白噪聲與週期脈衝，可以直接檢驗這個差異是否影響重建。')
p('先挑出原本判為減法的豬叫 31 段、羊叫 30 段。兩組的 LPC 包絡誤差中位數為 2.47 和 2.46 dB，前五峰功率占比都接近 69%。羊叫中具有明顯週期的音框占比約為豬叫的四倍。')
svg=plot()
(BASE/'pig_sheep.svg').write_text(svg,encoding='utf-8')
block('<figure>'+svg+'</figure>','![豬羊原投減法的 61 段逐檔分布](pig_sheep.svg)')
p('每點代表一段 5 秒錄音，深色短線為中位數。下兩圖以同一檔「白噪聲誤差減脈衝誤差」計算，零代表兩種聲源表現相同。各圖的水平尺度不同。','small')
h('強頻率成分與微弱頻帶，給出了不同答案')
p('**線性頻譜相對誤差（SC）較重視強成分。** 改用脈衝後，羊有 20/30 段誤差下降，豬只有 5/31 段。只看高週期性音框且至少有 10 框的錄音，羊有 27/28 段下降，豬有 13/23 段下降。')
p('**對數頻譜距離（LSD）也會反映微弱頻帶的差異。** 這 61 段的整檔 LSD 全由白噪聲驅動的 LPC 較低。脈衝能改善部分錄音的強峰重建，無法據此推論整體聽感較接近原音。')
p('兩類各來自 15 個錄音來源。先在來源內平均，再讓每個來源等權，脈衝降低 SC 的比例為羊 67.8%、豬 10.2%。按來源重抽 20,000 次，羊減豬差 57.6 個百分點，95% 百分位區間為 34.3 至 78.7。','take')
end(1)

start(2,'實驗 1–4　／　聲學特徵與選段','能量集中和週期性可以分開看','貓和狗同樣有 32 段投加法，貓的高週期性音框比例卻高出約 29 個百分點。豬和羊也有相似的投票結果，差別在週期性及諧波能量如何分布。')
h('1–2　少數強峰能涵蓋多少能量？波形是否重複？')
table(['類別','加／減票','M90','前五峰功率','高週期性框','HNR*（dB）'],[[names[g],f"{select[g]['full_add']}／{40-int(select[g]['full_add'])}",fmt(feat[g]['m90'],'g'),fmt(feat[g]['band5']),fmt(feat[g]['acf_pass']),fmt(feat[g]['hnr_acf_db'],'.2f')] for g in GROUPS])
p('各類 40 段，除票數外均為逐檔統計的類內中位數。M90 是覆蓋 90% 功率所需的峰值頻帶數。以 70–1,200 Hz 對應的延遲搜尋正規化自相關峰值 r，r ≥ 0.70 視為高週期性框。','small')
p('HNR* 為自相關的換算值 10 log₁₀[r/(1−r)]，無正峰時設下限。此值不能作獨立驗證或換算環境噪聲比例。','small')
h('3　有週期的部分，能量集中在幾條諧波？')
table(['類別','可用檔數','最強兩條','前十二條合計','基頻偏移對照'],[[names[g],feat[g]['her_files']+'/40',*[fmt(feat[g][k]) for k in ('strongest_two_of_12','harm12','shift12')]] for g in GROUPS])
p('只分析至少有 10 個高週期性框的檔案。羊叫最強兩條諧波的占比約一半，納入前十二條後升至 78.6%。這支持檢查多條諧波的貢獻，但無法保證用單一基頻就能重建整段羊叫。')
p('偏移對照將候選基頻分別乘 0.9 與 1.1，再平均兩次占比。基頻、倍頻誤判與頻帶寬度都會影響估計。','small')
h('4　改變選段與固定選段加噪，結果有何不同？')
table(['加法票數','全長 5 秒','最響 0.5 秒','加噪 20 dB','加噪 10 dB'],[[names[g],*[select[g][k]+'/40' for k in ('full_add','half_add','half_add_20dB','half_add_10dB')]] for g in GROUPS])
p('選最響半秒後，羊有 11 段從減法轉加法，反向 0 段。豬有 6 段轉加法，另有 3 段轉減法。兩類總轉票數為 11 與 9，選段差異主要表現在轉票方向。')
p('固定同一個半秒與有效框，加入白噪聲並以三次試驗多數決。狗在 10 dB 訊噪比下只剩 6 票加法。這能確認外加噪聲會改變判斷，原錄音的背景成分仍未單獨分離。','take')
end(2)

start(3,'實驗 5　／　重建與聽覺驗證','保留波形與補足頻譜，適合的模型不同','在這 160 段錄音中，自由八峰加法的波形解釋率逐檔都高於十二諧波加法。若要同時顧到較弱的頻帶，加入濾波噪聲能縮小對數頻譜距離。')
h('波形解釋率與對數頻譜距離')
labels=['自由八峰加法','白噪聲 LPC','脈衝 LPC','十二諧波加法','八峰＋殘差噪聲 LPC','自由十六峰加法']
counts=[24,25,26,25,49,48]
table(['方法','參數／框','貓','狗','豬','羊'],[[labels[i],str(counts[i]),*[fmt(med[g,k]['wavefit'])+'  /  '+fmt(med[g,k]['lsd_db'],'.2f') for g in GROUPS]] for i,k in enumerate(MODELS)],[(i,j) for i in (4,5) for j in range(2,6)])
p('各格依序是波形解釋率（越高越好）與 LSD（dB，越低越好），各取 40 段中位數。波形分數使用自然增益，未對齊相位的激勵可能得到負值。底色標出參數量相近的兩個高成本模型。','small')
p('**用相近參數量比較。** 十六峰加法與混合模型每框分別用 48 與 49 個參數。前者在 160/160 段有較高波形解釋率，後者在 156/160 段有較低 LSD。參數個數無法直接換算為運算時間或位元率。')
h('保留八個強峰，再用噪聲補上殘差')
p('混合模型先以八峰加法重建，再對原音減去重建音的殘差估計 24 階 LPC，以新白噪聲驅動。相對白噪聲 LPC，混合模型在 154/160 段的 LSD 較低，SC 則在 160/160 段降低。')
table(['類別','混合 LSD 較低','配對改善中位數','建議比較的版本'],[
['貓','40/40','1.87 dB','八峰加法與混合'],['狗','38/40','0.43 dB','八峰加法與混合'],['豬','37/40','0.18 dB','白噪聲 LPC 與混合'],['羊','39/40','0.51 dB','脈衝、白噪聲 LPC 與混合']])
p('改善量為逐檔 LSD 差值的中位數。豬的改善幅度最小，是否值得增加參數仍取決於聽感及用途。','small')
h('盲聽準備完成，尚未收集真人評分')
p('每類選兩段不同來源的錄音，共八題。每題聽過原音後，對五種合成音和一個隱藏原音評 0–100 分。題序及版本代號隨機，完成後才揭曉。十六峰加法只作客觀成本對照。')
p('**報告結論**　M90 與 LPC 誤差可以安排試作順序。選擇減法合成的聲源時，還應量測週期性，並分別檢查強峰和較弱的頻帶。這些結果描述本批錄音，無法直接推論發聲機制或聽者偏好。','take')
p('資料與方法　Piczak（2015），ESC-50。自相關轉換參考 Boersma（1993）式 4。重建使用 44.1 kHz、2,048 點 Hann 窗、512 點步距、80 Hz–10 kHz 評分頻帶。完整方法、逐檔數據與來源見實驗包。','small')
end(3)
doc='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>同樣推薦減法合成，該用哪種聲源？｜ASAS</title><style>'+style+'</style></head><body>'+''.join(pages)+'</body></html>'
(BASE/'report.html').write_text(doc,encoding='utf-8')
(BASE/'ASAS_mammals_section.md').write_text('\n\n'.join(md)+'\n',encoding='utf-8')
