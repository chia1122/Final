"""Draw four reproducible 16:9 figures using measured spectra and summary CSVs."""
from experiment import HERE, OUT, CASE, TRIO, TONAL, CONTROL, SR, N, W, HOP, SHOW, np, read_audio
from summarize import read
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
import os

INK,MUTE,LINE,SOFT='#162D4B','#526783','#D4DFEC','#EFF4FA'
TEAL,BLUE,AMBER,ROSE='#007C79','#245BB6','#E29B23','#AE5141'
S=2
@lru_cache(None)
def font(sz,b):
    path=os.getenv('FONT_TC_BOLD' if b else 'FONT_TC','C:/Windows/Fonts/msjh'+('bd' if b else '')+'.ttc')
    return ImageFont.truetype(path,sz*S)

def text(x,y,s,sz=24,fill=INK,b=False,anchor='lm',maxw=None):
    s=str(s)
    f=font(sz,b)
    if maxw:
        while f.getlength(s)>maxw*S and sz>15:
            sz-=1
            f=font(sz,b)
    rect=pen.textbbox((x*S,y*S),s,font=f,anchor=anchor)
    assert rect[0]>=0 and rect[2]<=1600*S and rect[1]>0 and rect[3]<900*S,(s,rect)
    pen.text((x*S,y*S),s,font=f,fill=fill,anchor=anchor)

def line(x,y,x1,y1,c=LINE,w=1):
    pen.line((x*S,y*S,x1*S,y1*S),fill=c,width=int(w*S))

def box(x,y,x1,y1,c):
    pen.rectangle((x*S,y*S,x1*S,y1*S),fill=c)

