import os,cv2,numpy as np
from PIL import Image,ImageDraw,ImageFont
FD=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','fonts')+os.sep
def F(n,s): return ImageFont.truetype(FD+n+'.ttf',int(s))
def topil(bgr): return Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB))
