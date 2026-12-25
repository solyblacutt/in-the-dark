import numpy as np, subprocess, sys
SR=22050
f,c=sys.argv[1],float(sys.argv[2])
raw=subprocess.run(['ffmpeg','-v','error','-ss',str(max(0,c-3)),'-t','5','-i',f,'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
x=np.frombuffer(raw,np.float32); h=int(SR*0.05)
e=np.array([np.sqrt(np.mean(x[i:i+h]**2)) for i in range(0,len(x)-h,h)])
d=np.diff(np.log(e+1e-4)); i=int(np.argmax(d[:int(4/0.05)]))
print('%.2f'%(max(0,c-3)+(i+1)*0.05-0.1))
