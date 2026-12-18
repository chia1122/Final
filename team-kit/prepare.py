from pathlib import Path
import csv,json,base64,re,wave,hashlib,io,random,shutil
here=Path(__file__).resolve().parent
src=here.parent
out=here/'work'
listen=out/'01_Listening'
analysis=out/'02_Analysis'
for folder in (listen/'audio',analysis):folder.mkdir(exist_ok=True,parents=True)
def read(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def dump(path,rows):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
KEY=[]; bank=[]; rng=random.Random(7147832)
def test(t,label,file,group,a,b,versions):
    kind={'C':'five','T':'hundred'}.get(t[0],'pair')
    parts=[]
    for m,raw in versions.items():
        ext='mp3' if t[0]=='C' else 'wav'
        if ext=='wav':
            with wave.open(io.BytesIO(raw)) as f:
                assert f.getframerate()==44100 and f.getnchannels()==1 and f.getsampwidth()==2
                assert abs(f.getnframes()/44100-(b-a))<.001
                frames=f.readframes(f.getnframes())
            buf=io.BytesIO()
            with wave.open(buf,'wb') as f:
                f.setparams((1,2,44100,0,'NONE','not compressed'));f.writeframes(frames)
            raw=buf.getvalue()
        target='audio/'+hashlib.sha256(b'asas-v1'+raw).hexdigest()[:16]+'.'+ext
        (listen/target).write_bytes(raw)
        KEY.append(dict(id=t,model=m,file=file,source=file.split('-')[1],audio=target,group=group,condition=label,start_s=a,end_s=b,scale=kind,sha256=hashlib.sha256(raw).hexdigest()))
        if m=='ref': ref=target
        if m!='ref' or t[0]=='T':parts.append(target)
    rng.shuffle(parts)
    bank.append(dict(id=t,kind=kind,ref=ref,items=parts))
crow=src/'crow-experiment'
mp=re.findall(r'<audio data-key="([^"]+)"[^>]*?src="data:audio/mpeg;base64,([^"]+)"',(crow/'ASAS_crow_lite.html').read_text(encoding='utf8'))
assert len(mp)==56
for n,row in enumerate(read(crow/'ASAS_crow_blind_results.csv')[::7]):
    x={('ref' if k=='Original' else k):base64.b64decode(v) for k,v in mp[n*8:n*8+8]}
    assert len(x)==8 and n+1==int(row['組別'])
    test(f'C{n+1:02}',row['情境'],row['原始檔名'],'crow' if n<6 else 'rooster',float(row['起點_秒']),float(row['終點_秒']),x)
mam=src/'mammals-followup'
for r in read(mam/'results/trials.csv'):
    t=r['id'];g=r['group']
    test(t,{'cat':'貓','dog':'狗','pig':'豬','sheep':'羊'}[g]+' · '+('低' if int(t[1:])%2 else '高')+'分位',r['file'],g,0,5,{m:(mam/f'listening_wav/{t}_{m}.wav').read_bytes() for m in ('ref','A8','N24','P24','H12','HY')})
frog=json.JSONDecoder().raw_decode((src/'frog-experiment/listening/ASAS_frog_listening.html').read_text(encoding='utf8').split('window.embedded=')[1])[0]
for i,f in enumerate(('1-15689-A-4','2-52085-B-4','3-71964-B-4'),1):
    test(f'F0{i}',f'青蛙 {i}',f+'.wav','frog',0,5,{m:base64.b64decode(frog[f'{i}-{k}'].split(',')[1]) for m,k in zip(('ref','ADD','SUB'),'rfd')})
for i,r in enumerate(read(src/'chicken-comparison/results/examples.csv'),1):
    test(f'H0{i}',('公雞','母雞')[i-1],r['file'],r['group'],0,5,{m:(src/'chicken-comparison/results'/r['group']/'ABC'/f'{k}.wav').read_bytes() for m,k in zip(('ref','ADD','SUB'),('reference','additive','subtractive'))})
for i,(name,s,a) in enumerate([('4.5kHz','216216',.10),('5kHz','210540',.3),('2.35kHz','216213',.34),('Field','210540',.3)],1):
    test(f'I0{i}','蟋蟀 · '+('5kHz 現場' if name=='Field' else name+' 降噪'),f'5-{s}-A-13.wav','crickets',a,round(a+3,2),{m:(src/'cricket-experiment/synthesis'/f'Cricket_{name}_{k}.wav').read_bytes() for m,k in zip(('ref','ADD','SUB'),('Reference','Additive','Subtractive'))})
assert len(KEY)==131 and len(set(x['audio'] for x in KEY))==131 and len(bank)==24
dump(analysis/'key.csv',KEY)
(here/'bank.json').write_text(json.dumps(bank,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('trials',len(bank),'unique files',len(KEY),'sources',len({r['source'] for r in KEY}))
