"""Dial faces for the cockpit: the same scales as the game's needle (rev counter: 0 at the bottom, 37.5 degrees per 1000 rpm).
python3 faces.py OUTDIR"""
import sys,math
from PIL import Image,ImageDraw,ImageFont
OUT=sys.argv[1]; S=2048; C=S/2
font=lambda s:ImageFont.truetype('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf',s)
def at(a,r): return C+r*C*math.sin(math.radians(a)),C-r*C*math.cos(math.radians(a))
def tick(d,a,r0,r1,w,col): d.line([at(a,r0),at(a,r1)],fill=col,width=w)
W=(236,236,228); R=(206,24,22)
def face():
    im=Image.new('RGB',(S,S),(9,9,10)); return im,ImageDraw.Draw(im)
def txt(d,a,r,s,size,col=W): d.text(at(a,r),s,fill=col,font=font(size),anchor='mm')
im,d=face(); A=lambda k:180+37.5*k
d.arc([S*.045]*2+[S*.955]*2,A(6)-90,A(7)-90,fill=R,width=int(S*.05))
for i in range(0,71):
    k=i/10; big=i%10==0; mid=i%5==0
    tick(d,A(k),.80 if big else .85 if mid else .885,.93,26 if big else 16 if mid else 7,W)
for k in range(8): txt(d,A(k),.655,str(k),250,W if k<6 else (255,120,110))
txt(d,0,.36,'RPM',104); txt(d,0,.24,'x 1000',76); txt(d,180,.36,'REVS',84,(150,150,146))
im.save(OUT+'/face_rpm.png')
def small(name,label,vals,lo,hi,red=None):
    im,d=face(); A=lambda v:-72+144*(v-lo)/(hi-lo)
    if red: d.arc([S*.06]*2+[S*.94]*2,A(red)-90,A(hi)-90,fill=R,width=int(S*.06))
    n=(hi-lo)//(10 if hi-lo>90 else 5)
    for i in range(n+1):
        v=lo+(hi-lo)*i/n; big=i%2==0; tick(d,A(v),.76 if big else .82,.91,30 if big else 15,W)
    for v in vals: txt(d,A(v),.56,str(v),235)
    txt(d,0,.22,label,130,(190,190,184)); im.save(OUT+'/'+name+'.png')
small('face_oil','OIL',(0,20,40,60,80,100),0,100); small('face_water','WATER',(40,60,80,100,120),40,120,105)
def label(s):
    im=Image.new('RGB',(512,128),(12,12,13)); ImageDraw.Draw(im).text((256,70),s,fill=(214,214,206),font=font(108),anchor='mm'); im.save(OUT+'/label_'+s+'.png')
for s in ('IGN','PUMP','RAIN','START','CAS'): label(s)
