"""Hi-Res pits: the Formula 3 car in the garage. Metres; front is -X, up is +Z. The flaps turn with the settings (0-40)."""
import bpy,sys,math,numpy as np
from mathutils import Vector,Matrix
OUT,RX,RY,SAMP,REAR,FRONT,HELM=sys.argv[sys.argv.index('--')+1:][:7]; RX,RY,SAMP=int(RX),int(RY),int(SAMP); REAR,FRONT=float(REAR),float(FRONT)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def pm(name,col,rough=.4,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m
red=pm('Red',(.50,.003,.008),.28,Coat_Weight=1.,Coat_Roughness=.03); white=pm('White',(.82,.83,.85),.28,Coat_Weight=1.,Coat_Roughness=.03); navy=pm('Navy',(.004,.009,.05),.28,Coat_Weight=1.,Coat_Roughness=.03)
blk=pm('Black',(.012,.012,.014),.5); rub=pm('Rubber',(.018,.018,.019),.72); alu=pm('Alu',(.62,.63,.66),.3,Metallic=1.); steel=pm('Steel',(.72,.73,.76),.16,Metallic=1.); gold=pm('Gold',(.85,.55,.18),.3,Metallic=1.); eng=pm('Engine',(.10,.105,.115),.42,Metallic=.8)
def add(name,v,f,mats,mi=None,smooth=True):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(map(float,p)) for p in v],[],[tuple(map(int,q)) for q in f]); [me.materials.append(m) for m in mats]
    if mi is not None: me.polygons.foreach_set('material_index',np.array(mi,np.int32))
    me.polygons.foreach_set('use_smooth',[smooth]*len(me.polygons)); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
def cr(xs,ys,x):
    xs=np.array(xs,float); ys=np.array(ys,float); h=np.diff(xs); d=np.diff(ys)/h; m=np.zeros_like(ys); m[0],m[-1]=d[0],d[-1]
    for i in range(1,len(xs)-1): m[i]=0 if d[i-1]*d[i]<=0 else 2*d[i-1]*d[i]/(d[i-1]+d[i])
    i=np.clip(np.searchsorted(xs,x)-1,0,len(h)-1); t=(x-xs[i])/h[i]; return (2*t**3-3*t**2+1)*ys[i]+(t**3-2*t*t+t)*h[i]*m[i]+(3*t*t-2*t**3)*ys[i+1]+(t**3-t*t)*h[i]*m[i+1]
def loft(name,secs,mats,paint=None,y0=0,n=72,mm=140):
    """secs: x, half width, bottom, top, squareness"""
    S=np.array(secs,float); X=np.linspace(S[0,0],S[-1,0],mm); w,b,t,e=[cr(S[:,0],S[:,i],X) for i in (1,2,3,4)]; a=np.linspace(0,2*np.pi,n,endpoint=False); v=[]
    for i in range(mm):
        c,s=np.cos(a),np.sin(a); y=np.sign(c)*np.abs(c)**(2/e[i])*w[i]; z=(b[i]+t[i])/2+np.sign(s)*np.abs(s)**(2/e[i])*(t[i]-b[i])/2; v+=[(X[i],y0+yy,zz) for yy,zz in zip(y,z)]
    f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(mm-1) for j in range(n)]+[tuple(range(n))[::-1],tuple((mm-1)*n+j for j in range(n))]
    V=np.array(v); mi=[0]*len(f)
    if paint: mi=[paint(V[list(q)].mean(0)) for q in f]
    return add(name,v,f,mats,mi)
def tube(pts,r,m,closed=False,smooth=True):
    c=bpy.data.curves.new('Tube','CURVE'); c.dimensions='3D'; s=c.splines.new('NURBS' if smooth and len(pts)>2 else 'POLY'); s.points.add(len(pts)-1)
    for p,q in zip(s.points,pts): p.co=(*q,1)
    if s.type=='NURBS': s.order_u=3; s.use_endpoint_u=True; s.resolution_u=12
    s.use_cyclic_u=closed; c.bevel_depth=r; c.bevel_resolution=5; c.use_fill_caps=True; c.materials.append(m); o=bpy.data.objects.new('Tube',c); sc.collection.objects.link(o); return o
