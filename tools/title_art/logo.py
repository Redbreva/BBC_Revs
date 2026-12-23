"""REVS lettering redrawn from the BBC loading screen. Units: BBC pixels (10.4 x 8.33), y down."""
import numpy as np
from PIL import Image,ImageDraw
W,H=52,28; S=60; A=8.33/10.4
im=Image.new('L',(W*S,int(H*S)),0); d=ImageDraw.Draw(im)
def bz(*p,n=40):
    p=[np.array(q,float) for q in p]; t=np.linspace(0,1,n)[:,None]
    if len(p)==3: return ((1-t)**2*p[0]+2*t*(1-t)*p[1]+t*t*p[2]).tolist()
    return ((1-t)**3*p[0]+3*t*(1-t)**2*p[1]+3*t*t*(1-t)*p[2]+t**3*p[3]).tolist()
def poly(*seg,f=255):
    pts=[]
    for s in seg: pts+= s if isinstance(s[0],(list,tuple)) else [s]
    d.polygon([((x+.5)*S,(y+1)*S) for x,y in pts],fill=f)
# R: stem with slab serifs, bowl, and the long swash leg
poly((0,0),(9,0),(9,3),(7,3),(7,18),(8,18.2),(8,21),(0,21),(0,18.2),(1,18),(1,3),(0,2.6))
poly((6,0),(12,0),bz((12,0),(17.2,.2),(17.2,5)),bz((17.2,5),(17.2,9.6),(12.6,10.2)),(6,10.6))
poly((7,3),(9,3),bz((9,3),(11,3),(11,5.1)),bz((11,5.1),(11,7.2),(9,7.2)),(7,7.2),f=0)
poly((7,8.6),(12.4,8.6),bz((12.4,8.6),(15,14),(17.4,18.2)),(26.2,18.2),(26.2,21),bz((26.2,21),(24.6,21.4),(22.6,24.4)),bz((22.6,24.4),(18.6,26.6),(15.4,24.2)),bz((15.4,24.2),(11.6,19.2),(8.4,11)),(7,11))
# E
poly((15.4,0),(35,0),(35,2.8),(24,2.8),(24,7.9),(28,7.9),(28,10.8),(24,10.8),(24,18.2),(28,18.2),(28,21),(17.6,21),(17.6,2.8),(15.4,2.8))
# V: upright left stroke, right stroke running up into the S
poly((29,0),(34.4,0),(34.4,13.2),bz((34.4,13.2),(36.2,9.2),(38.4,5.6)),(41,9),bz((41,9),(36.6,13),(32.2,21)),(29,21))
# S
poly((50.6,0),(50.6,.9),bz((50.6,.9),(49,2.9),(46.4,3)),bz((46.4,3),(43.4,3),(43.4,5.2)),bz((43.4,5.2),(43.6,7.4),(45.4,10)),bz((45.4,10),(48.6,14.2),(47.6,17.6)),bz((47.6,17.6),(46.4,21),(42.6,21)),(33.2,21),(33.2,20.2),bz((33.2,20.2),(34.6,18.2),(37.2,18.2)),(39,18.2),bz((39,18.2),(41.4,18.2),(41.4,15.6)),bz((41.4,15.6),(41.2,13.2),(38.8,9.8)),bz((38.8,9.8),(35.2,4.6),(37.6,1.8)),bz((37.6,1.8),(39.2,0),(42.6,0)))
a=np.asarray(im)>127; Image.fromarray((a*255).astype(np.uint8)).resize((W*20,int(H*20*A)),Image.LANCZOS).save('/Users/mark/Developer/Builds/Revs/title_art/logo_v.png')
import cv2
b=cv2.GaussianBlur((a*255).astype(np.uint8),(0,0),5); _,b=cv2.threshold(b,127,255,0); cs,hi=cv2.findContours(b,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE)
out=[]
for c in cs:
    c=c[:,0,:].astype(float)
    if len(c)<100: continue
    k=np.exp(-.5*(np.arange(-12,13)/4.)**2); k/=k.sum(); c=np.stack([np.convolve(np.r_[c[-12:,i],c[:,i],c[:12,i]],k,'valid') for i in (0,1)],1)[::6]
    out.append(np.c_[c[:,0]/S-W/2,-(c[:,1]/S-H/2)*A])
np.savez('/Users/mark/Developer/Builds/Revs/title_art/logo.npz',*out); print('contours',len(out),[len(o) for o in out])
