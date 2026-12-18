"""Build a self-contained Traditional Chinese report. Text is specific to this corpus."""
import base64, json, html
from experiment import HERE,OUT,CASE,TRIO,TONAL,CONTROL,SHOW,load,np
from summarize import cohort,read
from pitch import K
full,clips,_=cohort()
crow=full[full.group=='crow']
rooster=full[full.group=='rooster']
models=read('full_models')
assert len(crow)==len(rooster)==40
assert (crow.M90.median(),rooster.M90.median())==(16,4.5)
assert (crow.vote=='Subtractive').sum()==33
assert len(clips)==69 and clips[clips.kind=='first2'].M90.item()==17

def data(p):
    mime='audio/wav' if p.suffix=='.wav' else 'image/png'
    return 'data:'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode()

def table(head,rows):
    return '<div class="scroll" tabindex="0"><table><thead><tr>'+''.join('<th scope="col">'+str(x)+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr><th scope="row">'+str(r[0])+'</th>'+''.join('<td>'+str(y)+'</td>' for y in r[1:])+'</tr>' for r in rows)+'</tbody></table></div>'

def fig(tag,alt):
    p=OUT/('ASAS_crow_'+tag+'.png')
    return f'<figure><img width="1600" height="900" src="{data(p)}" alt="{alt}"></figure>'

def pct(x):
    return '—' if not np.isfinite(x) else f'{x:.1%}'

def audio():
    examples=[(TRIO,'A','烏鴉全檔 · 5 秒'),(TRIO,'B','單次叫聲 · 1.49–1.91 秒'),
              (TRIO,'C','疑似重疊 · 0.54–1.24 秒'),(TRIO,'D','環境背景 · 3.53–3.80 秒'),
              (CASE,'A','選段翻轉案例 · 5 秒'),(TONAL,'B','諧波清楚的單聲 · 1.11–1.84 秒'),
              (CONTROL,'A','公雞對照 · 5 秒')]
    sets=[]
    for f,kind,label in examples:
        folder=OUT/'audio'/(f[:-4]+'_'+kind)
        sets.append(dict(file=f,label=label+' ｜ '+f,clips={k:data(folder/(k+'.wav')) for k in SHOW}))
    return '<script>const LISTEN = '+json.dumps(sets,ensure_ascii=False)+';</script>\n'+(HERE/'listening.html').read_text('utf-8-sig')

def overview():
    rows=[]
    for label,f in [('烏鴉',crow),('公雞',rooster)]:
        a=(f.vote=='Additive').sum()
        rows.append([label,f'{len(f)} / {f.source.nunique()}',f'{f.M90.median():g}',f'{a} / {40-a}',
                     pct(f.fit_Free2.median()),pct(f.fit_A1.median()),pct(f.fit_A2.median())])
    return table(['類別','檔案 / 來源','M90','加法 / 減法票','自由兩峰','自由五峰','自由十峰'],rows)

def segments():
    rows=[]
    for k,name in zip('ABCD',['完整五秒','單次叫聲','疑似重疊','環境背景']):
        s=crow if k=='A' else clips[clips.kind==k]
        rows.append([k+'　'+name,f'{len(s)} / {s.source.nunique()}',f'{s.M90.median():g}',f'{s.LPC_Error_dB.median():.2f}',
                     pct(s.acf_2048.median()),pct(s.her12_all.median()),pct(s.fit_A2.median()),pct(s.fit_A4.median())])
    return table(['分析區間','檔案 / 來源','M90','LPC 誤差 dB','追蹤率','HER₁₂','自由十峰','十諧波'],rows)

def pairs():
    d=read('paired_summary')
    rows=[]
    for k in 'BCD':
        s=d[d.kind==k].set_index('metric')['median']
        b=read('paired_changes')
        b=b[b.kind==k]
        rows.append([k,f"{b.flip.sum()} / {len(b)}",f"{s.M90:+.2f}",f"{s.LPC_Error_dB:+.2f}",
                     *[f'{100*s[col]:+.2f}' for col in ['acf_2048','her12_all','fit_A2','fit_A4']]])
    return table(['片段減全檔','改票','Δ M90','Δ LPC dB','Δ 追蹤率','Δ HER₁₂','Δ 自由十峰','Δ 十諧波'],rows)

def pitch():
    rows=[]
    for f,name in [(crow,'烏鴉'),(rooster,'公雞')]:
        rows.append([name,pct(f.acf_2048.median()),f'{f.r_2048.median():.3f}',f'{f.acf2048_Hz.median():.1f} ({f.acf2048_Hz.count()})',
                     f'{f.acf2048_iqr_Hz.median():.1f} ({f.acf2048_iqr_Hz.count()})',
                     f'{f.acf2048_diff_Hz.median():.2f} ({f.acf2048_diff_Hz.count()})',f'{f.acf2048_diff_cents.median():.1f}'])
    return table(['類別','追蹤率','自相關 r','f₀ 中位數 Hz','檔內 IQR Hz','相鄰變化 Hz','相鄰變化 音分'],rows)

def windows():
    return table(['窗長','公雞 ACF','烏鴉 ACF','公雞 YIN','烏鴉 YIN','烏鴉 YIN 寬鬆版'],
                 [[f'{n/44.1:.2f} ms']+[pct(f[m+str(n)].median()) for f,m in
                  [(rooster,'acf_'),(crow,'acf_'),(rooster,'yin_'),(crow,'yin_'),(crow,'yin20_')]] for n in [2048,1024,512]])

def her():
    rows=[]
    for k in K:
        col=f'her{k}_'
        sh=f'shift{k}_'
        rows.append([f'{k}',*[pct(f[field].median()) for f,field in [(crow,col+'all'),(crow,sh+'all'),(crow,col+'good'),
                         (crow,sh+'good'),(rooster,col+'all'),(rooster,sh+'all'),(rooster,col+'good')]]])
    return table(['K','烏鴉全部','偏移','烏鴉通過','通過後偏移','公雞全部','偏移','公雞通過'],rows)

def synth(g):
    m=models[models.group==g].groupby('method').median(numeric_only=True)
    rows=[]
    for key,label in zip((*SHOW,'Free8','Fixed10'),('原音','自由五峰','自由十峰','時變五諧波','時變十諧波','白噪音＋LPC','週期脈衝＋LPC','諧波＋濾波噪音','自由八峰','固定十諧波')):
        r=m.loc[key]
        rows.append([key+'　'+label,pct(r.fit),pct(r.fit_rms),f'{r.LSD_dB:.2f}',f'{r.envelope_dB:.2f}',
                     int(r.param_frame) if key!='Original' else '—',f'{r.param_sec:,.1f}' if key!='Original' else '—'])
    return table(['版本','波形解釋率','等 RMS 後','LSD dB','包絡誤差 dB','參數 / 框','參數 / 秒'],rows)

def controls():
    rows=[]
    for label,r in zip(['靜態兩諧波','靜態六諧波','靜態十二諧波','六諧波快速變調','六諧波＋等功率噪音','單獨帶限噪音'],read('synthetic_controls').itertuples()):
        rows.append([label,int(r.M90),pct(r.acf_2048),pct(r.acf_512),pct(r.her12_all),pct(r.shift12_all)])
    return table(['人工訊號','M90','長窗追蹤','短窗追蹤','HER₁₂','偏移對照'],rows)

def annotation():
    rows=[]
    for r in load(HERE/'segments.csv'):
        rows.append([r['file'],r['kind'],r['start_s']+'–'+r['end_s'],html.escape(r['note'])])
    return table(['錄音','組別','秒','標記依據'],rows)

def render():
    content=(HERE/'layout.html').read_text(encoding='utf-8-sig')
    insert={'overview':overview(),'segments':segments(),'pairs':pairs(),'pitch':pitch(),'her':her(),'windows':windows(),
            'controls':controls(),'crow':synth('crow'),'rooster':synth('rooster'),'annotation':annotation(),
            'fig1':fig('segments','同一段烏鴉錄音，前兩秒 M90 為 17，全檔降至 4。'),
            'fig2':fig('pitch','公雞與烏鴉時頻圖、基頻軌跡和三種窗長的追蹤比例。'),
            'fig3':fig('harmonics','不同諧波數的能量曲線與每檔 M90 和 HER 散布圖。'),
            'fig4':fig('synthesis','七組合成方法的波形、頻譜與每秒模型參數對照。'),
            'audio':audio()}
    for key,s in insert.items():
        tag='{{'+key+'}}'
        assert content.count(tag)==1
        content=content.replace(tag,s)
    assert '{{' not in content
    (HERE/'ASAS_crow_experiment.html').write_text(content,'utf-8')

if __name__=='__main__': render()

