"""Puts the rendered art together as the pictures the app shows (Sources/RevsCore/Resources/menu_*.jpg, wing_*.jpg)."""
from screens import *
OUT=R+'Sources/RevsCore/Resources/'
def save(im,n,q=90): im.convert('RGB').save(OUT+n+'.jpg',quality=q,subsampling=0,optimize=True)
def furniture(im):
    paste(im,B+'logo.png',150,100,47,150); checks(im,92); ImageDraw.Draw(im).rectangle((40*K,714*K,984*K,715.5*K),fill=(235,238,245,255))
PANEL=(470,112,1024,708)   # the right-hand picture, in the window's 1024 x 768
crop=lambda im:im.crop([v*K for v in PANEL])
save(Image.open(B+'title.png'),'menu_title')
im=back(); furniture(im); save(im,'menu_back')
def glow(im,w,h,cx,cy): layer(im,lambda d:d.ellipse([v*K for v in (cx-w*.62,cy-h*.55,cx+w*.62,cy+h*.62)],fill=(70,130,255,70)),46)
for n,*_ in TR:
    im=back(); furniture(im); i=Image.open(T+'track_'+n+'.png'); bb=i.getbbox(); asp=(bb[2]-bb[0])/(bb[3]-bb[1]); w=min(500,505*asp); glow(im,w,w/asp,735,408); paste(im,T+'track_'+n+'.png',w,735,408,190); save(crop(im),'menu_track_'+n)
im=back(); furniture(im); glow(im,440,440,742,408); paste(im,B+'helmet_hi.png',452,742,408,190); save(crop(im),'menu_helmet')
# the pits, and each flap's part of the picture at settings 0 to 40, one above another
def garage(car):
    im=back(); c=car.convert('RGBA'); a=np.asarray(c).copy(); hgt=a.shape[0]; y=np.arange(hgt)/hgt; a[...,3]=(255*np.clip((1-y)/.13,0,1))[:,None]; l=Image.new('RGBA',im.size,(0,0,0,0)); l.paste(Image.fromarray(a),(0,100*K)); im.alpha_composite(l)
    layer(im,lambda d:d.rectangle((0,0,W,92*K),fill=(6,10,26,255))); furniture(im); return im
car=Image.open(T+'car.png').convert('RGB'); save(garage(car),'menu_pits')
for which,(x0,y0,x1,y1) in (('rear',(1370,60,1840,400)),('front',(215,480,625,800))):
    w,h=x1-x0,y1-y0; sheet=Image.new('RGB',(w,h*41)); m=np.minimum.outer(np.minimum(np.arange(h),np.arange(h)[::-1]),np.full(w,999)); m=np.minimum(m,np.minimum(np.arange(w),np.arange(w)[::-1])[None,:]); m=Image.fromarray((np.clip(m/18,0,1)*255).astype(np.uint8))
    for i in range(41):
        f=Image.open(T+f'wings/{which}_{i:02d}.png').convert('RGB'); assert f.size==(w,h),f.size
        c=car.copy(); c.paste(f,(x0,y0),m); sheet.paste(garage(c).convert('RGB').crop((x0,y0+100*K,x1,y1+100*K)),(0,h*i))
    save(sheet,'wing_'+which,88)
