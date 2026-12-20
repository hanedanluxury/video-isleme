import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from h import F
import cv2,numpy as np,subprocess,re
from PIL import Image,ImageDraw
W,H=1080,1920; FPS=30
EM=(12,96,78); MINT=(168,230,207); DEEP=(4,40,32)
SRC='kavlak_espanol_seslendirme.mp4'
segs=[(0.10,3.79,"Proteger de verdad a un hijo, es proteger su vida en el más allá."),
(4.87,10.19,"Lo que tenga en este mundo no es tan importante. Importa, pero no en comparación con el más allá."),
(10.50,17.42,"Si pierde su vida en el más allá, ¿qué bien de este mundo podrá compensarlo?"),
(20.69,27.80,"Aunque llegara a ser pachá, ¿valdría la pena si acaba en el infierno? No. Si la compasión de los padres va por el buen camino,"),
(28.00,33.24,"si los padres muestran compasión dentro de la fe y del islam,"),
(33.50,40.16,"si los padres de verdad aman a su hijo, si de verdad le tienen compasión, que piensen en su vida en el más allá."),
(42.37,48.52,"La vida en este mundo, de una forma u otra, se acaba en unos 60 años.")]
db=np.load('kf/db.npy'); thr=-40
def tidx(t): return min(len(db)-1,int(t*100))
words=[]  # (start,end,text,seg)
for si,(a,b,txt) in enumerate(segs):
    ws=txt.split()
    act=np.array([db[tidx(a+k/100)]>thr for k in range(int((b-a)*100))])
    act=np.convolve(act.astype(float),np.ones(7)/7,'same')>0.3
    if act.sum()<5: act[:]=True
    cum=np.cumsum(act); tot=cum[-1]
    wl=np.array([len(w)+1.5 for w in ws],float); edges=np.concatenate([[0],np.cumsum(wl)])/wl.sum()*tot
    st=[a+np.searchsorted(cum,e,side='left')/100 for e in edges[:-1]]
    st=[max(a,s-0.06) for s in st]
    for i,w in enumerate(ws):
        en=st[i+1] if i+1<len(ws) else b
        words.append([st[i],en,w,si])
# group into display chunks
STOP={'en','el','la','de','a','su','que','y','los','las','un','una','si','del','no','se','lo','le','es','tu','al','por','con'}
phr=[];cur=[]
for i,w in enumerate(words):
    cur.append(i)
    last=i==len(words)-1
    br=bool(re.search(r'[,.?!;]$',w[2])) or last or (words[i+1][3]!=w[3] and segs[words[i+1][3]][0]-segs[w[3]][1]>0.3)
    if br: phr.append(cur);cur=[]
groups=[]
for p in phr:
    L=lambda ids:len(' '.join(words[j][2] for j in ids))
    if L(p)<=30: groups.append(p);continue
    n=int(np.ceil(L(p)/28)); target=L(p)/n
    ch=[];c=[]
    for j in p:
        c.append(j)
        if L(c)>=target and len(ch)<n-1:
            while len(c)>1 and words[c[-1]][2].lower().strip('¿¡') in STOP:
                c.pop()
            ch.append(c); c=[x for x in p if x>c[-1] and x<=j]
    ch.append(c)
    # fix: rebuild contiguous
    out=[];k=0
    for c in ch:
        if c: out.append(c)
    groups+=out
# sanity: ensure all words covered in order
flat=[j for g in groups for j in g]; assert flat==list(range(len(words))),flat
# merge very short groups
def gdur(g): 
    return words[g[-1]][1]-words[g[0]][0]
def glen(g): return len(' '.join(words[j][2] for j in g))
changed=True
while changed:
    changed=False
    for gi,g in enumerate(groups):
        if gdur(g)<0.6 and len(groups)>1:
            if gi+1<len(groups) and glen(g+groups[gi+1])<=36 and words[groups[gi+1][0]][3]==words[g[0]][3]:
                groups[gi:gi+2]=[g+groups[gi+1]]; changed=True; break
            if gi>0 and glen(groups[gi-1]+g)<=36 and words[groups[gi-1][0]][3]==words[g[0]][3]:
                groups[gi-1:gi+1]=[groups[gi-1]+g]; changed=True; break
# group time ranges
gt=[]
for gi,g in enumerate(groups):
    s=words[g[0]][0]
    e=words[groups[gi+1][0]][0] if gi+1<len(groups) else words[g[-1]][1]
    e=min(e,words[g[-1]][1]+0.6) if gi+1<len(groups) else e
    gt.append((s,e))
fc=F('Baloo-XB',84); sp=fc.getlength(' ')
BAND_Y=1220; BH=360
def render_caption(g,act):
    im=Image.new('RGBA',(W,BH),(0,0,0,0)); d=ImageDraw.Draw(im)
    ws=[words[j][2] for j in g]; maxw=820
    full=sum(fc.getlength(x) for x in ws)+sp*(len(ws)-1)
    if full<=maxw: lines=[list(range(len(ws)))]
    else:
        best=None
        for cut in range(1,len(ws)):
            w1=sum(fc.getlength(x) for x in ws[:cut])+sp*(cut-1); w2=full-w1-sp
            pen=max(w1,w2)+(60 if ws[cut-1].lower() in STOP else 0)
            if best is None or pen<best[0]: best=(pen,cut)
        lines=[list(range(best[1])),list(range(best[1],len(ws)))]
    lh=104; y0=BH//2-(len(lines)-1)*lh/2+30
    for li,ln in enumerate(lines):
        tw=sum(fc.getlength(ws[x]) for x in ln)+sp*(len(ln)-1); x=(W-tw)/2; y=y0+li*lh
        for k in ln:
            wl=fc.getlength(ws[k])
            if k==act: d.rounded_rectangle([x-16,y-80,x+wl+16,y+24],20,fill=EM+(255,))
            d.text((x,y),ws[k],font=fc,fill=(255,255,255,255),anchor='ls',stroke_width=5 if k!=act else 0,stroke_fill=(0,0,0,255))
            x+=wl+sp
    return np.array(im)
