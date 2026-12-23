"""The game's pictures of the scenery: RGBA, seen square on (studio.py)."""
import bpy,math,os
OUT=globals().get('OUT') or os.path.expanduser('~/Developer/Builds/Revs/scenery/art'); os.makedirs(OUT,exist_ok=True); SAMPLES=globals().get('SAMPLES',160)
P=lambda n: os.path.join(OUT,n+'.png')
W,D=24.,9.; TALL,LOW,HIGH=8.6,1.0,5.6; RUN=D*.92; PT=7.2; X1=40.
S=[o for o in bpy.data.collections['Stand'].objects]; G=[o for o in bpy.data.collections['Pits'].objects]
def only(objs,names):
    """What is not named still shades the rest, but is not seen itself"""
    for o in objs: o.visible_camera=names is None or any(o.name.split('.')[0].startswith(n) for n in names)
WHICH=globals().get('WHICH')
def shot(name,*a,**k):
    if not WHICH or name in WHICH: picture(P(name),*a,SAMPLES,**k)
sc=bpy.context.scene; sc.view_settings.exposure=.95   # leaves: as bright as the game's grass
for i in range(4): shot(f'tree_{i}',(12*i,0,5.05),(0,1,0),(0,0,1),9.6,10.3,640,see=['Trees'])
sc.view_settings.exposure=.35
# the seats, square on to their slope
L=math.hypot(RUN,HIGH-LOW); n=(0,HIGH-LOW,-RUN); u=(0,RUN,HIGH-LOW)
only(S,['step','seat','body','head','hat']); shot('stand_seats',(0,-D/2+RUN/2,(LOW+HIGH)/2+.25),n,u,W,L,1024,see=['Stand'])
only(S,['front wall','stripe']); shot('stand_front',(0,0,LOW/2),(0,1,0),(0,0,1),W,LOW,1024,see=['Stand'])
only(S,['side','post']); [setattr(o,'visible_camera',o.location.x>-1 and all(v.co.x<1 for v in o.data.vertices)) for o in S if o.visible_camera]; shot('stand_side',(0,0,TALL/2),(1,0,0),(0,0,1),D,TALL,320,see=['Stand'])
only(S,['back','rib']); shot('stand_back',(0,0,(TALL-.8)/2),(0,-1,0),(0,0,1),W,TALL-.8,640,see=['Stand'])
only(S,['Stand roof']); shot('roof',(0,-.3,TALL),(0,.001,-1),(0,1,0),W,D+1,512,see=['Stand'])
only(S,None)
shot('pits_front',(X1,0,PT/2),(0,1,0),(0,0,1),W,PT,1024,see=['Pits']); shot('pits_side',(X1,0,PT/2),(1,0,0),(0,0,1),D,PT,320,see=['Pits'])
for c in bpy.context.scene.collection.children: c.hide_render=False
