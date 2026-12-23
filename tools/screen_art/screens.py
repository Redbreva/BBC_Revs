"""Mock-ups of the Hi-Res track select and pits screens, at twice the window's size."""
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import numpy as np,json,random,sys,os; H=os.path.expanduser('~')
T=H+'/Developer/Builds/Revs/screen_art/'; B=H+'/Developer/Builds/Revs/title_art/'; R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))+'/'; K=2; W,HH=1024*K,768*K
YL=(255,214,84,255); WH=(255,255,255,255); SOFT=(176,192,222,255); RED=(204,12,28)
F=lambda s,b='Bold Italic':ImageFont.truetype(f'/System/Library/Fonts/Supplemental/Arial {b}.ttf',int(s*K))
def back():
    yy,xx=np.mgrid[0:HH,0:W].astype(np.float32); y=yy/HH; x=xx/W; g=np.exp(-(((x-.70)/.5)**2+((y-.45)/.5)**2)); a=np.stack([6+16*g+4*y,9+26*g+5*y,20+58*g+12*y],-1)*(1-.4*np.clip((y-.7)/.3,0,1))[...,None]
    im=Image.fromarray(np.clip(a+np.random.default_rng(1).normal(0,.8,a.shape),0,255).astype(np.uint8)).convert('RGBA'); random.seed(4); st=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(st)
    for _ in range(46):
        yq=random.uniform(.04,.9)*HH; x0=random.uniform(-.2,.9)*W; l=random.uniform(.1,.45)*W; d.line((x0,yq,x0+l,yq-l*.045),fill=random.choice([(90,170,255),(255,70,70),(200,225,255)])+(random.randint(18,60),),width=random.choice([2,2,3,5]))
    im.alpha_composite(st.filter(ImageFilter.GaussianBlur(2.2))); return im
def layer(im,draw,blur=0):
    l=Image.new('RGBA',im.size,(0,0,0,0)); draw(ImageDraw.Draw(l)); im.alpha_composite(l.filter(ImageFilter.GaussianBlur(blur*K)) if blur else l)
def rr(d,b,r,**k): d.rounded_rectangle([v*K for v in b],r*K,**{**k,**({'width':int(k['width']*K)} if 'width' in k else {})})
def tx(d,x,y,s,f,c=WH,a='lm'): d.text((x*K,y*K),s,font=f,fill=c,anchor=a)
def paste(im,p,w,cx,cy,sh=0):
    i=Image.open(p).convert('RGBA'); i=i.crop(i.getbbox()); h=int(w*K*i.height/i.width); i=i.resize((int(w*K),h),Image.LANCZOS); q=(int(cx*K-i.width/2),int(cy*K-h/2))
    if sh: s=Image.new('RGBA',im.size,(0,0,0,0)); s.paste((0,0,0,sh),(q[0]+8*K,q[1]+14*K),i.getchannel('A')); im.alpha_composite(s.filter(ImageFilter.GaussianBlur(14*K)))
    l=Image.new('RGBA',im.size,(0,0,0,0)); l.paste(i,q); im.alpha_composite(l)
