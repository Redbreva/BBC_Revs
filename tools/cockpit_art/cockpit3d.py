"""The inside of the car, seen from the driver's seat, built into the pits car (Blender/Pits_car.blend).
Run inside Blender, on screen or headless; TEX is the folder faces.py wrote. Running it again rebuilds it."""
import bpy,math,os
import numpy as np
from mathutils import Vector,Matrix
TEX=globals().get('TEX') or os.environ['COCKPIT_TEX']
sc=bpy.context.scene; A=math.radians
def coll(n):
    c=bpy.data.collections.get(n) or bpy.data.collections.new(n)
    if n not in sc.collection.children: sc.collection.children.link(c)
    return c
CK=coll('Cockpit')
for o in list(CK.objects):
    if o.name.startswith('ck ') : bpy.data.objects.remove(o,do_unlink=True)
for m in list(bpy.data.materials):   # start the materials afresh, but for the tyres' own (they stay on the pits car's tyres)
    if m.name.startswith('ck ') and m.name!='ck Tread': bpy.data.materials.remove(m)
# --- the view: layout units are the game's 320 x 208; line 99 is the horizon. P gives the point d metres ahead that is seen at (u,v)
E=Vector((.20,0,.635)); F=299.6; K=.9375
def P(u,v,d): return Vector((E.x-d,E.y+(u-160)/F*d,E.z+(99-v)*K/F*d))
U=lambda n,d:n/F*d   # n units across, at depth d, in metres
# --- materials
def bsdf(m): return next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
def mat(n,col,rough=.5,metal=0.,**k):
    m=bpy.data.materials.get('ck '+n) or bpy.data.materials.new('ck '+n); m.use_nodes=True; b=bsdf(m); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    for q,v in k.items(): b.inputs[q.replace('_',' ')].default_value=v
    return m
