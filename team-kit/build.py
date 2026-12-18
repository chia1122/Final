from pathlib import Path
import json,csv,shutil,re
here=Path(__file__).resolve().parent
src=here.parent
out=here/'work'
listen=out/'01_Listening'
analysis=out/'02_Analysis'
lab=out/'03_Lab'
def rows(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvsave(path,rs):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def read(f):return f.read_text(encoding='utf-8')
def js(d):return json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
css=read(src/'mammals-followup/listening_template.html').split('<style>')[1].split('</style>')[0]
def page(t,path,**vals):
    if not (here/t).is_file():return
    s=read(here/t).replace('__CSS__',css)
    for k,v in vals.items():s=s.replace('__'+k+'__',v)
    assert not re.search(r'__[A-Z]{3,}__',s)
    path.write_text(s,encoding='utf-8')
page('blind.html',listen/'index.html',BANK=read(here/'bank.json'))
page('lab_template.html',lab/'index.html',SWEEP=js(rows(lab/'sweep.csv')))
key=rows(analysis/'key.csv')
ms={(x['id'],x['model']):x for x in rows(analysis/'measurements/metrics.csv')}
votes={x['File']:x for x in rows(src/'median-480/recordings.csv')}
cl={ (x['file'],round(float(x['start_s']),3)):x for x in rows(src/'crow-experiment/results/clips.csv') }
titles={'A1':'自由 5 峰','A2':'自由 10 峰','A3':'時變 5 諧波','A4':'時變 10 諧波','S1':'白噪聲 LPC 24','S2':'脈衝 LPC 24','H1':'10 諧波＋殘差 LPC','A8':'自由 8 峰','H12':'12 諧波','N24':'白噪聲 LPC 24','P24':'脈衝 LPC 24','HY':'8 峰＋殘差 LPC','ref':'參考音'}
joined=[]
for x in key:
    i,m=x['id'],x['model']
    metrics=ms[i,m];assert x['sha256']==metrics['sha256']
    title=titles.get(m)
    if m=='ADD':title='自由 '+('8' if i[0]=='I' else '5')+' 峰'
    if m=='SUB':title={'F':'白噪聲 LPC 24＋短窗包絡','I':'白噪聲 LPC 24＋包絡','H':'脈衝與噪聲混合激勵 LPC 24'}[i[0]]
    if i[0]=='T' and m=='ref':title='隱藏原音'
    v=votes[x['file']]; pred=v['Prediction'];scope='完整 5 秒'
    if i in ('C02','C03','C04','C06'):
        v=cl[x['file'],round(float(x['start_s']),3)];pred=v['vote'];scope='對應選段'
    if i[0]=='I':scope='原始 5 秒，非試聽片段'
    joined.append({**x,'name':title,'prior_scope':scope,'M90':v['M90'],'lpc_error_db':v['LPC_Error_dB'],'prior':pred,**{k:metrics[k] for k in ['lsd_db','sc','flatness','tonality','envelope_r','codec']}})
csvsave(analysis/'comparison.csv',joined)
page('analysis.html',analysis/'index.html',DATA=js(joined))
page('start.html',out/'START.html')
print('Built',len(joined),'rows,',sum(p.stat().st_size for p in listen.rglob('*') if p.is_file()))