cache={}
def cap_layer(t):
    for gi,(s,e) in enumerate(gt):
        if s<=t<e:
            g=groups[gi]; act=None
            for j,idx in enumerate(g):
                if words[idx][0]<=t: act=j
            key=(gi,act)
            if key not in cache: cache[key]=render_caption(g,act if act is not None else 0)
            return cache[key]
    return None
# static layers
def hook_layer():
    im=Image.new('RGBA',(W,460),(0,0,0,0)); d=ImageDraw.Draw(im); f=F('Baloo-XB',80); y=150
    for l in ['¿Amas de verdad','a tu hijo?']:
        tw=f.getlength(l); d.rounded_rectangle([W/2-tw/2-34,y-84,W/2+tw/2+34,y+26],30,fill=EM+(255,)); d.text((W//2,y),l,font=f,fill=(255,255,255,255),anchor='ms'); y+=124
    return np.array(im)
HOOK=hook_layer()
hl=Image.new('RGBA',(W,80),(0,0,0,0)); ImageDraw.Draw(hl).text((W//2,50),'@risalei_nur_mexico',font=F('Poppins-B',36),fill=MINT+(255,),anchor='ms'); HANDLE=np.array(hl)
def outro_layer():
    im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.rounded_rectangle([120,700,960,1220],44,fill=EM+(235,))
    d.text((W//2,840),'¿Te tocó el corazón?',font=F('Baloo-XB',70),fill=(255,255,255,255),anchor='ms')
    d.text((W//2,960),'Síguenos para más',font=F('Poppins-B',54),fill=MINT+(255,),anchor='ms')
    d.text((W//2,1050),'reflexiones de fe',font=F('Poppins-B',54),fill=MINT+(255,),anchor='ms')
    d.rounded_rectangle([250,1100,830,1180],40,fill=(255,255,255,255))
    d.text((W//2,1156),'@risalei_nur_mexico',font=F('Poppins-B',40),fill=EM+(255,),anchor='ms')
    return np.array(im)
OUT=outro_layer()
def comp(dst,lay,y):
    h=lay.shape[0]; a=lay[...,3:4].astype(np.uint16)
    rgb=lay[...,:3][...,::-1].astype(np.uint16)
    reg=dst[y:y+h].astype(np.uint16)
    dst[y:y+h]=((rgb*a+reg*(255-a))//255).astype(np.uint8)
def comp_alpha(dst,lay,y,k):
    l=lay.copy(); l[...,3]=(l[...,3].astype(np.float32)*k).astype(np.uint8); comp(dst,l,y)
cap=cv2.VideoCapture(SRC)
ok,f0=cap.read(); g=cv2.cvtColor(f0,cv2.COLOR_BGR2GRAY)
# content bounds via average over few frames
cap.set(cv2.CAP_PROP_POS_FRAMES,0)
Y0=82; Y1=478
CW=1080; CH=int(CW*(Y1-Y0)/360); VY=360
mask=np.zeros((CH,CW),np.uint8); cv2.rectangle(mask,(0,0),(CW-1,CH-1),255,-1)
r=40
mask[:r,:r]=0;mask[:r,-r:]=0;mask[-r:,:r]=0;mask[-r:,-r:]=0
for cx,cy in [(r,r),(CW-r-1,r),(r,CH-r-1),(CW-r-1,CH-r-1)]: cv2.circle(mask,(cx,cy),r,255,-1)
mask=cv2.GaussianBlur(mask,(3,3),0); mk=mask[...,None].astype(np.uint16)
tint=np.zeros((H,W,3),np.uint8); tint[:]=DEEP[::-1]
DUR=49.2; OUTD=2.6; N=int((DUR+OUTD)*FPS)
enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',SRC,
 '-map','0:v','-map','1:a','-af',f'apad=pad_dur={OUTD}','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-t',str(DUR+OUTD),'-movflags','+faststart','kavlak_B.tmp.mp4'],stdin=subprocess.PIPE)
last=None
for fi in range(N):
    t=fi/FPS
    if t<DUR:
        ok,f=cap.read()
        if ok: last=f
    f=last
    c=f[Y0:Y1]
    small=cv2.resize(c,(54,96),interpolation=cv2.INTER_AREA); small=cv2.GaussianBlur(small,(0,0),3)
    bg=cv2.resize(small,(W,H),interpolation=cv2.INTER_LINEAR)
    bg=cv2.addWeighted(bg,0.45,tint,0.55,0)
    fg=cv2.resize(c,(CW,CH),interpolation=cv2.INTER_LANCZOS4)
    bl=cv2.GaussianBlur(fg,(0,0),2.2); fg=cv2.addWeighted(fg,1.6,bl,-0.6,0)
    reg=bg[VY:VY+CH].astype(np.uint16)
    bg[VY:VY+CH]=((fg.astype(np.uint16)*mk+reg*(255-mk))//255).astype(np.uint8)
    if t<DUR:
        k=min(1,t/0.35); comp_alpha(bg,HOOK,40,k)
        L=cap_layer(t)
        if L is not None: comp(bg,L,BAND_Y)
        comp(bg,HANDLE,1600)
    else:
        k=min(1,(t-DUR)/0.4)
        bg=cv2.GaussianBlur(bg,(0,0),1+8*k)
        comp_alpha(bg,OUT,0,k)
    enc.stdin.write(bg.tobytes())
enc.stdin.close(); rc=enc.wait(); print('rc',rc,len(groups),'groups')