def noisy(m,scale,strength,dist=.0004,vor=False):
    nt=m.node_tree
    if any(n.type=='BUMP' for n in nt.nodes): return m
    t=nt.nodes.new('ShaderNodeTexVoronoi' if vor else 'ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; b=nt.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=strength; b.inputs['Distance'].default_value=dist
    c=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(c.outputs['Object'],t.inputs['Vector']); nt.links.new(t.outputs[0],b.inputs['Height']); nt.links.new(b.outputs[0],bsdf(m).inputs['Normal']); return m
def picture(n,rough=.45,emit=0.):
    m=mat(n,(1,1,1),rough); nt=m.node_tree
    if not any(x.type=='TEX_IMAGE' for x in nt.nodes):
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(TEX+'/'+n+'.png',check_existing=True); nt.links.new(t.outputs[0],bsdf(m).inputs['Base Color'])
        if emit: nt.links.new(t.outputs[0],bsdf(m).inputs['Emission Color']); bsdf(m).inputs['Emission Strength'].default_value=emit
    return m
panel=noisy(mat('Panel',(.030,.031,.034),.50),900,.30); leather=noisy(mat('Leather',(.013,.012,.012),.50),650,.22,.0004); rubber=mat('Edging',(.012,.012,.013),.7)
chrome=mat('Chrome',(.80,.81,.84),.17,1.); alu=noisy(mat('Brushed',(.62,.63,.66),.34,1.),300,.12); red=mat('Red',(.55,.012,.012),.3,Coat_Weight=.6); white=mat('Knob white',(.80,.80,.76),.35); black=mat('Gloss black',(.012,.012,.014),.18,Coat_Weight=.5)
needle=mat('Needle',(.9,.9,.86),.5); thread=mat('Thread',(.5,.02,.02),.7); lampoff=mat('Lamp off',(.16,.006,.006),.15,Coat_Weight=1.); glassmat=mat('Glass',(1,1,1),.03,Transmission_Weight=1.,IOR=1.02,Alpha=.08)
livery=bpy.data.materials['Livery']
# --- helpers
def add(n,v,f,ms,smooth=True,uv=None):
    m=bpy.data.meshes.new('ck '+n); m.from_pydata([tuple(map(float,q)) for q in v],[],f); m.validate(); o=bpy.data.objects.new('ck '+n,m); CK.objects.link(o)
    for x in ms: m.materials.append(x)
    if uv:
        l=m.uv_layers.new()
        for p in m.polygons:
            for li,vi in zip(p.loop_indices,p.vertices): l.data[li].uv=uv[vi]
    if smooth: m.shade_smooth()
    return o
def tube(n,pts,r,m,closed=False,res=10):
    c=bpy.data.curves.new('ck '+n,'CURVE'); c.dimensions='3D'; c.bevel_depth=r; c.bevel_resolution=8; c.use_fill_caps=True; c.resolution_u=res; s=c.splines.new('NURBS' if len(pts)>3 else 'POLY'); s.points.add(len(pts)-1)
    for p,q in zip(s.points,pts): p.co=(*q,1)
    s.use_cyclic_u=closed
    if len(pts)>3: s.order_u=4; s.use_endpoint_u=not closed
    o=bpy.data.objects.new('ck '+n,c); CK.objects.link(o); c.materials.append(m); return o
def lathe(n,prof,m,at,axis=Vector((1,0,0)),seg=96,uvdisc=False):
    """prof: (radius, height along axis); the axis points at the driver"""
    axis=axis.normalized(); r=Vector((0,1,0)); up=axis.cross(r).normalized(); r=up.cross(axis)
    v=[at+axis*h+r*(q*math.sin(a))+up*(q*math.cos(a)) for q,h in prof for a in np.linspace(0,2*np.pi,seg,endpoint=False)]; k=len(prof)
    f=[(i*seg+j,i*seg+(j+1)%seg,(i+1)*seg+(j+1)%seg,(i+1)*seg+j) for i in range(k-1) for j in range(seg)]
    o=add(n,v,f,[m] if not isinstance(m,list) else m); return o
def disc(n,rad,m,at,axis=Vector((1,0,0)),seg=96,uv=True):
    axis=axis.normalized(); r=Vector((0,1,0)); up=axis.cross(r).normalized(); r=up.cross(axis); an=np.linspace(0,2*np.pi,seg,endpoint=False)
    v=[at+r*(rad*math.sin(a))+up*(rad*math.cos(a)) for a in an]; o=add(n,v,[tuple(range(seg))],[m],False,[(.5+.5*math.sin(a),.5+.5*math.cos(a)) for a in an])
    return o
def ball(n,at,r,m,sc3=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=r,location=at); o=bpy.context.object; o.name='ck '+n; o.scale=sc3; o.data.materials.append(m); o.data.shade_smooth()
    for c in o.users_collection: c.objects.unlink(o)
    CK.objects.link(o); return o
def box(n,at,size,m,bev=.002,rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1,location=at); o=bpy.context.object; o.name='ck '+n; o.dimensions=size; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); o.data.materials.append(m)
    if rot: o.rotation_euler=rot
    if bev: b=o.modifiers.new('B','BEVEL'); b.width=bev; b.segments=4; o.data.shade_smooth()
    for c in o.users_collection: c.objects.unlink(o)
    CK.objects.link(o); return o
# --- what the pits car has that this view does without
for o in bpy.data.objects:
    if o.name.startswith('Screen'): o.hide_render=True; o.hide_viewport=True
    if o.type=='CURVE' and o.name.startswith('Tube') and len(o.data.splines) and len(o.data.splines[0].points)==5 and abs(o.data.splines[0].points[2].co.x+.055)<.002: o.hide_render=True; o.hide_viewport=True; print('old wheel hidden',o.name)
for o in bpy.data.objects:   # the pits car's thick rim round the opening: a thinner one is made below
    if o.type=='CURVE' and not o.name.startswith('ck ') and len(o.data.splines) and len(o.data.splines[0].points)==60 and o.data.bevel_depth>.0109 and abs(o.data.splines[0].points[0].co.y)<.01 and abs(o.data.splines[0].points[0].co.x-.535)<.01: o.hide_render=True; o.hide_viewport=True; print('old rim hidden',o.name)
def mirrorpart(o):
    c=o.matrix_world.translation
    if o.type=='MESH' and abs(c.x+.28)<.03 and abs(abs(c.y)-.49)<.02 and c.z>.6: return True
    return o.type=='CURVE' and len(o.data.splines)==1 and len(o.data.splines[0].points)==2 and abs(o.data.splines[0].points[0].co.x+.27)<.002 and abs(abs(o.data.splines[0].points[0].co.y)-.24)<.002