def cube(c,sz,m,bev=.006,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=c); o=bpy.context.object; o.scale=sz; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.rotation_euler=rot; o.data.materials.append(m)
    if bev: w=o.modifiers.new('B','BEVEL'); w.width=bev; w.segments=3
    return o
def cyl(c,r,d,m,axis='Y',bev=.004,v=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=d,location=c,rotation={'Y':(math.pi/2,0,0),'X':(0,math.pi/2,0),'Z':(0,0,0)}[axis]); o=bpy.context.object; o.data.materials.append(m); bpy.ops.object.shade_smooth_by_angle(angle=.6)
    if bev: w=o.modifiers.new('B','BEVEL'); w.width=bev; w.segments=3
    return o
def livery(name,cond):
    """red with stripes cut by object position, so their edges stay sharp"""
    m=pm(name,(.50,.003,.008),.28,Coat_Weight=1.,Coat_Roughness=.03); nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); g=nt.nodes.new('ShaderNodeNewGeometry'); s=nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(g.outputs['Position'],s.inputs[0])
    def M(op,a,b_=None):
        n=nt.nodes.new('ShaderNodeMath'); n.operation=op
        for i,q in enumerate((a,b_)):
            if q is None: continue
            if isinstance(q,(int,float)): n.inputs[i].default_value=q
            else: nt.links.new(q,n.inputs[i])
        return n.outputs[0]
    last=None
    for col,mask in cond(M,s.outputs):
        x=nt.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; ins=[i for i in x.inputs if i.type=='RGBA']; ins[0].default_value=(.50,.003,.008,1); ins[1].default_value=(*col,1)
        if last: nt.links.new(last,ins[0])
        nt.links.new(mask,x.inputs[0]); last=next(o for o in x.outputs if o.type=='RGBA')
    nt.links.new(last,b.inputs['Base Color']); return m
def _st(M,o): ay=M('ABSOLUTE',o[1]); up=M('GREATER_THAN',o[2],.15); return [((.004,.009,.05),M('MULTIPLY',M('LESS_THAN',ay,.098),up)),((.82,.83,.85),M('MULTIPLY',M('LESS_THAN',ay,.076),up))]
def _pd(M,o): return [((.82,.83,.85),M('MULTIPLY',M('GREATER_THAN',o[2],.332),M('LESS_THAN',o[2],.356)))]
LV=livery('Livery',_st); LP=livery('PodLivery',_pd); G=.045
# --- tub and nose
stripe=lambda c:1 if abs(c[1])<.075 and c[2]>.2 else (2 if .075<=abs(c[1])<.095 and c[2]>.2 else 0)
tub=loft('Tub',[(-1.62,.05,.115,.165,2.4),(-1.56,.13,.10,.20,2.6),(-1.38,.165,.085,.265,2.7),(-1.0,.20,.065,.375,2.8),(-.55,.255,.05,.50,3.0),(-.15,.30,.045,.575,3.1),(.25,.315,.045,.60,3.1),(.62,.30,.045,.60,3.0),(.80,.26,.05,.56,2.8)],[LV])
cut=loft('Cut',[(-.33,.06,.50,.90,2),(-.22,.17,.36,1.0,2.3),(.05,.215,.26,1.0,2.6),(.35,.215,.24,1.0,2.6),(.54,.17,.30,1.0,2.4)],[blk],mm=50)
bo=tub.modifiers.new('Cut','BOOLEAN'); bo.object=cut; bo.operation='DIFFERENCE'; bo.solver='EXACT'; cut.hide_render=True; cut.hide_set(True)
tv=[]
for a in np.linspace(0,2*np.pi,60,endpoint=False):
    x=.105+.43*math.cos(a); y=.2*np.sign(math.sin(a))*abs(math.sin(a))**.8; w=cr([-1.0,-.55,-.15,.25,.62],[.20,.255,.30,.315,.30],np.array([x]))[0]; b=.045; t=cr([-1.0,-.55,-.15,.25,.62],[.375,.50,.575,.60,.60],np.array([x]))[0]; z=(b+t)/2+(t-b)/2*(1-min(abs(y)/w,1)**3)**(1/3); tv.append((x,y,z+.004))
