import sys,numpy as np; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from shape import *; from PIL import Image,ImageDraw,ImageFont
O='/Users/mark/Developer/Builds/Revs/title_art/'
WHITE=(238,238,234); RED=(204,12,28); NAVY=(10,18,52); BLUE=(18,44,140); GOLD=(196,160,84)
FB='/System/Library/Fonts/Supplemental/Arial Black.ttf'; FI='/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf'
K=4  # side sheet: 4 texels per px
def side():
    im=Image.new('RGB',(1500*K,1000*K),WHITE); d=ImageDraw.Draw(im); P=lambda pts,c:d.polygon([(x*K,y*K) for x,y in pts],fill=c)
    P([(1065,290),(960,398),(1500,398),(1500,0),(1065,0)],NAVY)                    # behind the arrow, above
    P([(895,782),(1500,782),(1500,1000),(1108,1000)],NAVY)                         # behind the arrow, below
    P([(541,583),(917,280),(1025,288),(845,430),(1500,430),(1500,497),(800,497),(710,575),(795,680),(1500,680),(1500,752),(835,752),(1048,1000),(928,1000)],RED)
    # navy ring over the crown
    P([(0,250),(590,254),(780,263),(917,279),(1065,290),(1500,290),(1500,0),(0,0)],NAVY)
    return im
def top():
    im=Image.new('RGB',(1000*K,1500*K),NAVY); d=ImageDraw.Draw(im)
    def sm(pts,n=40):
        p=np.array(pts,float); t=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; f=[pchip(t,p[:,i]) for i in (0,1)]; s=np.linspace(0,t[-1],n*len(p)); return [(a,b) for a,b in zip(f[0](s),f[1](s))]
    out=[(2.50,1030),(2.72,945),(2.66,883),(2.36,784),(1.8,703),(.96,638),(0,614)]; inn=[(2.50,1030),(1.98,972),(1.62,895),(1.26,815),(.72,734),(0,696)]
    ro=[(2.70,955),(2.62,900),(2.22,820),(1.68,741),(.9,672),(0,644)]; ri=[(2.62,985),(2.18,925),(1.78,855),(1.3,771),(.7,703),(0,676)]
    def U(a,b,c):
        full=lambda p:sm([(x*.9,y) for x,y in p]+[(-x*.9,y) for x,y in p[-2::-1]]); L,M=full(a),full(b)
        d.polygon([((500+x*100)*K,y*K) for x,y in L+M[::-1]],fill=c)
    U(out,inn,WHITE); U(ro,ri,RED); return im
def patch(w,h,txt,size):
    im=Image.new('RGBA',(w,h),(0,0,0,0)); d=ImageDraw.Draw(im); r=h//14
    d.rounded_rectangle((0,int(h*.16),w-1,h-1),r,fill=(255,255,255,255)); b=h//40+2
    d.rounded_rectangle((b,int(h*.16)+b,w-1-b,h-1-b),r,fill=BLUE+(255,))
    for y0,y1,c in ((.22,.27,WHITE),(.27,.32,RED),(.32,.37,WHITE),(.37,.42,GOLD)): d.rectangle((b,int(h*y0),w-1-b,int(h*y1)),fill=c+(255,))
    f=ImageFont.truetype(FI,size); bb=d.textbbox((0,0),txt,font=f); d.text(((w-bb[2]-bb[0])/2,h*.70-(bb[3]+bb[1])/2),txt,font=f,fill=(255,255,255,255)); return im
def flag(w=1200,h=800):
    im=Image.new('RGBA',(w,h),(0,30,120,255)); d=ImageDraw.Draw(im)
    for a,b in (((0,0),(w,h)),((0,h),(w,0))): d.line((a,b),fill=(255,255,255,255),width=int(h*.2))
    n=np.array([h,-w])/np.hypot(w,h)*h*.035
    C=(w/2,h/2)
    for (p,s) in (((0,0),1),((w,h),1),((0,h),-1),((w,0),-1)):
        v=np.array(p,float)-C; o=np.array([v[1],-v[0]])/np.hypot(*v)*h*.035*(1)
        d.line((tuple(np.array(C)+o),tuple(np.array(p)+o)),fill=(204,12,28,255),width=int(h*.067))
    d.rectangle((0,h*.333,w,h*.667),fill=(255,255,255,255)); d.rectangle((w/2-h*.167,0,w/2+h*.167,h),fill=(255,255,255,255))
    d.rectangle((0,h*.4,w,h*.6),fill=(204,12,28,255)); d.rectangle((w/2-h*.1,0,w/2+h*.1,h),fill=(204,12,28,255)); return im