for o in bpy.data.objects:
    if not o.name.startswith('ck ') and mirrorpart(o): o.hide_render=True; o.hide_viewport=True
# --- the front tyres, close to for once: three grooves and a worn, dusty tread
for o in bpy.data.objects:
    if o.name.startswith('Tyre'):
        vs=o.data.vertices; cx=sum(v.co.x for v in vs)/len(vs)
        if cx<0:
            R=.28; wd=.215; cy=sum(v.co.y for v in vs)/len(vs)
            for k in (-.28,0,.28):
                ring=[(cx+(R+.0006)*math.cos(a),cy+k*wd,R+(R+.0006)*math.sin(a)) for a in np.linspace(0,2*np.pi,96,endpoint=False)]; tube('Groove',ring,.0042,rubber,True,4)
            if not o.data.materials[0].name.startswith('ck'): 
                tm=noisy(mat('Tread',(.030,.029,.028),.88),260,.5,.0012); o.data.materials[0]=tm
# --- wider opening, up to the dash
tub=bpy.data.objects['Tub']; XD=-.305; HW=.222
bx=box('Opening',(XD+.32,0,.62),(.68,HW*2,.56),panel,0); bx.hide_render=True; bx.hide_viewport=True; bx.display_type='WIRE'
for m in [m for m in tub.modifiers if m.name=='ck']: tub.modifiers.remove(m)
bo=tub.modifiers.new('ck','BOOLEAN'); bo.object=bx; bo.operation='DIFFERENCE'; bo.solver='EXACT'
X=[-1.62,-1.38,-1.0,-.55,-.15,.25,.62]; WI=[.05,.165,.20,.255,.30,.315,.30]; BO=[.115,.085,.065,.05,.045,.045,.045]; TO=[.165,.265,.375,.50,.575,.60,.60]
def cr(ys,x):
    m=np.gradient(ys,X); i=int(np.clip(np.searchsorted(X,x)-1,0,len(X)-2)); h=X[i+1]-X[i]; t=(x-X[i])/h
    return (2*t**3-3*t**2+1)*ys[i]+(t**3-2*t**2+t)*h*m[i]+(-2*t**3+3*t**2)*ys[i+1]+(t**3-t**2)*h*m[i+1]
def skin(x,y):
    w,b,t=cr(WI,x),cr(BO,x),cr(TO,x); return (b+t)/2+(t-b)/2*(1-min(abs(y)/w,1)**3)**(1/3)
# --- the cowl: rises from the nose to a lip in front of the driver
XL=-.262; XP=-.47; CW=.236   # the lip, and the crest further forward, so the paintwork shows from the seat
TOP=P(160,118,E.x-XP).z; LIP=P(160,126.5,E.x-XL).z
def cowl(x,y):
    b=max(1-(abs(y)/CW)**2.7,0)**.85
    if x<XP: t=np.clip((x+1.10)/(XP+1.10),0,1); h=(TOP-skin(XP,0))*t*t*(3-2*t)
    else: t=(x-XP)/(XL-XP); h=(TOP+(LIP-TOP)*t**1.8)-skin(x,0)
    return skin(x,y)+.0015+h*b
