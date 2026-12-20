import sherpa_onnx,wave,numpy as np,json
# Model: github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-base.tar.bz2
d='asr/sherpa-onnx-whisper-base/'
rec=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=d+'base-encoder.onnx',decoder=d+'base-decoder.onnx',tokens=d+'base-tokens.txt',language='es',task='transcribe',num_threads=2)
w=wave.open('kf/full.wav'); x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
hop=160; e=np.array([np.sqrt((x[i*hop:(i+1)*hop]**2).mean()) for i in range(len(x)//hop)]); db=20*np.log10(e+1e-6)
sp=db>-36
# close small gaps <0.12s, find pauses >=0.22s
sp=np.convolve(sp.astype(float),np.ones(13),'same')>0
chunks=[];i=0;n=len(sp)
while i<n:
    if sp[i]:
        j=i
        while j<n and sp[j]: j+=1
        chunks.append([i/100,j/100]); i=j
    else: i+=1
# merge chunks with tiny gaps and min length
m=[]
for c in chunks:
    if m and (c[0]-m[-1][1]<0.18 or m[-1][1]-m[-1][0]<0.6): m[-1][1]=c[1]
    else: m.append(c)
out=[]
for a,b in m:
    s=rec.create_stream(); s.accept_waveform(16000,x[max(0,int((a-0.05)*16000)):int((b+0.05)*16000)]); rec.decode_stream(s)
    out.append((a,b,s.result.text.strip())); print('%.2f-%.2f %s'%(a,b,s.result.text.strip()))
json.dump(out,open('kf/chunks.json','w'))