tube(tv,.011,blk,True)
# windscreen
v=[];f=[]
for i,a in enumerate(np.linspace(-1.12,1.12,40)):
    x=.10-.47*math.cos(a); y=.245*math.sin(a); zb=.545-.035*math.cos(a)+.03; v+=[(x,y,zb-.05),(x+.075*math.cos(a)+.02,y*.93,zb+.105*math.cos(a*.9)**.7)]; 
    if i: f.append((2*i-2,2*i,2*i+1,2*i-1))
scr=pm('Screen',(.55,.62,.7),.04,Transmission_Weight=.0,Alpha=.28); add('Screen',v,f,[scr])
# --- sidepods, floor, engine cover
def podp(c): return 1 if .335<c[2]<.355 else 0
for s in (1,-1):
    p=loft('Pod',[(-.22,.165,.075,.40,5),(-.18,.185,.06,.425,5),(.2,.20,.05,.43,5),(.7,.195,.05,.415,5),(1.02,.165,.05,.36,4.5),(1.22,.10,.06,.26,4)],[LP],y0=s*.49)
    loft('Inlet',[(-.226,.135,.11,.365,6),(-.12,.13,.115,.36,6)],[blk],y0=s*.49,mm=4)
    for k in range(5): cube((-.2205,s*.49,.15+.043*k),(.012,.255,.008),alu,.002)
cube((.15,0,.03),(2.1,1.24,.02),blk,.006)
loft('Cover',[(.60,.17,.30,.80,2.4),(.74,.165,.28,.80,2.4),(1.0,.135,.25,.68,2.4),(1.3,.10,.23,.53,2.4),(1.52,.07,.24,.42,2.4)],[LV])
loft('Box',[(1.05,.17,.10,.36,4),(1.4,.13,.12,.36,4),(1.72,.10,.14,.33,4),(1.84,.07,.17,.29,3)],[eng])
tube([(.62,-.2,.45),(.62,-.19,.80),(.62,-.10,.905),(.62,.10,.905),(.62,.19,.80),(.62,.2,.45)],.02,steel); tube([(.62,.12,.86),(.98,.1,.5)],.014,steel); tube([(.62,-.12,.86),(.98,-.1,.5)],.014,steel)
tube([(1.1,-.2,.30),(1.3,-.27,.27),(1.62,-.24,.26),(1.86,-.2,.265)],.034,steel); cyl((1.87,-.2,.265),.028,.02,blk,'X',0)
cube((1.86,0,.30),(.03,.10,.06),pm('Lamp',(.6,.01,.01),.3,Emission_Color=(1,.03,.02,1),Emission_Strength=2.),.006)
# --- wings: aerofoil sections
def foil(chord,span,thick,m,loc,ang,tip=None,yc=0):
    t=np.linspace(0,1,36); yt=5*thick*(.2969*np.sqrt(t)-.126*t-.3516*t**2+.2843*t**3-.1036*t**4); cam=-.05*np.sin(np.pi*t); up=np.c_[t,cam+yt]; lo=np.c_[t,cam-yt][::-1][1:-1]; P=np.r_[up,lo]*chord; n=len(P)
    v=[(x,yc+s*span/2,z) for s in (-1,1) for x,z in P]; f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(range(n))[::-1],tuple(range(n,2*n))]
    o=add('Foil',v,f,m if isinstance(m,list) else [m]); o.location=loc; o.rotation_euler=(0,-ang,0); bpy.context.view_layer.objects.active=o; return o