def text(txt,font,size,c,pad=20):
    f=ImageFont.truetype(font,size); bb=f.getbbox(txt); im=Image.new('RGBA',(bb[2]-bb[0]+2*pad,bb[3]-bb[1]+2*pad),c+(0,)); ImageDraw.Draw(im).text((pad-bb[0],pad-bb[1]),txt,font=f,fill=c+(255,)); return im
def samp(im,x,y):
    a=np.asarray(im).astype(np.float32); H,W=a.shape[:2]; x=np.clip(x,0,W-1.001); y=np.clip(y,0,H-1.001); i=x.astype(int); j=y.astype(int); u=(x-i)[...,None]; v=(y-j)[...,None]
    return (a[j,i]*(1-u)+a[j,i+1]*u)*(1-v)+(a[j+1,i]*(1-u)+a[j+1,i+1]*u)*v
def over(base,im,u,v):
    """im laid over base where 0<=u,v<=1 (u right, v down)"""
    m=(u>=0)&(u<=1)&(v>=0)&(v<=1); s=samp(im,u[m]*(im.width-1),v[m]*(im.height-1)); a=s[:,3:4]/255; base[m]=base[m]*(1-a)+s[:,:3]*a
TW,TH=8192,4096
def shell():
    S,T=side(),top(); out=np.zeros((TH,TW,3),np.uint8); port=np.zeros((TH,TW),np.uint8)
    fp=patch(1500,860,'REVS',440); sp=patch(1500,760,'REVS',400); fl=flag(); five=text('5',FI,900,RED)
    for r0 in range(0,TH,256):
        v=(np.arange(r0,r0+256)+.5)/TH; q=3*v; h=np.clip(9-q*q,0.1,9)[:,None]*np.ones((1,TW)); phi=((np.arange(TW)+.5)/TW*2-1)[None,:]*np.pi*np.ones((256,1))
        p=surf(phi,h); X=p[...,0]*100+830; Y=p[...,1]; py=1000-h*100
        c=samp(S,X*K,py*K); m=(h>7.95)|((py<255+0*X)&(h>7.9)); ct=samp(T,(500+Y*100)*K,X*K); c=np.where((h>7.62)[...,None],ct,c)
        near=Y<0
        over(c,fp,.5-Y/3.7,np.where((np.cos(phi)>0),(8.18-h)/1.62,9))                                                      # forehead
        fx=lambda a,b: np.where(near,(X-a)/(b-a),1-(X-a)/(b-a))
        rear=np.abs(phi)<150*D
        over(c,sp,np.where(rear,fx(738,1052),9),(py-778)/(948-778)); over(c,fl,np.where(rear,fx(338,482),9),(py-815)/(922-815)); over(c,five,np.where(rear,fx(1025,1145),9),(py-512)/(665-512))
        out[r0:r0+256]=np.clip(c,0,255).astype(np.uint8)
        a=np.abs(phi)/D; ins=np.minimum(np.minimum(pU(a)-h,h-pL(a))*60,(PMAX-a)*12); port[r0:r0+256]=np.where(a<PMAX,np.clip(128+ins*40,0,255),0).astype(np.uint8)
    Image.fromarray(out).save(O+'shell.png'); Image.fromarray(port).save(O+'port.png')
def visor():
    W,H=4096,1024; b=((np.arange(H)+.5)/H)[:,None]*np.ones((1,W)); a=((np.arange(W)+.5)/W*2-1)[None,:]*VMAX*np.ones((H,1)); ab=np.abs(a)
    h=vL(ab)+(vU(ab)-vL(ab))*(1-b); lo=5.24-.12*(ab/61)**2; strip=(h>lo)&(h<vU(ab)-.16)&(ab<61)
    c=np.zeros((H,W,4),np.float32); c[strip]=(238,238,234,255); p=surf(a*D,h); s=np.sign(-p[...,1])*0
    t=text('ACORNSOFT',FB,300,BLUE); Yv=p[...,1]; mid=(lo+vU(ab)-.16)/2
    base=c[...,:3].copy(); over(base,t,.5-Yv/4.5,(mid-h)/.56+.5); c[...,:3]=base
    Image.fromarray(np.clip(c,0,255).astype(np.uint8)).save(O+'visor.png')
shell(); visor(); Image.open(O+'shell.png').resize((2000,1000)).save(O+'shell_s.png'); Image.open(O+'visor.png').resize((2000,500)).save(O+'visor_s.png')
