"""Regenerate the self-contained offline test from the eight anonymous trials."""
from experiment import BASE,OUT,WAV,rows,read_audio,SR,write_csv,np
import json,base64,html
from urllib.parse import quote
CREDITS={'259169':('xtrgamr','CC-BY'),'56380':('oliver eye','CC-Sampling+'),
         '122104':('rickyjezz','CC0'),'30344':('ronfont','CC-BY'),
         '208757':('felix.blume','CC0'),'260640':('TheAcidRomance','CC0'),
         '61635':('Andune','CC-BY'),'49409':('dobroide','CC-BY')}
def main():
    data=[]; refs=[]; credits=[]
    for item in rows(OUT/'trials.csv'):
        cand={k:item[k] for k in ('id','group','file')}
        audio={}
        levels=[]
        for model in ('ref','A8','N24','P24','H12','HY'):
            p=WAV/f"{item['id']}_{model}.wav"
            x=read_audio(p)
            assert len(x)==5*SR and 0<np.max(abs(x))<=.901
            levels.append(10*np.log10(np.mean(x*x)))
            audio[model]='data:audio/wav;base64,'+base64.b64encode(p.read_bytes()).decode()
        assert np.ptp(levels)<.01
        cand['audio']=audio
        data.append(cand)
        src=item['source']
        auth,license=CREDITS[src]
        url=f'https://freesound.org/people/{quote(auth)}/sounds/{src}/'
        credits.append(dict(file=item['file'],source=src,author=auth,original_license=license,url=url))
        refs.append(f'<a href="{url}" target="_blank" rel="noopener">{html.escape(auth)} #{src}</a>（{license}）')
    assert len(data)==8
    write_csv(OUT/'credits.csv',credits)
    note='<details class="note" style="margin-top:16px"><summary>錄音來源與使用說明</summary><p>Karol J. Piczak，<a target="_blank" rel="noopener" href="https://github.com/karolpiczak/ESC-50/blob/master/LICENSE">ESC-50 逐檔來源及授權</a>。本實驗調整增益與淡入淡出，另製作五種合成版本，供課堂研究比較。原始錄音來自 Freesound。</p><p style="margin:8px 0">'+ '、'.join(sorted(refs))+'。</p></details>'
    template=(BASE/'listening_template.html').read_text(encoding='utf-8')
    assert template.count('__STIMULI_JSON__')==1 and template.count('</main>')==1
    page=template.replace('</main>',note+'\n</main>').replace('__STIMULI_JSON__',json.dumps(data,separators=(',',':')))
    (BASE/'ASAS_mammals_blind.html').write_text(page,encoding='utf-8')
    print(len(page),'characters, 48 PCM signals at 44100 Hz, 8 trials checked')
if __name__=='__main__':main()