A=math.radians
foil(.30,1.0,.12,white,(1.62,0,.80),A(5)); RF=foil(.21,1.0,.11,red,(1.885,0,.845),A(8+REAR*1.0)); FF=[]; foil(.16,.98,.12,blk,(1.70,0,.50),A(8))
def plate(x0,x1,z0,z1,y,m,cutf=.05,t=.012):
    p=[(x0,z0+cutf),(x0+cutf,z0),(x1-cutf,z0),(x1,z0+cutf),(x1,z1-cutf*.4),(x1-cutf*.4,z1),(x0+cutf,z1),(x0,z1-cutf)]; n=8; v=[(x,y-t/2,z) for x,z in p]+[(x,y+t/2,z) for x,z in p]; o=add('Plate',v,[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],[m],smooth=False); w=o.modifiers.new('B','BEVEL'); w.width=.003; w.segments=2; return o
for s in (1,-1): 
    plate(1.56,2.12,.44,1.03,s*.51,white); cube((1.84,s*.5175,.985),(.44,.004,.045),red,.0); cube((1.84,s*.5175,.52),(.44,.004,.03),navy,.0)
    cube((1.72,s*.10,.58),(.16,.012,.46),blk,.003,(0,A(-8),0))
for s in (1,-1):
    foil(.27,.50,.11,white,(-1.60,0,.135),A(4),yc=s*.39); FF.append(foil(.15,.50,.11,red,(-1.355,0,.165),A(6+FRONT*.95),yc=s*.39)); plate(-1.66,-1.18,.06,.31,s*.647,white,.035); cube((-1.42,s*.655,.28),(.36,.004,.028),red,.0)
# --- wheels
def wheel(x,y,R,wd,s):
    pr=[(R*.60,-.5),(R*.70,-.52),(R*.88,-.53),(R*.965,-.49),(R*.995,-.43),(R,-.30),(R,0),(R,.30),(R*.995,.43),(R*.965,.49),(R*.88,.53),(R*.70,.52),(R*.60,.5)]; n=96
    v=[(x+r*math.cos(a),y+w*wd,R+r*math.sin(a)) for a in np.linspace(0,2*np.pi,n,endpoint=False) for r,w in pr]; m=len(pr); add('Tyre',v,[(i*m+j,((i+1)%n)*m+j,((i+1)%n)*m+j+1,i*m+j+1) for i in range(n) for j in range(m-1)],[rub])
    pr=[(R*.61,.50),(R*.575,.50),(R*.55,.42),(R*.53,.30),(R*.52,-.45)]; m=len(pr); v=[(x+r*math.cos(a),y+s*w*wd,R+r*math.sin(a)) for a in np.linspace(0,2*np.pi,n,endpoint=False) for r,w in pr]; add('Rim',v,[(i*m+j,((i+1)%n)*m+j,((i+1)%n)*m+j+1,i*m+j+1) for i in range(n) for j in range(m-1)],[alu])
    cyl((x,y+s*wd*.18,R),R*.53,.012,eng); cyl((x,y+s*wd*.14,R),R*.40,.018,steel); cyl((x,y+s*wd*.30,R),R*.17,.07,alu); cyl((x,y+s*wd*.44,R),R*.075,.05,gold,v=6)
    for k in range(8):
        a=k*math.pi/4+.2; o=cube((x+R*.34*math.cos(a),y+s*wd*.30,R+R*.34*math.sin(a)),(R*.42,.022,R*.095),alu,.006); o.rotation_euler=(0,-a,0)
    # side wall line
    tube([(x+R*.80*math.cos(a),y+s*wd*.532,R+R*.80*math.sin(a)) for a in np.linspace(0,2*np.pi,60,endpoint=False)],.0035,white,True)
