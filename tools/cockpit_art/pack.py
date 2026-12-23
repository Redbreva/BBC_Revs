"""Cuts the renders to the pictures the game loads. python3 pack.py RENDERS RESOURCES ASSETS"""
import sys
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageEnhance
C,O,A=[a+'/' for a in sys.argv[1:4]]
# --- the cockpit, in the game's 320 x 208 layout at 6 to the unit
f=lambda n:Image.open(C+n).convert('RGBA').resize((1920,1248),Image.LANCZOS)
f('base.png').save(O+'cockpit_base.png',optimize=True); f('hub.png').save(O+'cockpit_hub.png',optimize=True)
L=Image.new('RGBA',(1920,1248),(0,0,0,0)); d=ImageDraw.Draw(L); x,y=197.5*6,151*6
d.ellipse((x-40,y-40,x+40,y+40),fill=(255,40,24,120)); L=L.filter(ImageFilter.GaussianBlur(14)); d=ImageDraw.Draw(L); d.ellipse((x-12,y-12,x+12,y+12),fill=(255,66,44,255)); d.ellipse((x-6,y-8,x+3,y+1),fill=(255,214,190,255)); L.filter(ImageFilter.GaussianBlur(1.5)).save(O+'cockpit_lamp.png',optimize=True)
for a in range(-72,73,6): f(f'wheel_{a:+04d}.png').crop((330,708,1590,1248)).resize((630,270),Image.LANCZOS).save(O+f'cockpit_wheel_{a+72}.png',optimize=True)
F=ImageFont.truetype('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf',150)
for g in 'RN12345':
    im=Image.new('RGBA',(144,144),(46,30,16,0)); ImageDraw.Draw(im).text((72,86),g,font=F,fill=(46,30,16,255),anchor='mm'); im.save(O+f'gear_{g}.png')
# --- the other drivers' cars, cut to the tyres: the car's width is the picture's, its bottom the tyres'
for w,box in(('rear',(21,104,1003,692)),('front',(58,108,966,692))):
    for i,c in enumerate(('black','red','white','green')):
        im=Image.open(f'{C}{w}_{c}.png').convert('RGBA').crop(box); im.resize((512,round(im.height*512/im.width)),Image.LANCZOS).save(f'{O}car_{w}_{i}.png',optimize=True)
# --- the icon's car
im=Image.open(C+'icon.png').convert('RGBA'); a=im.getchannel('A'); rgb=ImageEnhance.Contrast(ImageEnhance.Color(im.convert('RGB')).enhance(1.35)).enhance(1.08); rgb.putalpha(a); rgb.crop((224,640,1424,1340)).save(A+'icon_car.png',optimize=True)
