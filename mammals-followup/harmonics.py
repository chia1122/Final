"""Harmonic energy on periodic frames, using the same peak and lag limits as compare.py."""
from core import np,SR,N,LO,HI,W,BIN,read_audio,get_frames,write_csv
from pathlib import Path
import csv,sys
HOME=Path(__file__).resolve().parent
def analyze(x,r):
    idx,z,_=get_frames(x)
    k=np.arange(int(np.ceil(SR/1200))-1,int(np.floor(SR/70))+2)
    ac=np.fft.irfft(abs(np.fft.rfft(z,2*N))**2,2*N)[:,k]
    cs=np.c_[np.zeros(len(z)),np.cumsum(z*z,axis=1)]
    ac=ac/np.sqrt(np.maximum(cs[:,N-k]*(cs[:,-1:]-cs[:,k]),1e-30))
    b=ac[:,1:-1]
    rp=np.where((b>=ac[:,:-2])&(b>ac[:,2:]),b,0)
    ok=rp.max(axis=1)>=.7
    assert abs(np.mean(ok)-float(r['acf_pass']))<1e-8
    row=dict(group=r['group'],file=r['file'],periodic_frames=int(sum(ok)),f0_candidate_hz='',strongest_two_of_12='',harm12='',shift12='')
    if sum(ok)<10:return row
    # Use earliest peak at least 90% as high as best for a plausible fundamental.
    i=np.nonzero(ok)[0]
    j=np.argmax(rp[ok]>=.9*rp[ok].max(1,keepdims=True),axis=1)+1
    a,b,c=[ac[i,j+d] for d in (-1,0,1)]
    f0=SR/(k[j]+np.clip(.5*(a-c)/np.minimum(a+c-2*b,-1e-15),-.5,.5))
    p=abs(np.fft.rfft(z[ok]*W))[:,LO:HI+1]**2
    grid=BIN*np.arange(LO,HI+1)
    def harmonic(f):
        half=np.minimum(2*BIN,f0/4)
        return np.asarray([np.sum(p*(abs(grid-h*f[:,None])<=half[:,None]),axis=1) for h in range(1,13)]).T/p.sum(1,keepdims=True)
    v=harmonic(f0)
    row.update(f0_candidate_hz=np.median(f0),strongest_two_of_12=np.median(np.sort(v,axis=1)[:,-2:].sum(1)),harm12=np.median(v.sum(1)),
               shift12=np.median(.5*(harmonic(f0*.9)+harmonic(f0*1.1)).sum(1)))
    return row
def main():
    root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
    with (HOME/'per_file.csv').open(encoding='utf-8-sig') as fp: data=list(csv.DictReader(fp))
    out=[analyze(read_audio(root/'ASAS_Final_Project_SoundFile'/r['group']/r['file']),r) for r in data]
    write_csv(HOME/'harmonics.csv',out)
    for g in ['cat','dog','pig','sheep']:
        rows=[r for r in out if r['group']==g and r['periodic_frames']>=10]
        print(g,len(rows),*[round(float(np.median([r[k] for r in rows])),4) for k in ('f0_candidate_hz','strongest_two_of_12','harm12','shift12')])
if __name__=='__main__':main()
