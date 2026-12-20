"""Bir kare aralığının alt bandını şerit olarak gösterir. python -I deneme/serit.py <video> <cikti.jpg> bas son"""
import cv2,sys,numpy as np
v,o,a,b=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])
c=cv2.VideoCapture(v); c.set(1,a); im=[]
for k in range(a,b+1):
    ok,f=c.read(); x=cv2.resize(f[1250:1790,60:1020],(240,135)); cv2.putText(x,str(k),(3,16),0,0.5,(0,0,255),2); im.append(x)
while len(im)%8: im.append(np.zeros_like(im[0]))
cv2.imwrite(o,np.vstack([np.hstack(im[i:i+8]) for i in range(0,len(im),8)]))
