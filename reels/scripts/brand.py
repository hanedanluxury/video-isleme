import sys; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from h import *
from PIL import ImageFilter
src=Image.open('kf/base.png').convert('RGB')
import cv2
g=np.array(src.convert('L')).mean(1); rows=np.where(g>18)[0]; y0,y1=rows[0],rows[-1]+1
content=src.crop((0,y0,360,y1))
bg=content.resize((1080,1920),Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
bg=Image.eval(bg,lambda v:int(v*0.55))
ch=int(1080*content.height/360); fg=content.resize((1080,ch),Image.LANCZOS).filter(ImageFilter.UnsharpMask(3,80,2))
base=bg.copy(); base.paste(fg,(0,(1920-ch)//2-60))
W,H=1080,1920
def grad(im,top,bot,col):
    a=np.zeros((H,W),np.float32); y=np.arange(H)[:,None]
    a=np.maximum(np.clip(1-y/top,0,1)*0.75, np.clip((y-(H-bot))/bot,0,1)*0.8)*np.ones((1,W))
    ov=Image.new('RGB',(W,H),col); return Image.composite(ov,im,Image.fromarray((a*255).astype(np.uint8)))
def rr(d,box,r,fill): d.rounded_rectangle(box,r,fill=fill)
def subs(im,words,act,font,col,acol,mode,abg=None,y0=1180,maxw=900,lh=1.22):
    d=ImageDraw.Draw(im); sp=font.getlength(' ')
    lines=[];cur=[]
    for i,w in enumerate(words):
        t=cur+[(i,w)]
        if sum(font.getlength(x) for _,x in t)+sp*(len(t)-1)>maxw and cur: lines.append(cur);cur=[(i,w)]
        else: cur=t
    lines.append(cur)
    asc=font.size
    for li,ln in enumerate(lines):
        tw=sum(font.getlength(x) for _,x in ln)+sp*(len(ln)-1); x=(W-tw)/2; y=y0+li*asc*lh
        for i,w in ln:
            wl=font.getlength(w)
            if i==act and mode=='box':
                rr(d,[x-16,y-asc*0.95,x+wl+16,y+asc*0.3],18,abg)
            c=acol if (i==act and mode=='color') else col
            d.text((x,y),w,font=font,fill=c,anchor='ls',stroke_width=5 if mode=='box' else 6,stroke_fill=(0,0,0))
            x+=wl+sp
words='Proteger de verdad a un hijo es proteger su vida en el más allá.'.split()
act=5
# A Noche Dorada
NAVY=(14,27,44);GOLD=(227,178,60);CREAM=(247,240,226)
A=grad(base.copy(),520,560,NAVY); d=ImageDraw.Draw(A)
f=F('DMSerif',92)
d.text((W//2,260),'¿Amas de verdad',font=f,fill=CREAM,anchor='ms'); d.text((W//2,370),'a tu hijo?',font=f,fill=GOLD,anchor='ms')
d.line([(W//2-90,410),(W//2+90,410)],fill=GOLD,width=5)
subs(A,words,act,F('Poppins-XB',76),(255,255,255),GOLD,'color')
d.text((W//2,1590),'@risalei_nur_mexico',font=F('Poppins-B',34),fill=GOLD,anchor='ms')
# B Esmeralda
EM=(12,96,78);MINT=(168,230,207)
B=grad(base.copy(),480,520,(4,40,32)); d=ImageDraw.Draw(B)
f=F('Baloo-XB',86); t='¿Amas de verdad a tu hijo?'
lines=['¿Amas de verdad','a tu hijo?']; y=230
for l in lines:
    tw=f.getlength(l); rr(d,[W/2-tw/2-34,y-88,W/2+tw/2+34,y+26],30,EM); d.text((W//2,y),l,font=f,fill=(255,255,255),anchor='ms'); y+=128
subs(B,words,act,F('Baloo-XB',84),(255,255,255),None,'box',abg=EM)
d.text((W//2,1590),'@risalei_nur_mexico',font=F('Poppins-B',34),fill=MINT,anchor='ms')
# C Terracota
TER=(192,88,58);SAND=(246,226,190)
C=grad(base.copy(),480,520,(40,18,10)); d=ImageDraw.Draw(C)
f=F('Mont-XBold',74)
for i,l in enumerate(['¿AMAS DE VERDAD','A TU HIJO?']):
    tw=f.getlength(l); y=240+i*112
    d.rectangle([W/2-tw/2-26,y-80,W/2+tw/2+26,y+22],fill=TER if i==0 else SAND)
    d.text((W//2,y),l,font=f,fill=SAND if i==0 else TER,anchor='ms')
subs(C,words,act,F('Mont-XBold',72),SAND,None,'box',abg=TER)
d.text((W//2,1590),'@risalei_nur_mexico',font=F('Mont-Bold',34),fill=SAND,anchor='ms')
# sheet
s=0.38; tw_=int(W*s); th=int(H*s); pad=40
sheet=Image.new('RGB',(3*tw_+4*pad,th+250),(245,242,236)); sd=ImageDraw.Draw(sheet)
pals=[('A · Noche Dorada','DM Serif + Poppins',[NAVY,GOLD,CREAM]),('B · Esmeralda','Baloo 2',[EM,MINT,(255,255,255)]),('C · Terracota','Montserrat',[TER,SAND,(40,18,10)])]
for k,(im,(n,fn,cols)) in enumerate(zip([A,B,C],pals)):
    x=pad+k*(tw_+pad)
    sheet.paste(im.resize((tw_,th),Image.LANCZOS),(x,pad))
    sd.text((x,th+pad+50),n,font=F('Poppins-B',34),fill=(30,30,30))
    sd.text((x,th+pad+95),fn,font=F('Poppins-R',24),fill=(90,90,90))
    for j,c in enumerate(cols): sd.rounded_rectangle([x+j*70,th+pad+130,x+j*70+56,th+pad+186],10,fill=c,outline=(200,200,200))
sheet.save('ornekler/marka_stilleri.jpg',quality=92)
for n,im in zip('ABC',[A,B,C]): im.save(f'kf/{n}.jpg',quality=90)
