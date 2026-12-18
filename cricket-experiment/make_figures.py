"""Render three 16:9 figures from per-file data and measured FFT powers."""
import os
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
from cricket_experiment import (read_csv,read_wav,write_csv,spectra,ranked,
                                OUT,ROOT,H,SR,N,F,DF,W,np)
S=2
INK='#152E50'
GREY='#4D6379'
BLUE='#2354BF'
TEAL='#007967'
AMBER='#B44F16'
GOLD='#F2AB44'
LIGHT='#EEF4FA'
GRID='#D9E2ED'
WHITE='#FFFFFF'
DATA=ROOT/'ASAS_Final_Project_SoundFile'/'crickets'


@lru_cache(None)
def font(pt,b):
    fname=os.environ.get('FONT_TC_BOLD' if b else 'FONT_TC',
                          'C:/Windows/Fonts/msjh'+('bd' if b else '')+'.ttc')
    return ImageFont.truetype(fname,pt*S)


def label(x,y,s,pt=23,c=INK,b=False,an='lm'):
    ft=font(pt,b)
    box=d.textbbox((x*S,y*S),s,font=ft,anchor=an)
    assert min(box[:2])>=0 and box[2]<1600*S and box[3]<900*S,(s,box)
    d.text((x*S,y*S),s,font=ft,fill=c,anchor=an)


def line(x,y,xx,yy,c=GRID,w=1):
    d.line((x*S,y*S,xx*S,yy*S),fill=c,width=int(w*S))


def rect(x,y,xx,yy,c):
    d.rectangle((x*S,y*S,xx*S,yy*S),fill=c)