def checks(im,y,n=2,s=8):
    def f(d):
        for r in range(n):
            for c in range(1024//s+1):
                if (r+c)%2==0: d.rectangle((c*s*K,(y+r*s)*K,(c+1)*s*K-1,(y+(r+1)*s)*K-1),fill=(236,239,245,235))
    layer(im,f)
def head(im,title,right=None):
    paste(im,B+'logo.png',150,100,47,150); d=ImageDraw.Draw(im); tx(d,196,46,title,F(38)); 
    if right: tx(d,984,46,right,F(22),SOFT,'rm')
    checks(im,92)
def pad(d,x,y,s,r=12): d.ellipse([v*K for v in (x-r,y-r,x+r,y+r)],outline=YL,width=2*K); tx(d,x,y+.5,s,F(15),YL,'mm')
def foot(im,left,verb):
    d=ImageDraw.Draw(im); d.rectangle((40*K,714*K,984*K,715.5*K),fill=(235,238,245,255)); tx(d,42,741,left,F(16),SOFT); f=F(19); tx(d,984,741,verb,f,YL,'rm'); x=984-d.textlength(verb,font=f)/K-20; pad(d,x,741,'A'); tx(d,x-19,741,'SPACE, CLICK OR',f,YL,'rm')
def strip(im,which,name):
    a=Image.open(R+'docs/'+which).convert('RGB').crop((0,768,1024,832)); a.paste(Image.open(R+'docs/05_hires_silverstone_map.png').convert('RGB').crop((922,768,1024,832)),(922,0)); o=Image.new('RGB',(W,832*K)); o.paste(im.convert('RGB'),(0,0)); o.paste(a.resize((W,64*K),Image.LANCZOS),(0,HH)); o.save(T+name)
TR=[('BrandsHatch','BRANDS HATCH','Kent, England','2.60'),('DoningtonPark','DONINGTON PARK','Leicestershire, England','1.96'),('Nurburgring','NÜRBURGRING','Eifel, West Germany','2.82'),('OultonPark','OULTON PARK','Cheshire, England','2.36'),('Silverstone','SILVERSTONE','Northamptonshire, England','2.93'),('Snetterton','SNETTERTON','Norfolk, England','1.92')]
C=json.load(open(R+'Sources/RevsCore/Resources/track_circuits.json'))
def outline(im,n,cx,cy,w,h,c):
    p=np.array(C[n],float); lo,hi=p.min(0),p.max(0); k=min(w/(hi-lo)[0],h/(hi-lo)[1]); q=(p-(lo+hi)/2)*k*[1,-1]+[cx,cy]; q=[tuple(v*K) for v in q]
    layer(im,lambda d:d.line(q+q[:2],fill=c,width=int(2.6*K),joint='curve'))
def tracks(sel,name):
    im=back(); head(im,'SELECT TRACK')
    n,t,pl,mi=TR[sel]; i=Image.open(T+'track_'+n+'.png'); bb=i.getbbox(); asp=(bb[2]-bb[0])/(bb[3]-bb[1]); w=min(500,505*asp); h=w/asp; cy=408
    layer(im,lambda d:d.ellipse([v*K for v in (735-w*.62,cy-h*.55,735+w*.62,cy+h*.62)],fill=(70,130,255,70)),46); paste(im,T+'track_'+n+'.png',w,735,cy,190)
    for k,(a,b,c,m) in enumerate(TR):
        y=128+k*95; on=k==sel; box=(40,y,452,y+83)
        if on: layer(im,lambda d:rr(d,box,12,fill=(255,40,50,150)),12)
        layer(im,lambda d:rr(d,box,12,fill=(196,14,28,255) if on else (18,34,86,215),outline=(255,255,255,255) if on else (70,98,170,255),width=2.5 if on else 1.2)); d=ImageDraw.Draw(im)
        layer(im,lambda d:rr(d,(50,y+10,98,y+73),8,fill=(120,4,14,255) if on else (8,18,52,255))); d=ImageDraw.Draw(im); tx(d,74,y+42,str(k+1),F(32),YL if on else WH,'mm')
        tx(d,114,y+30,b,F(23)); tx(d,114,y+58,c+'  ·  '+m+' miles',F(13.5,'Bold'),(255,222,222,255) if on else SOFT); outline(im,a,412,y+41,52,60,(255,255,255,255) if on else (150,178,235,255))
    d=ImageDraw.Draw(im); foot(im,'1-6, ARROWS, MOUSE OR D-PAD TO CHOOSE','TO RACE'); strip(im,'01_track_menu.png',name)
def pits(rear,front,track,car,name,sel=0):
    im=back(); c=Image.open(T+car).convert('RGBA').resize((W,900*K//2),Image.LANCZOS); a=np.asarray(c).copy(); hgt=a.shape[0]; y=np.arange(hgt)/hgt; a[...,3]=(255*np.clip((1-y)/.13,0,1))[:,None]; l=Image.new('RGBA',im.size,(0,0,0,0)); l.paste(Image.fromarray(a),(0,100*K)); im.alpha_composite(l)
    layer(im,lambda d:d.rectangle((0,0,W,92*K),fill=(6,10,26,255))); head(im,'THE PITS',track)
    for lab,v,x,yb,px,py in (('REAR',rear,906,142,836,176),('FRONT',front,112,262,197,372)):
        layer(im,lambda d:(d.line((x*K,(yb+17)*K,px*K,py*K),fill=YL,width=2*K),d.ellipse([q*K for q in (px-4,py-4,px+4,py+4)],fill=YL),rr(d,(x-62,yb-17,x+62,yb+17),9,fill=(8,16,46,235),outline=YL,width=1.6))); tx(ImageDraw.Draw(im),x,yb+1,f'{lab}  {v}',F(18),WH,'mm')
    layer(im,lambda d:(rr(d,(40,520,640,700),14,fill=(12,24,66,238),outline=(70,98,170,255),width=1.2),rr(d,(656,520,984,700),14,fill=(12,24,66,238),outline=(70,98,170,255),width=1.2)))
    for k,(lab,v) in enumerate((('REAR WING',rear),('FRONT WING',front))):
        y=528+k*84; on=k==sel
        if on: layer(im,lambda d:rr(d,(48,y,632,y+80),10,fill=(196,14,28,255),outline=WH,width=2.2))
        d=ImageDraw.Draw(im); tx(d,64,y+25,lab,F(21)); tx(d,64,y+55,'0 to 40',F(14,'Bold'),(255,222,222,255) if on else SOFT)
        x0,x1=278,500; xv=x0+(x1-x0)*v/40
        def sl(d):
            for bx,s in ((238,'-'),(540,'+')): rr(d,(bx-19,y+21,bx+19,y+59),9,fill=(255,255,255,255) if on else (40,64,134,255)); q=(20,24,50,255) if on else WH; d.rectangle([z*K for z in (bx-8,y+38.4,bx+8,y+41.6)],fill=q); s=='+' and d.rectangle([z*K for z in (bx-1.6,y+32,bx+1.6,y+48)],fill=q)
            rr(d,(x0-4,y+35,x1+4,y+45),5,fill=(60,4,10,255) if on else (6,14,42,255)); rr(d,(x0-4,y+35,xv,y+45),5,fill=YL if on else (120,160,240,255))
            for t in range(0,41,10): tt=x0+(x1-x0)*t/40; d.rectangle([z*K for z in (tt-.7,y+52,tt+.7,y+58)],fill=(255,255,255,150))
            d.ellipse([z*K for z in (xv-13,y+27,xv+13,y+53)],fill=WH,outline=(20,24,50,255),width=2*K)
        layer(im,sl); tx(ImageDraw.Draw(im),597,y+41,str(v),F(36),YL if on else WH,'mm')
    g=lambda w:90+(4*w*205>>8); drag=60+(rear*3+front)//2; d=ImageDraw.Draw(im); tx(d,674,541,'EFFECT ON THE CAR',F(14),SOFT)
    for k,(lab,v,lo,hi,c) in enumerate((('Rear grip',g(rear),0,g(40),(76,217,120,255)),('Front grip',g(front),0,g(40),(76,217,120,255)),('Drag',drag,0,140,(255,120,70,255)))):
        y=569+k*32; tx(d,674,y,lab,F(17)); layer(im,lambda q:(rr(q,(776,y-6,966,y+6),6,fill=(6,14,42,255)),rr(q,(776,y-6,776+190*(v-lo)/(hi-lo),y+6),6,fill=c)))
    d=ImageDraw.Draw(im); tx(d,674,664,'More wing: more grip in the bends,',F(13,'Bold'),SOFT); tx(d,674,682,'less speed on the straights.',F(13,'Bold'),SOFT)
    foot(im,'UP/DOWN: WING   LEFT/RIGHT, DRAG OR 0-9: SET','TO DRIVE'); strip(im,'03_bbc_pits.png',name)
if __name__=='__main__': tracks(4,'tracks_mock.png'); tracks(0,'tracks_mock_brands.png'); pits(20,20,'SILVERSTONE','car.png','pits_mock.png')
