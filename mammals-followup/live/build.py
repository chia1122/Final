"""Bundle both mammal listening tools. Re-run pack.py first when recordings change."""
import csv,html,json,sys
from pathlib import Path
D=Path(__file__).resolve().parent
PREV=D.parent.parent/'crow-experiment'
def part(name,base=D):
    return (base/name).read_text(encoding='utf-8-sig')
def esc(s):return html.escape(s,quote=True)
marks={
'cat':'''<path d="M5 13 4.5 4l8 4.4a22 22 0 0 1 7 0l8-4.4-.5 9a9.5 9.5 0 0 1 1.4 5.2c0 6-5.5 10-12.4 10s-12.4-4-12.4-10A9.5 9.5 0 0 1 5 13Z"/><path d="M10.6 15.8v1.8m10.8-1.8v1.8M14.8 20h2.4L16 21.5Zm-6 .5L2 19.4m7 3L3 24m20.2-3.5 6.8-1.1m-7 3 6 1.6M13 23.3q1.5 1.1 3-1 1.5 2.1 3 1"/>''',
'dog':'''<path d="M8 9q1-4 8-4t8 4l2 10c1 6-4.5 9-10 9S5 25 6 19ZM8 8Q5 6 2 14q-2 6 4.2 6M24 8q3-2 6 6 2 6-4.2 6"/><path d="M11.5 14v1.7m9-1.7v1.7M14 19h4q0 2-2 2t-2-2m2 2v1.5m-3.5 0q1.8 2 3.5 0 1.7 2 3.5 0"/>''',
'pig':'''<path d="M7.5 10Q3 11 3 4.2 10 3 12 7m8 0q2-4 9-2.8Q29 11 24.5 10M4 17Q4 6.9 16 6.9T28 17q0 11-12 11T4 17Z"/><path d="M10.8 14v1.2M21.2 14v1.2M10 21q0-4 6-4t6 4-6 4-6-4m4-.6v1.1m4-1.1v1.1"/>''',
'sheep':'''<path d="M8 13Q3 8 9 6q2-5 7-2 5-3 7 2 6 2 1 7-2 3-5 1-3 3-6 0-3 2-5-1Zm0-1Q4 11 1.5 16q2 5 6.8 2M24 12q4-1 6.5 4-2 5-6.8 2M8 14q0 14 8 14t8-14"/><path d="M12.4 18v1.2m7.2-1.2v1.2M14.6 23l1.4 1 1.4-1M16 24v1.7"/>'''
}
def build(version):
    mini=version=='mini'
    bundle=json.loads(part(version+'.json'))
    with (D.parent/'results'/'trials.csv').open(encoding='utf-8-sig') as f:
        trials={r['id']:r for r in csv.DictReader(f)}
    nav=[];credits=[]
    for group in marks:
        items=[it for it in bundle['items'] if it['group']==group]
        name=items[0]['label']
        badge='<svg aria-hidden="true" viewBox="0 0 32 32" width="30" height="30" fill="none" stroke="currentColor" stroke-width="1.72" stroke-linecap="round" stroke-linejoin="round">'+marks[group]+'</svg>'
        nav.append(f'<div class="animal" data-animal="{group}" role="group" aria-label="{name}"><button class="pickanimal" aria-label="選擇{name}的錄音" data-first="{items[0]["id"]}">{badge}<b>{name}</b></button><div class="takes">')
        for it in items:
            it['target']=10**(float(trials[it['id']]['rms_dbfs'])/20) if not mini else 10**(-23/20)
            nav.append(f'<button data-id="{it["id"]}" aria-label="{name} {it["id"]}" title="{name} · {it["file"]}">{it["id"]}</button>')
            credits.append(f'<span>{name} {it["id"]}　<a href="{esc(it["url"])}" target="_blank" rel="noopener noreferrer">{esc(it["author"])}</a>（{esc(it["license"])}）</span>')
        nav.append('</div></div>')
    data=json.dumps(bundle,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    engine=part('engine.js').replace('/* DSP */',part('live_add.js',PREV)+'\n'+part('live_lpc.js',PREV))
    js=engine+'\n'+part('live_spectrum.js',PREV).replace('crowSpectrum','meanSpectrum')+'\n'+part('player.js')
    css=part('live_styles.css',PREV)+'\n'+part('studio.css')
    markup=part('panel.html').replace('/* STYLES */',css)
    about='每種動物一段 1.2 秒節錄，取自最響半秒附近，已重新分框及分析。預設參數與全長版相同，片段的結果會有所差異。' if mini else '這八段 5 秒原音與哺乳類盲聽採用相同檔案和題號，使用第一次合成的噪聲種子。'
    for key,val in {'ANIMALS':''.join(nav),'CREDITS':''.join(credits),'ABOUT':about,'VERSION':('輕量版　4 段 × 1.2 秒' if mini else '完整版　8 段 × 5 秒'),'PRESETS':('快速預設' if mini else '盲聽預設')}.items():
        assert markup.count('__'+key+'__')==1
        markup=markup.replace('__'+key+'__',val)
    markup=markup.replace('頻譜圖顯示','波形以平方根壓縮振幅，便於看清弱音。頻譜圖顯示')
    title='動物叫聲合成試聽室 · ASAS'+(' 輕量版' if mini else '')
    pre='''<!doctype html><html lang="zh-Hant-TW"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+title+'''</title><style>body{margin:0;background:#f1f5f8;font:16px/1.6 "Segoe UI","Microsoft JhengHei",sans-serif}#open-tip{max-width:560px;margin:10vh auto;padding:32px;color:#173049}</style></head><body><div id="studio"><div id="open-tip"><b>動物叫聲合成試聽室</b><p>請下載完整 HTML，再用 Chrome 或 Edge 開啟。試聽控制需要 JavaScript 和瀏覽器音訊功能。</p></div></div>'''
    contents=pre+'<template id="studio-ui">'+markup+'</template><script id="studio-data" type="application/json">'+data+'</script>\n<script>\n(()=>{\n"use strict";\n'+js+'\n})();\n</script></body></html>'
    assert contents.count('<script')==contents.count('</script>')==2 and '烏鴉' not in contents
    target=D.parent/('ASAS_mammals_live'+('_mini' if mini else '')+'.html')
    target.write_text(contents,encoding='utf-8',newline='\n')
    print(target.name,target.stat().st_size)
if __name__=='__main__':
    build('full')
    build('mini')