for s in (1,-1):
    wheel(-1.02,s*.70,.28,.215,s); wheel(1.38,s*.70,.305,.29,s)
    for z in (.17,.36):
        for dx in (-.17,.17): tube([(-1.02+dx,s*.19,z+(.0 if z<.3 else -.02)),(-1.02,s*.60,z+.02)],.0105,blk,False,False); tube([(1.38+dx*1.2,s*.12,z-.02),(1.38,s*.57,z+.04)],.012,blk,False,False)
    tube([(-1.02,s*.16,.30),(-1.02,s*.59,.2)],.008,steel,False,False); tube([(1.45,s*.1,.4),(1.42,s*.57,.2)],.016,gold,False,False); tube([(1.38,s*.1,.29),(1.38,s*.57,.305)],.014,steel,False,False)
    tube([(-.27,s*.24,.55),(-.29,s*.44,.63)],.008,blk,False,False); o=cube((-.29,s*.49,.645),(.06,.17,.085),red,.02); cube((-.262,s*.49,.645),(.008,.145,.064),steel,.003)
# --- driver: the title screen's helmet
bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=1,location=(.27,0,.47)); o=bpy.context.object; o.scale=(.13,.205,.17); o.data.materials.append(navy); bpy.ops.object.shade_smooth()
with bpy.data.libraries.load(HELM,link=False) as (a,b): b.objects=[n for n in a.objects if n not in ('C','A') and not n.startswith('A.')]
e=bpy.data.objects.new('Helmet',None); sc.collection.objects.link(e)
for o in b.objects:
    if o is None: continue
    sc.collection.objects.link(o); o.parent=e
e.scale=(.0295,)*3; e.location=(.23,0,.605); e.rotation_euler=(0,0,A(4))
tube([(-.03,-.10,.56),(-.05,-.06,.62),(-.055,0,.64),(-.05,.06,.62),(-.03,.10,.56)],.012,blk)
# number roundels
bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial Black.ttf')
def text(t,loc,rot,size,m):
    c=bpy.data.curves.new('T','FONT'); c.body=t; c.size=size; c.font=bpy.data.fonts[-1]; c.align_x='CENTER'; c.align_y='CENTER'; c.extrude=.0008; c.materials.append(m); o=bpy.data.objects.new('T',c); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=rot; return o
