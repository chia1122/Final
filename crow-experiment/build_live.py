"""Build an offline crow listening extension. Run from the existing experiment folder."""
from pathlib import Path
import base64, json, zlib, hashlib
import core
from experiment import OUT, HERE, load, read_audio, SR, N, W, HOP, get_frames, track_peaks, np, CASE, TRIO, CONTROL, TONAL
from pitch import autocorrelation,center

def b64(x):
    return base64.b64encode(x.tobytes()).decode('ascii')

def source(name):
    return (HERE/name).read_text('utf-8-sig')

def pack():
    base=HERE.parent/'ASAS_Final_Project_SoundFile'
    rows={(r['file'],r['kind']):r for p in ('full.csv','clips.csv') for r in load(OUT/p)}
    names=['烏鴉全檔','單次叫聲','疑似重疊','環境背景','低頻背景明顯','諧波清楚的單聲','公雞對照']
    raw={}
    items=[]
    for i,(filename,kind) in enumerate(zip([TRIO]*4+[CASE,TONAL,CONTROL],'ABCDABA')):
        r=rows[filename,kind]
        a,b=map(float,(r['start_s'],r['end_s']))
        x=read_audio(base/r['group']/filename)
        if filename not in raw:
            # The same PCM block is referenced by all excerpts of a recording.
            offset=round(a*SR)
            raw[filename]={'origin':offset,'pcm':b64((x[offset:round(b*SR)]*32768).astype('<i2'))}
        x=x[round(a*SR):round(b*SR)]
        idx,z,_=get_frames(x)
        assert len(idx)==int(r['active'])
        f0,_=autocorrelation(center(z,N))
        p=abs(np.fft.rfft(z*W,axis=1))**2
        core.KSET=(1,2,3,5,8,10,32)
        peaks=track_peaks(p,np.array([core.ranked_bands(y)[2] for y in p]))
        features=np.column_stack([idx*HOP,f0,peaks]).astype('<f4')
        seed=zlib.crc32(f'{filename}/{kind}'.encode())
        noise=np.random.default_rng(seed).standard_normal(len(x)+N)
        # Fixed realization of excitation across orders. Keep active spans only.
        used=np.zeros(len(noise),bool)
        for pos in idx*HOP:used[pos:pos+N*2]=True
        noise=noise[used]
        noise/=max(abs(noise))
        items.append(dict(file=filename,label=names[i],a=a,b=b,kind=kind,start=round(a*SR)-raw[filename]['origin'],
                         size=len(x),m90=float(r['M90']),acf=round(float(r['acf_2048'])*100,1),
                         data=b64(features),noise=b64(np.rint(noise*32767).astype('<i2'))))
    return json.dumps({'raw':raw,'items':items},ensure_ascii=False,separators=(',',':'))

def build():
    data=pack()
    lite=source('ASAS_crow_lite.html')
    assert 'const LISTEN = ' in lite and '<body>' in lite and 'id="lab"' in lite
    engine=source('live_engine.js').replace('/* DSP */',source('live_add.js')+'\n'+source('live_lpc.js'))
    markup=source('live_panel.html').replace('/* STYLES */',source('live_styles.css'))
    panel='<div id="studio"></div><template id="studio-ui">'+markup+'</template>'
    panel+='<script type="application/json" id="studio-data">'+data+'</script>'
    panel+='<script>\n(()=>{\n"use strict";\n'+engine+'\n'+source('live_spectrum.js')+'\n'+source('live_player.js')+'\n})();\n</script>'
    head,body=lite.split('<body>',1)
    body=body.split('</body>')[0]
    head=head.split('<title>')[0]+'<title>烏鴉合成試聽室 · ASAS</title>'+head.split('</title>',1)[1]
    head=head.replace('</head>','''<style>
    html{background:#f2f5f9}body:before{display:none}body{margin:0}
    #paper{background:white; color:#162d4b;color-scheme:light}
    #paper .back-studio{position:sticky;top:0;z-index:8;background:#112844;color:white;text-align:center;padding:8px}
    .back-studio button{background:transparent;font:600 15px/1.6 "Segoe UI","Microsoft JhengHei",sans-serif;
    color:white;cursor:pointer;border:1px solid #7292ac;border-radius:6px;padding:5px 13px}
    @media print{#studio,.back-studio{display:none!important}#paper[hidden]{display:block!important}}
    </style></head>''')
    message='<noscript>請下載這份 HTML，再以 Chrome 或 Edge 開啟。合成控制需要 JavaScript。</noscript>'
    result=head+'<body>'+message+panel+'<div id="paper" hidden><div class="back-studio"><button id="return-studio">← 返回即時合成試聽室</button></div>'+body+'</div></body></html>'
    (HERE/'ASAS_crow_live.html').write_text(result,encoding='utf-8',newline='\n')
    print('Total bytes',len(result.encode('utf8')),'sound data',len(data))
    # Lightweight alternative for devices with restrictive preview limits.
    tiny=json.loads(data)
    tiny['items']=tiny['items'][:4]
    filename=tiny['items'][0]['file']
    assert all(s['file']==filename for s in tiny['items'])
    tiny['raw']={filename:tiny['raw'][filename]}
    mini=panel.replace(data,json.dumps(tiny,ensure_ascii=False,separators=(',',':')))
    mini=mini.replace('id="report"','id="report" hidden').replace('id="blind"','id="blind" hidden')
    mini=mini.replace('ASAS　/　SOUND SYNTHESIS','ASAS　/　輕量版')
    mini=mini.split('<a target="_blank" rel="noreferrer" href="https://freesound.org/people/inchadney/')[0].rstrip('、 \n')+'。本頁包含裁切、調整增益與重建音訊。</p>'+mini[mini.index('</details>'):]
    mini=mini.replace('試聽頁重新合成的 PCM 與原盲聽 MP3 會有編碼和增益差異。','本版保留前四組的所有合成控制與預設。重新合成的 PCM 與盲聽 MP3 有編碼和增益差異。')
    mhead='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>烏鴉合成試聽室 · 輕量版</title><style>body{margin:0}</style></head>'
    short=mhead+'<body>'+message+mini+'</body></html>'
    assert short.count('<script')==short.count('</script>')==2 and 'inchadney' not in short
    (HERE/'ASAS_crow_live_mini.html').write_text(short,encoding='utf-8',newline='\n')
    print('Mini bytes',len(short.encode('utf8')))

if __name__=='__main__':build()