def dot(x,y,c,r=6,stroke='white'):
    pen.ellipse(((x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S),fill=c,outline=stroke,width=2*S)

def path(xx,yy,c,w=3):
    pen.line([(x*S,y*S) for x,y in zip(xx,yy)],fill=c,width=w*S,joint='curve')

def start(k,tag,title,sub):
    global im,pen
    im=Image.new('RGB',(1600*S,900*S),'white')
    pen=ImageDraw.Draw(im)
    box(64,48,74,73,AMBER)
    text(90,60,f'ASAS    /    {tag}',21,BLUE,True)
    text(1534,60,f'{k:02d}    /    04',21,MUTE,True,'rm')
    text(62,123,title,46,INK,True,maxw=1460)
    text(65,181,sub,25,MUTE,maxw=1460)

def save(stem,foot):
    line(65,802,1535,802)
    text(65,846,foot,22,MUTE,maxw=1468)
    im.resize((1600,900),Image.Resampling.LANCZOS).save(OUT/('ASAS_crow_'+stem+'.png'))

def spec(file,group,x,y,width,height,fmax=4500):
    audio=read_audio(HERE.parent/'ASAS_Final_Project_SoundFile'/group/file)
    # Spectrogram computed at a finer time stride for display only.
    z=np.lib.stride_tricks.sliding_window_view(np.pad(audio,(N//2,N//2)),N)[::196]
    z=z-z.mean(1,keepdims=True)
    m=abs(np.fft.rfft(z*W))[:,:round(fmax*N/SR)+1].T[::-1]
    v=np.clip((20*np.log10(np.maximum(m/m.max(),1e-6))+60)/60,0,1)
    lut=np.array([[9,24,54],[21,58,104],[9,124,137],[76,176,152],[238,207,111],[255,243,202]])
    rgb=np.stack([np.interp(v,np.linspace(0,1,len(lut)),a) for a in lut.T],-1).astype('uint8')
    img=Image.fromarray(rgb).resize((width*S,height*S),Image.Resampling.BILINEAR)
    im.paste(img,(x*S,y*S))
    for khz in [0,2,4]:
        text(x-16,y+height*(1-1000*khz/fmax),khz,20,MUTE,False,'rm')
    for i in range(6):
        text(x+i*width/5,y+height+24,i,20,MUTE,False,'mm')

def case():
    c=read('case_timeline')
    start(1,'選段與投票','同一段錄音，納入低頻為主的後三秒，投票翻轉',CASE+'    /    完整五秒共 427 個有效框，後三秒占 256 框。')
    left,right=142,1062
    xx=left+(right-left)*c.center_s.values/5
    split=left+(right-left)*2/5
    text(63,228,'kHz',19,MUTE,True)
    spec(CASE,'crow',left,242,right-left,207)
    line(split,241,split,449,'#FFD78A',3)
    text(1080,472,'秒',19,MUTE)
    text(left,512,'每框 80–300 Hz 能量占比',23,TEAL,True)
    text(665,512,'每框 M90',23,BLUE,True)
    # Common time axis with two explicitly labeled scales.
    for i in range(3):
        y=744-98*i
        line(left,y,right,y)
        text(left-12,y,f'{50*i}%',20,TEAL,False,'rm')
        text(right+10,y,60*i,20,BLUE)
    path(xx,744-196*c.power_80_300.to_numpy(),TEAL,3)
    assert c.M90.max()<=120
    path(xx,744-196*c.M90.to_numpy()/120,BLUE,2)
    line(split,540,split,746,AMBER,3)
    for i in range(6): text(left+i*(right-left)/5,770,i,20,MUTE,False,'mm')
    text(1080,770,'秒',19,MUTE)
    line(1143,232,1143,763)
    for y,label,num,method,col in [(247,'只分析前 2 秒','17','減法',TEAL),(410,'分析完整 5 秒','4','加法',BLUE)]:
        text(1181,y,label,25,INK,True)
        text(1181,y+65,'M90',23,MUTE,True)
        text(1266,y+61,num,54,col,True)
        text(1511,y+61,method,32,col,True,'rm')
        line(1182,y+120,1514,y+120)
    text(1181,581,'低頻占比中位數',24,INK,True)
    for i,(label,percent) in enumerate([('前 2 秒','13.7%'),('後 3 秒','95.4%')]):
        text(1181,643+70*i,label,25,MUTE)
        text(1511,643+70*i,percent,35,TEAL,True,'rm')
    save('segments','上圖顏色由暗至亮表示由弱至強。低頻占比以 80–10,000 Hz 為分母，按全檔音框中心分段。投票則分別裁切後重算。')

def f0plot():
    f=read('full')
    frames=read('full_frames')
    start(2,'基頻追蹤','縮短分析窗，烏鴉仍只有少數音框通過門檻','左圖白點為通過自相關門檻的基頻估計。右圖每類 40 檔，取逐檔追蹤比例的中位數。')
    for i,(file,g,ttl,col) in enumerate([(CONTROL,'rooster','公雞',BLUE),(TRIO,'crow','烏鴉',TEAL)]):
        y=278+i*278
        text(62,y-30,'kHz',18,MUTE,True)
        text(133,y-30,ttl+'    '+file,23,col,True)
        spec(file,g,133,y,726,177)
        a=frames[(frames.file==file)&(frames.r_2048>=.70)]
        for r in a.itertuples():
            dot(133+726*r.center_s/5,y+177*(1-r.f0_2048/4500),'white',3,'white')
        text(883,y+201,'秒',20,MUTE)
    text(945,245,'自相關係數 ≥ 0.70',25,INK,True)
    for i,(label,color) in enumerate([('公雞',BLUE),('烏鴉',TEAL)]):
        box(1292+i*123,237,1311+i*123,255,color)
        text(1321+i*123,245,label,21,color,True)
    for i,n in enumerate([2048,1024,512]):
        yy=315+i*152
        text(945,yy,f'{n/SR*1000:.2f} ms',22,INK,True)
        for j,(g,color) in enumerate([('rooster',BLUE),('crow',TEAL)]):
            val=f.loc[f.group==g,'acf_'+str(n)].median()
            y=yy+40+j*41
            box(948,y-11,1402,y+11,SOFT)
            box(948,y-11,948+454*val,y+11,color)
            text(1524,y,f'{100*val:.1f}%',25,color,True,'rm')
    save('pitch','搜尋 150–1,000 Hz。三種窗長共用 2,048 點窗選出的有效框中心。時頻圖各自顯示相對峰值 -60 至 0 dB，未通過的音框不標點。')

def herplot():
    f=read('full')
    start(3,'諧波能量占比','烏鴉的頻譜有局部規律，檔案之間差異很大','每個有效框都用候選基頻計算。偏移對照取 0.9 倍及 1.1 倍基頻的平均，諧波頻帶重疊只計一次。')
    a,b=128,730
    c,d=918,1492
    text(69,254,'加入更多諧波後的能量占比',26,INK,True)
    text(857,254,'M90 和前 12 條諧波的能量占比',26,INK,True)
    for left,right in [(a,b),(c,d)]:
        for i in range(5):
            y=696-i*89
            line(left,y,right,y)
            text(left-12,y,f'{i*25}%',19,MUTE,False,'rm')
    ks=np.array([1,2,3,5,8,10,12])
    xp=a+(ks-1)/11*(b-a)
    for x,k in zip(xp,ks):text(x,726,k,20,MUTE,False,'mm')
    text((a+b)/2,769,'諧波數 K',21,MUTE,True,'mm')
    for j,(g,col,label) in enumerate([('rooster',BLUE,'公雞'),('crow',TEAL,'烏鴉'),('crow',ROSE,'烏鴉偏移')]):
        z=f[f.group==g]
        v=np.array([z[('her' if j!=2 else 'shift')+str(k)+'_all'].median() for k in ks])
        path(xp,696-356*v,col,4)
        for x,y in zip(xp,696-356*v):dot(x,y,col,7)
        text(745,696-356*v[-1],f'{100*v[-1]:.1f}%',21,col,True)
        dot(130+j*172,302,col,7)
        text(150+j*172,302,label,21,col,True)
        if j==2:continue
        for r in z.itertuples():
            dot(c+(d-c)*r.M90/42,696-356*r.her12_all,col,7)
    for i in range(5):text(c+(d-c)*(10*i)/42,726,10*i,20,MUTE,False,'mm')
    text((c+d)/2,769,'每檔 M90 中位數',21,MUTE,True,'mm')
    text(920,302,'公雞  ρ = -0.893',21,BLUE,True)
    text(1190,302,'烏鴉  ρ = -0.019',21,TEAL,True)
    save('harmonics','右圖每點代表一個五秒檔。ρ 為 Spearman 等級相關。低可信框仍有候選值，圖中比例不能直接換算成週期性或噪音的占比。')

def synthplot():
    m=read('full_models')
    med=m[m.group=='crow'].groupby('method').median(numeric_only=True)
    start(4,'重建與模型成本','自由十峰最接近原波形，LPC 更能保留頻譜輪廓','烏鴉 40 檔，逐檔指標取中位數。波形解釋率越高越好，頻譜距離和包絡誤差越低越好。')
    for x,t in [(65,'方法'),(421,'波形解釋率'),(825,'頻譜距離 / dB'),(1115,'包絡誤差 / dB'),(1390,'參數 / 秒')]:
        text(x,254,t,23,INK,True)
    line(65,285,1534,285)
    labels=['自由 5 峰','自由 10 峰','時變 5 諧波','時變 10 諧波','白噪音＋LPC','脈衝＋LPC','諧波＋濾波噪音']
    for i,(key,label) in enumerate(zip(SHOW[1:],labels)):
        v=med.loc[key]
        col=BLUE if i<4 else TEAL if i<6 else ROSE
        y=324+i*66
        if i%2==0:box(64,y-29,1535,y+29,'#F5F8FC')
        text(78,y,key,25,col,True)
        text(143,y,label,24,INK,True)
        zero=566
        x=zero+v.fit*150
        box(min(x,zero),y-10,max(x,zero),y+10,col)
        line(zero,y-25,zero,y+25,MUTE,1)
        text(768,y,f'{v.fit:.1%}'.replace('-','-'),22,INK,True,'rm')
        for x,metric,maxval in [(825,v.LSD_dB,35),(1115,v.envelope_dB,18)]:
            box(x,y-9,x+148*metric/maxval,y+9,col)
            text(x+230,y,f'{metric:.2f}',22,INK,True,'rm')
        text(1510,y,f'{v.param_sec:,.0f}',23,INK,True,'rm')
    save('synthesis','噪音與脈衝沒有對齊原相位，波形解釋率可能為負。H1 每框需 46 個參數，S1 需 25 個。聽感仍須盲聽評估。')

if __name__=='__main__':
    case()
    f0plot()
    herplot()
    synthplot()