nx,ny=60,81; xs=np.linspace(-1.10,XL,nx); ys=np.linspace(-CW,CW,ny)
o=add('Cowl',[(x,y,cowl(x,y)) for x in xs for y in ys],[(i*ny+j,i*ny+j+1,(i+1)*ny+j+1,(i+1)*ny+j) for i in range(nx-1) for j in range(ny-1)],[livery])
so=o.modifiers.new('S','SOLIDIFY'); so.thickness=.003; so.offset=-1
tube('Cowl edge',[(XL+.001,y,cowl(XL,y)-.0018) for y in np.linspace(-CW,CW,41)],.0042,rubber)
for y in np.linspace(-.2,.2,13): ball('Rivet',(XL-.016,y,cowl(XL-.016,y)+.0003),.0026,alu,(1,1,.5))
for s in (-1,1): tube('Opening edge',[(x,s*HW,skin(x,HW)+.0015) for x in np.linspace(XL-.03,.36,24)],.0046,rubber)
# --- dash panel
DD=E.x-XD   # its depth from the eye
n=60; yy=np.linspace(-HW-.004,HW+.004,n)
add('Dash',[(XD,y,z) for y in yy for z in (.36,cowl(XD,y)-.002)],[(2*i,2*i+1,2*i+3,2*i+2) for i in range(n-1)],[panel],False)
FRONT=Vector((1,0,0))
def gauge(name,u,v,units,face,ang=None,length=.72):
    c=P(u,v,DD); r=U(units,DD); c=c+FRONT*.001
    lathe(name+' bezel',[(r*1.10,0),(r*1.10,.007),(r*1.075,.0105),(r*1.03,.0112),(r*.985,.009),(r*.965,.003)],chrome,c)
    disc(name+' face',r*.985,picture(face,.55),c+FRONT*.0025)
    if ang is not None:
        a=A(ang); d=Vector((0,math.sin(a),math.cos(a))); q=Vector((0,math.cos(a),-math.sin(a))); b=c+FRONT*.0052; w=r*.028
        add(name+' needle',[b-d*r*.18+q*w*1.3,b-d*r*.18-q*w*1.3,b+d*r*length-q*w*.35,b+d*r*length+q*w*.35],[(0,1,2,3)],[needle],False).modifiers.new('S','SOLIDIFY').thickness=.0008
    lathe(name+' hub',[(r*.10,.003),(r*.10,.0068),(r*.085,.0082),(.0001,.0086)],black,c,seg=48)
    return c,r
gauge('Revs',160,175,31.5,'face_rpm')
gauge('Oil',100,206.5,26,'face_oil',14); gauge('Water',220,206.5,26,'face_water',-6)
# switches, labels, the assisted steering lamp
def switch(u,v,label,up=True,kind='toggle',below=7.2):
    c=P(u,v,DD)+FRONT*.001; r=U(2.9 if kind=='toggle' else 2.5,DD)
    lathe(label+' nut',[(r*1.25,0),(r*1.25,.0022),(r*1.0,.0032),(r*.7,.0034),(r*.62,.0060),(.0001,.0062)],chrome,c,seg=6 if kind=='toggle' else 48)
    if kind=='toggle':
        t=Vector((.0125,0,.0095 if up else -.0095)); tube(label+' lever',[c+FRONT*.005,c+t],.0017,chrome); ball(label+' tip',c+t,.0029,chrome)
    else: ball(label+' cap',c+FRONT*.004,r*.95,red if kind=='button' else lampoff,(.7,1,1))
    w,h=U(12.8,DD),U(3.2,DD); q=P(u,v+below,DD)+FRONT*.0008
    add(label+' label',[q+Vector((0,-w/2,-h/2)),q+Vector((0,w/2,-h/2)),q+Vector((0,w/2,h/2)),q+Vector((0,-w/2,h/2))],[(0,1,2,3)],[picture('label_'+label,.6)],False,[(0,0),(1,0),(1,1),(0,1)])
switch(104,164,'IGN'); switch(118,164,'PUMP'); switch(202,164,'RAIN'); switch(216,164,'START',kind='button'); switch(197.5,151,'CAS',kind='lamp',below=5.2)
for u,v in ((62,170),(258,170),(82,150),(238,150)):
    c=P(u,v,DD); lathe('Screw',[(.0042,0),(.0042,.0012),(.003,.002),(.0001,.0021)],alu,c+FRONT*.0008,seg=32); box('Slot',c+FRONT*.0030,(.0006,.0058,.0010),black,0,(A(35),0,0))
# --- steering wheel: its own empty, so it can be turned
DW=.415; WC=P(160,232,DW); RIM=U(232-133.5,DW)*K; G=.0098
wh=bpy.data.objects.new('ck Wheel',None); CK.objects.link(wh); wh.empty_display_size=.03
tilt=A(12)   # the top leans away from the driver
wh.matrix_world=Matrix.Translation(WC)@Matrix.Rotation(-tilt,4,'Y')
def part(o): o.parent=wh; return o
def local(fn):   # build round the origin, then hang on the empty
    return part(fn())
