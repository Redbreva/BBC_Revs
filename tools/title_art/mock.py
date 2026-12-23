from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
import numpy as np, random
from scipy import ndimage
H='/Users/mark/Developer/Builds/Revs/title_art/'; K=2; W,HH=1024*K,768*K
yy,xx=np.mgrid[0:HH,0:W].astype(np.float32); y=yy/HH; x=xx/W
g=np.exp(-(((x-.30)/.42)**2+((y-.40)/.42)**2)); base=np.stack([6+16*g+4*y,9+26*g+5*y,20+58*g+12*y],-1)
# track surface fading in under the rule
t=np.clip((y-.70)/.30,0,1); base=base*(1-.55*t[...,None])
im=Image.fromarray(np.clip(base+np.random.default_rng(1).normal(0,.8,base.shape),0,255).astype(np.uint8)).convert('RGBA')
random.seed(4); st=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(st)
for _ in range(46):
    yq=random.uniform(.04,.74)*HH; x0=random.uniform(-.2,.9)*W; l=random.uniform(.1,.45)*W; c=random.choice([(90,170,255),(255,70,70),(200,225,255)]); d.line((x0,yq,x0+l,yq-l*.045),fill=c+(random.randint(18,60),),width=random.choice([2,2,3,5]))
im.alpha_composite(st.filter(ImageFilter.GaussianBlur(2.2)))
def place(f,w,cx,cy,shadow=0,op=1.0):
    i=Image.open(H+f).convert('RGBA'); i=i.crop(i.getbbox()); i=i.resize((int(w*K),int(w*K*i.height/i.width)),Image.LANCZOS)
    if op<1: i.putalpha(i.getchannel('A').point(lambda v:int(v*op)))
    p=(int(cx*K-i.width/2),int(cy*K-i.height/2))
    if shadow:
        s=Image.new('RGBA',im.size,(0,0,0,0)); s.paste((0,0,0,shadow),(p[0]+10*K,p[1]+12*K),i.getchannel('A')); im.alpha_composite(s.filter(ImageFilter.GaussianBlur(11*K)))
    l=Image.new('RGBA',im.size,(0,0,0,0)); l.paste(i,p); im.alpha_composite(l); return p,i.size
place('flag.png',600,775,250,120)
dr=ImageDraw.Draw(im)
place('helmet_hi.png',452,262,278,190)
place('logo.png',560,706,424,215)
R=lambda x0,y0,x1,y1,c:dr.rectangle((x0*K,y0*K,x1*K,y1*K),fill=c)
R(48,552,976,554,(235,238,245,255)); R(48,612,976,614,(235,238,245,255))
F=lambda s:ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf',int(s*K))
dr.text((52*K,583*K),'Revs+',font=F(30),fill=(255,255,255,255),anchor='lm'); YL=(255,214,84,255); dr.text((976*K,583*K),'TO START',font=F(20),fill=YL,anchor='rm'); xa=976-dr.textlength('TO START',font=F(20))/K-24; dr.ellipse(((xa-13)*K,570*K,(xa+13)*K,596*K),outline=YL,width=2*K); dr.text((xa*K,583.5*K),'A',font=F(17),fill=YL,anchor='mm'); dr.text(((xa-20)*K,583*K),'PRESS SPACE, CLICK OR',font=F(20),fill=YL,anchor='rm')
# ACORNSOFT: every dot of the original, redrawn crisp
o=np.asarray(Image.open('/Users/mark/Developer/BBC_Revs/docs/00_loading_screen.png').convert('RGB')).astype(int)[569:700]; cy=(o[...,0]<60)&(o[...,1]>180)&(o[...,2]>180); lb,n=ndimage.label(cy); dots=Image.new('RGBA',im.size,(0,0,0,0)); dd=ImageDraw.Draw(dots); xs=[];
b=ndimage.find_objects(lb); x0=min(s[1].start for s in b); x1=max(s[1].stop for s in b); sc=.86; ox=(1024-(x1-x0)*sc)/2; 
for s in b:
    a=[(s[1].start-x0)*sc+ox,s[0].start*sc+634,(s[1].stop-x0)*sc+ox,s[0].stop*sc+634]; dd.rounded_rectangle([v*K for v in a],1.7*K,fill=(70,226,250,255))
gl=dots.filter(ImageFilter.GaussianBlur(7*K)); im.alpha_composite(gl); im.alpha_composite(dots)
im.convert('RGB').save(H+'title.png')
s=Image.open('/Users/mark/Developer/BBC_Revs/docs/03_bbc_pits.png').convert('RGBA').crop((0,768,1024,832)).resize((W,64*K),Image.LANCZOS)
s0=Image.open('/Users/mark/Developer/BBC_Revs/docs/00_loading_screen.png').convert('RGBA').crop((0,768,1024,832)).resize((W,64*K),Image.LANCZOS); s0.paste(s.crop((922*K,0,W,64*K)),(922*K,0)); s=s0
f=Image.new('RGB',(W,832*K)); f.paste(im.convert('RGB'),(0,0)); f.paste(s.convert('RGB'),(0,HH)); f.save(H+'title_mock.png'); f.crop((0,0,2048,1664)).save(H+'title_mock_small.jpg',quality=92)