def dot(x,y,c,r=8):
    d.ellipse(((x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S),fill=c,outline=WHITE,width=2*S)


def base(n,h,sub):
    global im,d
    im=Image.new("RGB",(1600*S,900*S),WHITE)
    d=ImageDraw.Draw(im)
    rect(62,48,73,78,GOLD)
    label(91,62,'ASAS     /     蟋蟀鳴聲再分析',22,BLUE,True)
    label(1538,62,'ESC-50     /     '+n,22,GREY,True,'rm')
    label(60,132,h,46,INK,True)
    label(62,198,sub,26,GREY)


def save(name,foot):
    line(62,806,1538,806)
    label(62,848,foot,22,GREY)
    im.resize((1920,1080),Image.Resampling.LANCZOS).save(OUT/(name+'.png'))


def paired():
    rows=sorted(read_csv(OUT/'per_file.csv'),key=lambda r:(float(r['original']),float(r['residual'])))
    assert len(rows)==40 and sum(float(r['original'])>float(r['residual']) for r in rows)==37
    base('01     選峰順序','同一批蟋蟀錄音，改變選峰順序後，M90 中位數從 20 降至 13',
         '每個直欄代表一段 5 秒錄音。兩種算法共用相同音框、頻率範圍與 90% 能量門檻。')
    X=lambda i:145+23.5*i
    Y=lambda v:708-v*3.84
    rect(X(35)-11,Y(103),X(39)+11,Y(0),'#FFF5E3')
    label(67,268,'M90（頻帶數）',24,INK,True)
    dot(374,268,BLUE)
    label(397,268,'先選原始局部峰',23,BLUE,True)
    dot(700,268,TEAL)
    label(722,268,'每次選剩餘最強格點',23,TEAL,True)
    for v in range(0,101,20):
        line(123,Y(v),1082,Y(v))
        label(106,Y(v),str(v),22,GREY,False,'rm')
    for j,r in enumerate(rows):
        x=X(j)
        a=Y(float(r['original'])); g=Y(float(r['residual']))
        line(x,a,x,g,'#9FB0CB',3)
        dot(x,a,BLUE)
        dot(x,g,TEAL,5 if g-a<12 else 8)
    for i in [0,9,19,29,39]:
        label(X(i),741,str(i+1),21,GREY,False,'mm')
    label(600,777,'錄音排序（依原 M90 由低到高）',21,GREY,False,'mm')
    line(1128,257,1128,763)
    label(1172,293,'37 / 40',47,TEAL,True)
    label(1172,353,'段錄音的 M90 下降，3 段持平',23,INK,True)
    label(1172,404,'逐檔計算，降幅中位數為 2 帶。',22,GREY)
    line(1172,450,1537,450)
    label(1172,510,'5 段極端值',34,AMBER,True)
    label(1172,569,'原本為 91–97，重算後為 2–7。',22,INK)
    label(1172,643,'減法合成票數',24,INK,True)
    label(1172,708,'30 → 24 票',39,BLUE,True)
    save('ASAS_cricket_M90','每檔先取音框中位數。以 480 檔重估 M90 門檻（10 → 9），沿用原 LPC 誤差。票數用於安排試做順序。')


def shoulder():
    name='5-216213-A-13.wav'
    x,_=read_wav(DATA/name)
    idx,_,p,_=spectra(x)
    b=p[idx==195][0]
    frac,k,_=ranked(b)
    greedy,kg,_=ranked(b,False)
    assert len(frac)==97 and len(greedy)==2 and k[-1]==kg[1]
    rows=[]
    for policy,g,cent in [('original',frac,k),('residual',greedy,kg)]:
        for i,j in enumerate(cent):
            rows.append(dict(file=name,frame_1based=196,method=policy,step=i+1,center_Hz=F[j],
                             added_share=g[i]-(g[i-1] if i else 0),captured_share=g[i]))
    write_csv(OUT/'frame196_trace.csv',rows)
    base('02     逐步驗算','同一個音框，為什麼可以算出 97 帶，也可以只要 2 帶？',
         '5-216213-A-13.wav　第 196 框（2.264–2.310 秒）　｜　兩種算法第一步都從 2,369 Hz 開始。')
    label(65,278,'主峰附近的功率分布',28,INK,True)
    label(857,278,'已涵蓋的能量占比',28,INK,True)
    x0=k[0]
    X=lambda j:420+(j-x0)*39
    Y=lambda v:681-v*13.3
    for v in (0,5,10,15,20,25):
        line(130,Y(v),766,Y(v))
        label(114,Y(v),str(v)+'%',20,GREY,False,'rm')
    for j in range(x0-7,x0+9):
        c=BLUE if abs(j-x0)<=2 else TEAL if 3<=j-x0<=5 else '#C5D2E4'
        rect(X(j)-15,Y(100*b[j]/b.sum()),X(j)+15,Y(0),c)
        if j-x0 in (-6,-3,0,3,6):
            label(X(j),712,f'{F[j]:,.0f}',20,GREY,False,'mm')
    label(749,712,'Hz',20,GREY)
    label(X(x0),Y(22.14)-26,'合計 77.88%',23,BLUE,True,'mm')
    label(X(x0+4.8),Y(9)-31,'再加 15.65%',22,TEAL,True,'mm')
    label(79,766,'藍色為第一帶，綠色為第二帶新增的格點。',22,GREY)
    line(811,260,811,770)
    xx=lambda j:937+(j-1)*5.85
    yy=lambda v:681-(v-75)*13.3
    for v in (75,80,85,90,95,100):
        line(929,yy(v),1521,yy(v),GOLD if v==90 else GRID,2 if v==90 else 1)
        label(917,yy(v),str(v)+'%',20,GREY,False,'rm')
    for t in [1,25,50,75,97]:
        label(xx(t),712,str(t),20,GREY,False,'mm')
    for j in range(1,len(frac)):
        line(xx(j),yy(100*frac[j-1]),xx(j+1),yy(100*frac[j]),BLUE,4)
    line(xx(1),yy(greedy[0]*100),xx(2),yy(greedy[1]*100),TEAL,4)
    dot(xx(1),yy(frac[0]*100),BLUE,7)
    dot(xx(2),yy(greedy[1]*100),TEAL,8)
    dot(xx(97),yy(frac[-1]*100),BLUE,8)
    label(969,yy(93.52)-20,'第 2 帶達 93.52%',22,TEAL,True)
    label(1474,yy(93.7)-20,'第 97 帶達 93.70%',22,BLUE,True,'rm')
    label(1468,yy(82),'原法前 96 帶僅達 78.05%',22,BLUE,True,'rm')
    label(1186,766,'依序加入的頻帶數',22,GREY,False,'mm')
    save('ASAS_cricket_frame196','2,433 Hz 位在主峰右側的斜坡上。原法先選了 95 個較小的局部峰，直到最後才納入這段能量。圖左為局部放大。')


def spectrogram():
    base('03     載波與聲景','主峰常在 5 kHz 附近，其他頻率仍會影響 M90',
         '兩段錄音都常在 4.5–5.5 kHz 出現最強峰。圖中顏色越亮，該格點相對於這段錄音的最大功率越高。')
    items={r['file']:r for r in read_csv(OUT/'per_file.csv')}
    colors=np.array([[13,28,54],[24,53,98],[37,91,141],[16,153,159],[100,203,183],[247,218,124],[255,250,225]])
    for j,name in enumerate(['5-210540-A-13.wav','4-163697-A-13.wav']):
        r=items[name]
        x,_=read_wav(DATA/name)
        idx,_,p,_=spectra(x)
        assert len(idx)==427
        x1=124+750*j
        y1=316
        label(x1-52,267,name,27,INK,True)
        label(x1+623,267,'M90   '+r['original'].split('.')[0]+'  →  '+r['residual'].split('.')[0],25,TEAL,True,'rm')
        # Clip each full time range to the nearest STFT bin and nearest frame.
        seconds=np.linspace(0,5,624*S,endpoint=False)
        times=np.clip(np.rint((seconds*SR-N/2)/H).astype(int),0,len(p)-1)
        band=np.clip(np.rint(np.linspace(6500,2500,290*S)/DF).astype(int)-round(F[0]/DF),0,len(F)-1)
        db=10*np.log10(np.maximum(p/p.max(),1e-8))
        spec=db[np.ix_(times,band)].T
        rgb=np.stack([np.interp(spec,np.linspace(-55,0,7),v) for v in colors.T],axis=2)
        im.paste(Image.fromarray(rgb.astype('uint8')),(x1*S,y1*S))
        for f in (6,5.5,5,4.5,4,3):
            yy=y1+(6.5-f)/4*290
            label(x1-11,yy,f'{f:g}',19,GREY,False,'rm')
            if f in (4.5,5.5):
                for a in range(0,624,16):
                    line(x1+a,yy,x1+a+8,yy,WHITE,1)
        label(x1-12,y1-11,'kHz',18,GREY,False,'rm')
        for t in range(6):
            label(x1+624*t/5,634,str(t)+' s' if t==5 else str(t),20,GREY,False,'mm')
        label(x1-29,692,'最強峰落在虛線內的音框',23,GREY)
        label(x1+613,692,f"{float(r['peak_at_5k_rate']):.1%}",29,BLUE,True,'rm')
        label(x1-29,752,'虛線內的能量占比中位數',23,GREY)
        label(x1+613,752,f"{float(r['share_5k']):.1%}",29,TEAL,True,'rm')
    save('ASAS_cricket_5kHz','頻譜圖放大 2.5–6.5 kHz（-55 至 0 dB）。M90 與功率占比均用 80 Hz–10 kHz 計算。原始錄音來自 Sclolex、Znalac。')


def focus():
    name='5-210540-A-13.wav'
    a,b=[r for r in read_csv(OUT/'events.csv') if r['file']==name and r['threshold_dB'] in ('full','-6')]
    assert float(b['original'])==12 and int(b['frames'])==22
    x,_=read_wav(DATA/name)
    idx,_,p,_=spectra(x)
    base('04     片段比較','同一段錄音，5 kHz 鳴聲最強時，主峰更集中',
         '5-210540-A-13.wav　｜　只用 4.5–5.5 kHz 的功率選段，再用原本 80 Hz–10 kHz 的範圍計算 M90。')
    label(65,260,'前 1.5 秒的頻譜',26,INK,True)
    label(945,259,'選段   0.522–0.813 秒',23,TEAL,True,'rm')
    t=np.linspace(0,1.5,813*S,endpoint=False)
    j=np.clip(np.rint((t*SR-N/2)/H).astype(int),0,len(p)-1)
    f=np.rint(np.linspace(6000,3000,358*S)/DF).astype(int)-round(F[0]/DF)
    v=10*np.log10(np.maximum(p/p.max(),1e-8))[np.ix_(j,f)].T
    rgb=np.stack([np.interp(v,np.linspace(-55,0,7),z) for z in np.array([
        [13,28,54],[24,53,98],[37,91,141],[16,153,159],[100,203,183],[247,218,124],[255,250,225]]).T],axis=2)
    im.paste(Image.fromarray(rgb.astype('uint8')),(131*S,321*S))
    for h in (6,5.5,5,4.5,4,3.5,3):
        label(115,321+358*(6-h)/3,f'{h:g}',21,GREY,False,'rm')
    label(113,291,'kHz',18,GREY,False,'rm')
    for s in (0,.25,.5,.75,1,1.25,1.5):
        label(131+s*542,708,f'{s:g}',21,GREY,False,'mm')
    label(535,759,'時間（秒）',21,GREY,False,'mm')
    left,right=[131+542*float(b[k]) for k in ('start_s','end_s')]
    line(left,312,right,312,GOLD,6)
    for pos in [left,right]:
        line(pos,312,pos,679,GOLD,3)
    label(1004,272,'音框中位數與分布',25,INK,True)
    rect(997,319,1542,382,LIGHT)
    label(1010,350,'指標',22,INK,True)
    label(1348,350,'整段 5 秒',22,BLUE,True,'rm')
    label(1520,350,'最強區間',22,TEAL,True,'rm')
    for i,(title,col,fmt) in enumerate([('有效音框','frames',',.0f'),('主峰位置（Hz）','peak_Hz',',.0f'),
                         ('主峰四分位距（Hz）','peak_iqr_Hz',',.0f'),('5 kHz 帶能量占比','share_5k','.1%'),
                         ('原法 M90','original','g'),('改選剩餘最強點','residual','g')]):
        y=413+i*61
        label(1010,y,title,21,INK,i==4)
        for xx,r,c in [(1348,a,BLUE),(1520,b,TEAL)]:
            label(xx,y,format(float(r[col]),fmt),25,c,True,'rm')
        line(997,y+30,1542,y+30)
    save('ASAS_cricket_event','以距該頻帶最強框 6 dB 內的連續音框選段。錄音者 Sclolex 提到現場還有其他夜行生物，這段無法確認為單隻蟋蟀。')


if __name__=='__main__':
    paired()
    shoulder()
    spectrogram()
    focus()