nr,ns=160,28
def rimmesh():
    v=[];f=[];mi=[]
    for i in range(nr):
        a=2*np.pi*i/nr
        for j in range(ns):
            b=2*np.pi*j/ns; g=G*(1-.10*max(0,math.cos(b-math.pi))) ; q=RIM+g*math.cos(b); v.append((g*1.05*math.sin(b),q*math.sin(a),q*math.cos(a)))
    for i in range(nr):
        mid=((i+.5)/nr*360+180)%360-180
        for j in range(ns): f.append((i*ns+j,((i+1)%nr)*ns+j,((i+1)%nr)*ns+(j+1)%ns,i*ns+(j+1)%ns)); mi.append(1 if abs(mid)<4.6 else 0)
    o=add('Rim',v,f,[leather,red]); o.data.polygons.foreach_set('material_index',mi); return o
local(rimmesh)
for k in range(120):   # stitches round the inside of the rim
    a=2*np.pi*k/120
    if abs((math.degrees(a)+180)%360-180)<6: continue
    q=RIM-G*.86; d=Vector((0,math.sin(a),math.cos(a))); t=Vector((0,math.cos(a),-math.sin(a))); c=d*q+Vector((G*.55,0,0)); part(tube('Stitch',[c-t*.0021-Vector((.0008,0,0)),c+t*.0021+Vector((.0008,0,0))],.00042,thread))
def spoke(a):
    L0,L1,w0,w1=.028,RIM-G*.4,.0155,.0105; d=Vector((0,math.sin(a),math.cos(a))); t=Vector((0,math.cos(a),-math.sin(a))); m=24
    v=[]; f=[]; holes=[(L0+.018+.0155*i,.0048-.0005*i) for i in range(5)]
    o=add('Spoke',[d*l+t*(s*w)+Vector((-.012*(1-(l-L0)/(L1-L0)),0,0)) for l,w in ((L0,w0),(L1,w1)) for s in (-1,1)],[(0,1,3,2)],[alu],False); q=o.modifiers.new('S','SOLIDIFY'); q.thickness=.0032; q.offset=0
    for i,(l,r) in enumerate(holes):
        x=-.012*(1-(l-L0)/(L1-L0)); part(lathe('Hole',[(r*1.18,.0016),(r*1.10,.0025),(r,.0026),(r*.97,.0018),(.0001,.0018)],[rubber],d*l+Vector((x,0,0)),seg=32))
    return o
for a in (90,270,180): local(lambda:spoke(A(a)))
local(lambda:lathe('Boss',[(.034,-.022),(.034,-.004),(.031,.001),(.026,.003),(.0245,.0005),(.0001,.0005)],black,Vector((0,0,0))))
for k in range(6): part(ball('Boss bolt',Vector((.0035,.0285*math.sin(A(60*k)),.0285*math.cos(A(60*k)))),.0026,chrome,(.6,1,1)))
tube('Column',[P(160,233,DW+.02),P(160,240,DD+.02)],.013,black)
# --- gear lever
DG=.36; g=P(280,194,DG); KR=U(11.5,DG); KA=(E-g).normalized(); lever=[g-KA*KR*.9,g+Vector((-.016,.006,-.05)),g+Vector((-.02,.012,-.14))]; tube('Gear lever',lever,.0042,chrome); ivory=mat('Ivory',(.52,.36,.165),.26,Coat_Weight=.5,Coat_Roughness=.08,Subsurface_Weight=.25,Subsurface_Scale=.004)
KR=U(9.6,DG); kn=ball('Gear knob',Vector((0,0,0)),KR,ivory)   # one ivory ball: the game prints the gear on it
q=(g-E).normalized(); rad=Vector((0,120,-83)).normalized(); w0=rad-q*rad.dot(q); w0.normalize(); sq=Matrix.Scale(abs(q.x)*.99,4,w0)   # so far off centre a wide view stretches a ball outwards: made that much narrower, it looks round
kn.data.transform(sq); kn.matrix_world=Matrix.Translation(g)
lathe('Gear collar',[(.0058,-.004),(.0062,.0),(.0058,.005),(.0044,.006)],chrome,g+Vector((-.006,.002,-KR*1.16)),Vector((0,0,1)),seg=48)
# --- mirrors: the glass where the game draws the cars behind
DM=.95; sky=mat('Mirror sky',(0,0,0),.4)
nt=sky.node_tree
if not any(x.type=='VALTORGB' for x in nt.nodes):
    tc=nt.nodes.new('ShaderNodeUVMap'); sp=nt.nodes.new('ShaderNodeSeparateXYZ'); ra=nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(tc.outputs[0],sp.inputs[0]); nt.links.new(sp.outputs[1],ra.inputs[0]); nt.links.new(ra.outputs[0],bsdf(sky).inputs['Emission Color']); bsdf(sky).inputs['Emission Strength'].default_value=1
    e=ra.color_ramp.elements; e[0].position=0; e[0].color=(.028,.036,.022,1); e[1].position=1; e[1].color=(.30,.46,.74,1); q=e.new(.40); q.color=(.055,.075,.05,1); q=e.new(.42); q.color=(.62,.74,.86,1)