text('REVS',(.30,-.6925,.235),(A(90),0,0),.17,white); text('REVS',(.30,.6925,.235),(A(90),0,A(180)),.17,white)
text('5',(1.84,-.5185,.76),(A(90),0,0),.27,red); text('5',(1.84,.5185,.76),(A(90),0,A(180)),.27,red)
# --- garage
fl=pm('Floor',(.115,.12,.135),.22,Coat_Weight=.35,Coat_Roughness=.12); nt=fl.node_tree; no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=2.2; no.inputs['Detail'].default_value=9; mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value=.16; mr.inputs['To Max'].default_value=.5; nt.links.new(no.outputs[0],mr.inputs[0]); nt.links.new(mr.outputs[0],next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Roughness'])
cube((0,1,-.05),(30,20,.1),fl,0); yel=pm('Yellow',(.75,.45,.02),.45)
for y in (-1.45,1.45): cube((0,y,.0015),(6.2,.07,.003),yel,0)
for x in (-3.07,3.07): cube((x,0,.0015),(.07,2.97,.003),yel,0)
wall=pm('Wall',(.40,.43,.50),.6); dado=pm('Dado',(.005,.012,.07),.4); cube((0,3.6,2.0),(30,.1,4),wall,0); cube((0,3.54,.55),(30,.04,1.1),dado,0); cube((0,3.53,1.13),(30,.05,.07),red,0); cube((0,3.53,1.21),(30,.05,.035),white,0)
for i,(x,y) in enumerate(((2.9,2.75),(3.55,2.9))):
    for k in range(4 if i else 3):
        zz=.145+.29*k; bpy.ops.mesh.primitive_torus_add(major_radius=.215,minor_radius=.095,major_segments=80,minor_segments=24,location=(x,y,zz)); o=bpy.context.object; o.scale=(1,1,1.5); o.data.materials.append(rub); bpy.ops.object.shade_smooth()
def chest(x,y):
    cube((x,y,.52),(.95,.5,.86),red,.02); [cube((x,y-.255,.2+.145*k),(.86,.012,.125),red,.006) for k in range(5)]; [cube((x,y-.268,.235+.145*k),(.62,.018,.018),steel,.004) for k in range(5)]; cube((x,y,.965),(.99,.54,.03),blk,.008); [cyl((x+a,y+b,.05),.05,.04,blk) for a in (-.4,.4) for b in (-.18,.18)]
chest(-2.6,3.0); chest(-3.65,3.0)
for x in (-1.9,1.2): 
    for q in (0,): cube((x+.35,3.5,2.35),(2.3,.03,.05),pm('Tube',(1,1,1),.3,Emission_Color=(.8,.9,1,1),Emission_Strength=5.),0)
def area(loc,size,e,col=(1,1,1),tgt=(0,0,.4),sy=None):
    l=bpy.data.lights.new('A','AREA'); l.energy=e; l.color=col; l.size=size
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('Light',l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-1.2,-.4,4.2),.5,190,(1,.97,.92),(-1.2,-.2,0),5); area((1.3,-.4,4.2),.5,190,(1,.97,.92),(1.3,-.2,0),5); area((-5,-4.5,2.6),2.4,230,(.85,.92,1)); area((5,-3,2.4),1.6,170,(1,.78,.6)); area((0,2.6,3.6),5,120,(.6,.75,1),(0,3.5,.8),.5)
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.10,.13,.2,1); bg.inputs[1].default_value=.6
cam=bpy.data.cameras.new('C'); cam.lens=60; cam.sensor_width=36; co=bpy.data.objects.new('Cam',cam); sc.collection.objects.link(co); sc.camera=co
T0=Vector((.10,0,.405)); d=Vector((-.50,-.83,.245)).normalized(); co.location=T0+d*8.15; xa=Vector((0,0,1)).cross(d).normalized(); co.rotation_euler=Matrix((xa,d.cross(xa),d)).transposed().to_euler()
sc.render.engine='CYCLES'; cp=bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type='METAL'; cp.get_devices(); [setattr(q,'use',True) for q in cp.devices]; sc.cycles.device='GPU'; sc.cycles.samples=SAMP; sc.cycles.use_denoising=True; sc.render.resolution_x=RX; sc.render.resolution_y=RY
sc.view_settings.view_transform='AgX'
try: sc.view_settings.look='AgX - Medium High Contrast'
except TypeError: pass
sc.view_settings.exposure=.12; sc.render.image_settings.file_format='PNG'; sc.cycles.seed=0
# each flap at every setting, just the part of the picture it moves in (x0,y0,x1,y1 of 2048 x 900): bake.py uses these
SWEEP=sys.argv[sys.argv.index('--')+8:]
if SWEEP:
    r=sc.render; r.use_border=True; r.use_crop_to_border=True
    for which,(x0,y0,x1,y1) in (('rear',(1370,60,1840,400)),('front',(215,480,625,800))):
        r.border_min_x,r.border_max_x,r.border_min_y,r.border_max_y=x0/2048,x1/2048,1-y1/900,1-y0/900
        for i in range(41):
            RF.rotation_euler=(0,-A(8+(i if which=='rear' else 20)),0)
            for f in FF: f.rotation_euler=(0,-A(6+(i if which=='front' else 20)*.95),0)
            r.filepath=f'{SWEEP[0]}/{which}_{i:02d}.png'; bpy.ops.render.render(write_still=True)
    sys.exit(0)
sc.render.filepath=OUT; bpy.ops.render.render(write_still=True); bpy.ops.wm.save_as_mainfile(filepath=OUT.replace('.png','.blend'))
