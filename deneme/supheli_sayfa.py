"""Şüpheli karelerin alt bandını (y 1480-1860) tek sayfada gösterir. Kullanım: python -I deneme/supheli_sayfa.py <video> <cikti.jpg> k1 k2 ..."""
import cv2, sys, numpy as np
v, out, ks = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]]
# yakın kareleri tekilleştir: ardışık gruplardan en çok 2 kare
sec=[]; 
for k in ks:
    if sec and k-sec[-1][-1]<=2: sec[-1].append(k)
    else: sec.append([k])
ks=[g[len(g)//2] for g in sec]
cap=cv2.VideoCapture(v); im=[]
for k in ks:
    cap.set(cv2.CAP_PROP_POS_FRAMES,k); ok,f=cap.read()
    if not ok: continue
    b=cv2.resize(f[1250:1790,60:1020],(480,270))
    cv2.putText(b,str(k),(5,22),cv2.FONT_HERSHEY_SIMPLEX,0.7,(0,0,255),2)
    im.append(b)
while len(im)%3: im.append(np.zeros_like(im[0]))
rows=[np.hstack(im[i:i+3]) for i in range(0,len(im),3)]
cv2.imwrite(out,np.vstack(rows)); print(len(ks))
