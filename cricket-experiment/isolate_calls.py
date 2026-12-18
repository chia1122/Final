"""Listening examples only. No alteration to the M90 experiment or original audio.
Windows and Linux, numpy>=1.24. Run with original ASAS audio directory present.
"""
import numpy as np
from pathlib import Path
import wave
from cricket_experiment import SR,ROOT,HERE,read_wav

SRC=ROOT/'ASAS_Final_Project_SoundFile'/'crickets'
DEST=HERE/'listening'
DEST.mkdir(exist_ok=True)
credit='RSilveira_88 on Freesound | CC BY 4.0 https://creativecommons.org/licenses/by/4.0/'
esc='ESC-50 excerpt by K. Piczak, CC BY-NC | https://github.com/karolpiczak/ESC-50'
sources={
    '216216':credit+' | Crickets_01.wav https://freesound.org/people/RSilveira_88/sounds/216216/',
    '216213':credit+' | Crickets_04.wav https://freesound.org/people/RSilveira_88/sounds/216213/',
    '210540':'Sclolex on Freesound | CC0 | crickets.wav https://freesound.org/people/Sclolex/sounds/210540/'
}

def source(k):
    return read_wav(SRC/f'5-{k}-A-13.wav')[0]

def step(x):
    return .5-.5*np.cos(np.pi*np.clip(x,0,1))

def band(f,l,r,t):
    return step((f-l+t)/t)*step((r+t-f)/t)

def filter_audio(x, passbands):
    n=8192
    z=np.pad(x,n)
    f=np.fft.rfftfreq(len(z),1/SR)
    response=sum(band(f,*p) for p in passbands)
    return np.fft.irfft(np.fft.rfft(z)*response,n=len(z))[n:-n]

def smooth(x,width):
    w=np.hanning(width)
    return np.convolve(x,w/w.sum(),'same')

def fade(x,sec=.014):
    y=x.copy()
    a=step(np.linspace(0,1,round(SR*sec)))
    y[:len(a)]*=a
    y[-len(a):]*=a[::-1]
    return y

def clean_chirps(k,start,stop,bands):
    x=source(k)
    y=filter_audio(x,bands)
    # 7ms power and 6ms gain smoothing. Preserve natural intrapulse phase and envelope.
    level=10*np.log10(np.maximum(1e-12,smooth(y**2,309)))
    level-=np.percentile(level,99.5)
    gain=smooth(.02+.98*step((level+43)/21),265)
    y=fade((y*gain)[round(start*SR):round(stop*SR)])
    return .245*y/np.max(np.abs(y))

def isolate_5k(x):
    # Use the short-time phase of the field recording. Restrict attention to
    # 4.8–5.15 kHz, tapering to zero at 4.65 and 5.30 kHz.
    n,hop=1024,128
    a=np.pad(x,n,mode='reflect')
    w=np.hanning(n)
    f=np.fft.rfftfreq(n,1/SR)
    z=np.lib.stride_tricks.sliding_window_view(a,n)[::hop]
    spec=np.fft.rfft(z*w,axis=1)
    p=np.abs(spec)**2
    envelope=band(f,4800,5150,150)
    core=(p*envelope**2).sum(axis=1)
    floor=np.median(p[core<=np.percentile(core,20)],axis=0)/np.log(2)
    # Smooth the local power in time & frequency before a soft Wiener-like mask.
    def blur(p,axis,length):
        return np.apply_along_axis(smooth,axis,p,length)
    power=blur(blur(p,0,9),1,5)
    noise=smooth(floor,5)
    soft=power/(power+2.1*noise+1e-15)
    gate=step((10*np.log10(smooth(core,19)/np.percentile(core,20)+1e-10)-1.5)/8.0)
    m=envelope[None,:]*soft**1.4*(.035+.965*gate[:,None])
    cleaned=np.fft.irfft(spec*m,axis=1)*w
    out=np.zeros_like(a)
    weight=np.zeros_like(a)
    for j,frame in enumerate(cleaned):
        out[j*hop:j*hop+n]+=frame
        weight[j*hop:j*hop+n]+=w*w
    return fade((out/np.maximum(weight,1e-8))[n:-n])

def info_chunk(tag,b):
    return tag+len(b).to_bytes(4,'little')+b+b'\x00'*(len(b)%2)

def save(name,y,key,desc):
    assert np.max(np.abs(y))<.9 and np.isfinite(y).all()
    file=DEST/(name+'.wav')
    pcm=np.rint(y*32767).astype('<i2').tobytes()
    with wave.open(str(file),'wb') as w:
        w.setparams((1,2,SR,0,'NONE','not compressed'))
        w.writeframes(pcm)
    # Carry the original recording credit in the audio itself.
    attrs={b'INAM':name,b'IART':sources[key],b'ICOP':esc,b'ICMT':f'5-{key}-A-13.wav | {desc}'}
    metadata=info_chunk(b'LIST',b'INFO'+b''.join(info_chunk(t,v.encode('ascii')+b'\x00') for t,v in attrs.items()))
    obj=file.read_bytes()+metadata
    file.write_bytes(obj[:4]+(len(obj)-8).to_bytes(4,'little')+obj[8:])
    with wave.open(str(file),'rb') as w:
        assert w.getnframes()==len(y) and w.getframerate()==SR
        assert w.readframes(w.getnframes())==pcm
    spec=abs(np.fft.rfft(y))**2
    print(file.name,'seconds',len(y)/SR,'peak Hz',round(spec.argmax()*SR/len(y)),
          'peak dBFS',round(20*np.log10(abs(y).max()),1),'rms dBFS',round(10*np.log10(np.mean(y*y)),1))

def main():
    a=clean_chirps('216216',.10,4.90,[(4110,4830,160),(8240,9580,240)])
    b=clean_chirps('216213',.34,4.56,[(2050,2640,180),(4230,5100,200)])
    x=source('210540')
    y=isolate_5k(x)
    g=.26/max(np.max(abs(x)),np.max(abs(y)))
    ab=np.r_[fade(x)*g,np.zeros(round(.6*SR)),y*g]
    save('Cricket_4.5kHz',a,'216216','0.10-4.90 s. Main band and synchronous upper partial retained. Soft gate, level and fades.')
    save('Cricket_2.35kHz',b,'216213','0.34-4.56 s. Main band and upper partial retained. Soft gate, level and fades.')
    save('Cricket_5kHz',g*y,'210540','5 seconds. Soft frequency-time mask for the ca. 5 kHz pulses. Level and fades.')
    save('Cricket_5kHz_AB',ab,'210540','0-5 s field recording, 5.6-10.6 s isolated around 5 kHz. Same gain and end fades.')
    # Compare the activity of the target versus off-pulse frames at equal gain.
    bandx=filter_audio(x,[(4800,5150,150)])
    def energy(h):return np.mean(h.reshape(-1,882)**2,axis=1)
    activity=energy(bandx)
    for q in [activity>=np.percentile(activity,80),activity<=np.percentile(activity,20)]:
        print('target power change dB',round(10*np.log10(energy(y)[q].sum()/activity[q].sum()),2))
    print('pulse group counts')
    for z in [a,b,y]:
        l=energy(z)
        mask=np.flatnonzero(l>l.max()*.016)
        groups=np.split(mask,np.flatnonzero(np.diff(mask)>4)+1)
        print([(float(j.min()/50),float((j.max()+1)/50)) for j in groups if len(j)>=2])

if __name__=='__main__':
    main()