def rrect(w,h,r,n=10):
    out=[]
    for cx,cz,a0 in ((w/2-r,h/2-r,0),(w/2-r,-h/2+r,90),(-w/2+r,-h/2+r,180),(-w/2+r,h/2-r,270)):
        for i in range(n): a=A(a0+90*i/(n-1)); out.append((cx+r*math.sin(a),cz+r*math.cos(a)))
    return out
for s,u in ((-1,20.5),(1,299.5)):
    c=P(u,143.5,DM); ax=(E-c).normalized(); ax.z=0; ax=Vector((1,0,0)); w,h=U(28.6,DM),U(18.6,DM)*K; secs=[(1.22,1.30,.000),(1.24,1.34,-.004),(1.20,1.28,-.030),(.95,.95,-.055),(.45,.42,-.068)]
    v=[];
    rr=[(1.03,1.05,.0005)]+secs
    for a,b,x in rr: v+=[c+Vector((x,y,z)) for y,z in rrect(w*a,h*b,h*.30)]
    m=len(v)//len(rr); f=[(i*m+j,i*m+(j+1)%m,(i+1)*m+(j+1)%m,(i+1)*m+j) for i in range(len(rr)-1) for j in range(m)]+[tuple(range((len(rr)-1)*m,len(rr)*m))]
    add('Mirror',v,f,[red]); q=rrect(w*1.03,h*1.05,h*.28); add('Mirror glass',[c+Vector((-.001,y,z)) for y,z in q],[tuple(range(len(q)))],[sky],False,[(.5+y/w/1.03,.5+z/h/1.05) for y,z in q])
    yb=s*.20; xb=-.70; tube('Mirror stalk',[c+Vector((-.03,-s*w*.30,-h*.5)),Vector((xb,yb,skin(xb,yb)-.004))],.0062,black); tube('Mirror stalk',[c+Vector((-.035,-s*w*.45,-h*.3)),Vector((xb-.10,yb-s*.01,skin(xb-.10,yb-s*.01)-.004))],.0045,black)
# --- daylight: a high sun over the driver's left shoulder, and light from the sky into the cockpit
so=bpy.data.objects['Sun']; so.rotation_euler=Vector((-.55,.42,-.95)).to_track_quat('-Z','Y').to_euler(); so.data.energy=4.2; so.data.angle=.03
ld=bpy.data.lights.get('ck Fill') or bpy.data.lights.new('ck Fill','AREA'); ld.size=.7; ld.energy=5.5; ld.color=(.86,.92,1); lo=bpy.data.objects.new('ck Fill',ld); CK.objects.link(lo); lo.location=(.55,-.15,1.25); lo.rotation_euler=(Vector((-.3,0,.48))-lo.location).to_track_quat('-Z','Y').to_euler()
cdm=mat('Card',(0,0,0),1,0,Emission_Color=(.75,.80,.88,1),Emission_Strength=.55); cd=add('Card',[(.95,-.9,.1),(.95,.9,.1),(.80,.9,1.5),(.80,-.9,1.5)],[(0,1,2,3)],[cdm],False); cd.visible_camera=False; cd.visible_shadow=False; cd.visible_diffuse=False   # only for the chrome to reflect
bg=next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.50,.66,.95,1); bg.inputs[1].default_value=1.15
bpy.context.view_layer.update(); print('cockpit built',len(CK.objects),'parts')
