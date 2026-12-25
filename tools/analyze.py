import numpy as np, subprocess, sys
SR=22050; HOP=0.5
def load(f):
    raw=subprocess.run(['ffmpeg','-v','error','-i',f,'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(raw,np.float32)
def feats(x):
    n=int(SR*HOP); N=len(x)//n; win=np.hanning(4096)
    fr=np.fft.rfftfreq(4096,1/SR); valid=(fr>60)&(fr<4000)
    pc=(np.round(12*np.log2(fr[valid]/440))%12).astype(int)
    C=np.zeros((N,12)); E=np.zeros(N)
    for i in range(N):
        seg=x[i*n:i*n+4096]
        if len(seg)<4096: seg=np.pad(seg,(0,4096-len(seg)))
        sp=np.abs(np.fft.rfft(seg*win))[valid]
        np.add.at(C[i],pc,sp**2)
        E[i]=np.sqrt(np.mean(x[i*n:(i+1)*n]**2)+1e-12)
    C=C/ (np.linalg.norm(C,axis=1,keepdims=True)+1e-9)
    return C,E
def best(f,L):
    x=load(f); C,E=feats(x); N=len(E); w=int(L/HOP)
    # smooth chroma over 2 s for robustness
    k=4; Cs=np.array([C[max(0,i-k):i+k+1].mean(0) for i in range(N)]); Cs/=np.linalg.norm(Cs,axis=1,keepdims=True)+1e-9
    S=Cs@Cs.T
    En=E/E.max()
    scores=[]
    for s in range(0,N-w):
        # repetition: best diagonal match of this window elsewhere (non-overlapping)
        rep=0
        for o in range(0,N-w):
            if abs(o-s)<w: continue
            d=np.mean([S[s+j,o+j] for j in range(0,w,2)])
            rep=max(rep,d)
        en=En[s:s+w].mean()
        scores.append((rep*0.6+en*0.4,rep,en,s*HOP))
    scores.sort(reverse=True)
    print(f.split('/')[-1][:40], 'dur %.0f'%(N*HOP))
    for sc in scores[:6]: print('  start %6.1f  score %.3f rep %.3f energy %.3f'%(sc[3],sc[0],sc[1],sc[2]))
    # energy profile every 5s
    print('  energy/5s:', ' '.join('%d:%.2f'%(i*5, En[i*10:(i+1)*10].mean()) for i in range(N//10)))
best(sys.argv[1], float(sys.argv[2]))
