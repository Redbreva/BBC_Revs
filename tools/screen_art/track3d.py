"""Hi-Res track select: a miniature of a circuit, from the same centreline the game's map uses (M)."""
import bpy,sys,math,json,random,numpy as np
from mathutils import Vector
NAME,OUT,RES,SAMP,CIRC,START=sys.argv[sys.argv.index('--')+1:][:6]; RES=int(RES); SAMP=int(SAMP); START=int(START)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; random.seed(7); rng=np.random.default_rng(7)
P=np.array(json.load(open(CIRC))[NAME],float); n0=len(P)
def cg(a,s):
    k=np.arange(-int(4*s),int(4*s)+1); w=np.exp(-.5*(k/s)**2); w/=w.sum(); m=len(k)//2; return np.stack([np.convolve(np.r_[a[-m:,i],a[:,i],a[:m,i]],w,'valid') for i in range(a.shape[1])],1)
P=cg(P,2.2); lo,hi=P.min(0),P.max(0); size=hi-lo; k=10/max(size[1],size[0]*.95); P=(P-(lo+hi)/2)*k; HX,HY=size*k/2
t0=np.r_[0,np.cumsum(np.hypot(*np.diff(np.r_[P,P[:1]],axis=0).T))]; N=2400; s=np.linspace(0,t0[-1],N+1)[:-1]; Q=np.r_[P,P[:1]]
C=cg(np.stack([np.interp(s,t0,Q[:,i]) for i in (0,1)],1),4); LEN=t0[-1]; st=int(t0[START%n0]/LEN*N)
T=np.roll(C,-1,0)-np.roll(C,1,0); T/=np.linalg.norm(T,axis=1,keepdims=True); NM=np.stack([-T[:,1],T[:,0]],1)
an=np.unwrap(np.arctan2(T[:,1],T[:,0])); cur=(np.roll(an,-6)-np.roll(an,6)); cur=(cur+np.pi)%(2*np.pi)-np.pi; cur/= (12*LEN/N); cur=cg(cur[:,None],10)[:,0]
def pm(name,col,rough=.6,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m,b
def mesh(name,v,f,mats,mi=None,smooth=False):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(map(float,p)) for p in v],[],[tuple(map(int,q)) for q in f]); [me.materials.append(m) for m in mats]
    if mi is not None: me.polygons.foreach_set('material_index',np.array(mi,np.int32))
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
def ribbon(name,a,b,z,mats,mi=None,sel=None):
    a=np.broadcast_to(a,(N,)); b=np.broadcast_to(b,(N,)); L=C+NM*a[:,None]; R=C+NM*b[:,None]; v=np.r_[np.c_[L,np.full(N,z)],np.c_[R,np.full(N,z)]]; i=np.arange(N); j=(i+1)%N; f=np.stack([i,j,j+N,i+N],1); ids=np.ones(N,bool) if sel is None else sel
    return mesh(name,v,f[ids],mats,None if mi is None else mi[ids])
W=.17
asph,_=pm('Asphalt',(.045,.047,.054),.75); white,_=pm('White',(.85,.86,.88),.5); red,_=pm('Red',(.62,.012,.018),.45); verge,_=pm('Verge',(.17,.30,.05),.95); gravel,_=pm('Gravel',(.52,.40,.23),1.0); black,_=pm('Black',(.02,.02,.025),.6)
ribbon('Verge',W+.13,-W-.13,.012,[verge]); ribbon('Edge',W+.022,-W-.022,.03,[white]); ribbon('Track',W,-W,.036,[asph])
i=np.arange(N); al=((s/.11).astype(int)%2); hot=np.abs(cur)>.42; hot=np.convolve(np.r_[hot[-15:],hot,hot[:15]],np.ones(31),'valid')>0
ribbon('KerbL',W+.075,W+.015,.044,[red,white],al,hot); ribbon('KerbR',-W-.015,-W-.075,.044,[red,white],al,hot)
big=np.clip((np.abs(cur)-.75)/.6,0,1); big=cg(big[:,None],14)[:,0]; side=-np.sign(cg(cur[:,None],20)[:,0]); a=side*(W+.1); b=side*(W+.1+.42*big); g=big>.05
ribbon('Gravel',a,b,.016,[gravel],None,g)
# start line, chequered, with a gantry
def at(d,o): j=(st+int(round(d/LEN*N)))%N; return C[j]+NM[j]*o
v=[];f=[];mi=[]
for r in range(3):
    for c in range(8):
        q=[at(r*.05,-W+c*W/4),at(r*.05,-W+(c+1)*W/4),at((r+1)*.05,-W+(c+1)*W/4),at((r+1)*.05,-W+c*W/4)]; b0=len(v); v+=[(*p,.042) for p in q]; f.append((b0,b0+1,b0+2,b0+3)); mi.append((r+c)%2)
mesh('Start',v,f,[white,black],mi)
def box(c,sz,rot,m,bev=.0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=c); o=bpy.context.object; o.scale=sz; o.rotation_euler=(0,0,rot); o.data.materials.append(m)
    if bev: w=o.modifiers.new('B','BEVEL'); w.width=bev; w.segments=3
    return o
rot=math.atan2(T[st][1],T[st][0]); c0=C[st]
for sd in (1,-1): p=at(0,sd*(W+.13)); box((*p,.24),(.045,.045,.48),rot,white)
box((*c0,.47),(.06,2*W+.34,.13),rot,red,.012)
# stands and pit building beside the start straight, on whichever side is clear
def clear(p,ig=0): return np.min(np.hypot(*(C-p).T))
def fits(d,o): return min(clear(at(d+e,0)*0+C[(st+int(round((d+e)/LEN*N)))%N]+NM[(st+int(round((d+e)/LEN*N)))%N]*o) for e in (-.5,0,.5))
conc,_=pm('Concrete',(.62,.64,.68),.7); seat,_=pm('Seats',(.02,.09,.42),.5); glass,_=pm('Glass',(.03,.06,.1),.1,Metallic=.3); occupied=[]
def inside(p,m=.35): return abs(p[0])<HX+MX-m and abs(p[1])<HY+MY-m
MX=MY=.85
def put(kind,d,sd):
    o=sd*(W+.55); j=(st+int(round(d/LEN*N)))%N; p=C[j]+NM[j]*o; r=math.atan2(T[j][1],T[j][0]); ends=[p+T[j]*e for e in (-.55,0,.55)]
    if min(clear(e) for e in ends)<W+.3 or not all(inside(e) for e in ends) or any(np.hypot(*(p-q))<1.25 for q in occupied): return False
    if kind=='stand' and (NM[j]*sd)[1]<-.45: return False
    occupied.append(p); nx=NM[j]*sd
    if kind=='stand':
        for q in range(5): box((*(p+nx*(.09*q-.18)),.05+.04*q),(1.05,.09,.10+.08*q),r,seat if q%2 else conc)
        box((*(p+nx*.2),.60),(1.12,.34,.03),r,white); [box((*(p+T[j]*e+nx*.3),.3),(.03,.03,.6),r,conc) for e in (-.5,.5)]
    else:
        box((*p,.15),(1.15,.34,.3),r,white,.015); box((*(p-nx*.172),.13),(1.05,.012,.16),r,glass); box((*p,.32),(1.22,.42,.05),r,red,.01)
    return True
for sd in (1,-1):
    if put('pits',.75,sd): 
        [put('stand',d,-sd) for d in (.6,-.75,1.9)]; put('stand',-.8,sd); break
for fr in (.2,.38,.55,.72,.87): 
    for sd in (1,-1):
        if put('stand',fr*LEN,sd): break
# ground slab: grass, mown bands, earth below
def rrect(hx,hy,r,n=16): return [(sx*(hx-r)+r*math.cos(a),sy*(hy-r)+r*math.sin(a)) for sx,sy,a0 in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)) for a in [math.radians(a0+90*i/n) for i in range(n+1)]]
def slab(hx,hy,r,z0,z1,m,bev):
    p=rrect(hx,hy,r); n=len(p); o=mesh('Slab',[(*q,z0) for q in p]+[(*q,z1) for q in p],[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],[m]); w=o.modifiers.new('B','BEVEL'); w.width=bev; w.segments=4; w.limit_method='ANGLE'; return o
grass,gb=pm('Grass',(.10,.24,.03),.95); nt=grass.node_tree; nn=nt.nodes.new; tc=nn('ShaderNodeTexCoord'); no=nn('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=1.1; no.inputs['Detail'].default_value=8; wv=nn('ShaderNodeTexWave'); wv.inputs['Scale'].default_value=.62; mp=nn('ShaderNodeMapping'); mp.inputs['Rotation'].default_value=(0,0,.6)
r1=nn('ShaderNodeValToRGB'); r1.color_ramp.elements[0].color=(.045,.15,.015,1); r1.color_ramp.elements[1].color=(.15,.31,.04,1); r1.color_ramp.elements[0].position=.3; r1.color_ramp.elements[1].position=.72
mx=nn('ShaderNodeMath'); mx.operation='MULTIPLY_ADD'; mx.inputs[1].default_value=.12; nt.links.new(tc.outputs['Object'],no.inputs['Vector']); nt.links.new(tc.outputs['Object'],mp.inputs[0]); nt.links.new(mp.outputs[0],wv.inputs['Vector']); nt.links.new(wv.outputs[0],mx.inputs[0]); nt.links.new(no.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],r1.inputs[0]); nt.links.new(r1.outputs[0],gb.inputs['Base Color'])
fine=nn('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value=60; bp=nn('ShaderNodeBump'); bp.inputs['Strength'].default_value=.5; bp.inputs['Distance'].default_value=.03; nt.links.new(tc.outputs['Object'],fine.inputs['Vector']); nt.links.new(fine.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs[0],gb.inputs['Normal'])
earth,_=pm('Earth',(.13,.065,.03),.95); plinth,_=pm('Plinth',(.012,.02,.055),.25,Coat_Weight=1.0)
slab(HX+MX,HY+MY,.7,-.16,0,grass,.05); slab(HX+MX-.02,HY+MY-.02,.69,-.42,-.15,earth,.02); slab(HX+MX+.12,HY+MY+.12,.8,-.62,-.41,plinth,.04)
# trees
kinds=[]; trunk,_=pm('Trunk',(.10,.05,.025),.9)
for c in ((.03,.115,.02),(.055,.16,.02),(.10,.19,.025),(.02,.085,.03)):
    m,_=pm('Leaf',c,.9); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3,radius=1); o=bpy.context.object; q=np.array([v.co for v in o.data.vertices]); 
    ph=rng.uniform(0,6,3); d=1+.13*np.sin(q[:,0]*5+ph[0])*np.sin(q[:,1]*5+ph[1])+.12*np.sin(q[:,2]*6+ph[2]); q=q*d[:,None]; q[:,2]=q[:,2]*1.12+1.35; o.data.vertices.foreach_set('co',q.reshape(-1)); o.data.materials.append(m); o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); o.location=(0,0,-50); kinds.append(o.data)
bpy.ops.mesh.primitive_cylinder_add(vertices=8,radius=.16,depth=.9,location=(0,0,-50)); tk=bpy.context.object.data; tk.materials.append(trunk)
pts=[]; cl=[np.array([rng.uniform(-HX-MX,HX+MX),rng.uniform(-HY-MY,HY+MY)]) for _ in range(26)]
for _ in range(9000):
    p=cl[rng.integers(26)]+rng.normal(0,.62,2) if rng.random()<.8 else np.array([rng.uniform(-HX-MX,HX+MX),rng.uniform(-HY-MY,HY+MY)])
    if not inside(p,.2) or clear(p)<W+.42 or any(np.hypot(*(p-q))<.95 for q in occupied): continue
    r=rng.uniform(.10,.19)
    if any(np.hypot(p[0]-a,p[1]-b)<(r+c)*.72 for a,b,c in pts): continue
    pts.append((p[0],p[1],r))
    for d in (kinds[rng.integers(4)],tk):
        o=bpy.data.objects.new('T',d); sc.collection.objects.link(o); o.location=(p[0],p[1],.0 if d is not tk else r*.35); o.scale=(r,r,r*rng.uniform(.95,1.25)); o.rotation_euler=(0,0,rng.uniform(0,6))
    if len(pts)>420: break
print('trees',len(pts),'stands',len(occupied))
# light and camera
def area(loc,size,e,col): 
    l=bpy.data.lights.new('A','AREA'); l.energy=e; l.color=col; l.size=size; o=bpy.data.objects.new('A',l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
l=bpy.data.lights.new('S','SUN'); l.energy=4.6; l.angle=.03; l.color=(1,.86,.66); o=bpy.data.objects.new('S',l); sc.collection.objects.link(o); o.rotation_euler=(math.radians(50),0,math.radians(-52))
area((9,12,10),8,900,(.5,.7,1))
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.32,.45,.75,1); bg.inputs[1].default_value=.65
cam=bpy.data.cameras.new('C'); cam.type='PERSP'; cam.lens=90; co=bpy.data.objects.new('C',cam); sc.collection.objects.link(co); sc.camera=co
el=math.radians(56); d=Vector((0,-math.cos(el),math.sin(el))).normalized(); fit=max((HX+MX)*2/9.6,((HY+MY)*2*.84+.9)/10.4); T0=Vector((0,0,-.25)); co.location=T0+d*32*fit; from mathutils import Matrix; xa=Vector((0,0,1)).cross(d).normalized(); co.rotation_euler=Matrix((xa,d.cross(xa),d)).transposed().to_euler()
sc.render.engine='CYCLES'; cp=bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type='METAL'; cp.get_devices(); [setattr(d,'use',True) for d in cp.devices]; sc.cycles.device='GPU'; sc.cycles.samples=SAMP; sc.cycles.use_denoising=True; sc.render.film_transparent=True; sc.render.resolution_x=RES; sc.render.resolution_y=RES
sc.view_settings.view_transform='AgX'
try: sc.view_settings.look='AgX - Medium High Contrast'
except TypeError: pass
sc.view_settings.exposure=.25; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.filepath=OUT; bpy.ops.render.render(write_still=True); bpy.ops.wm.save_as_mainfile(filepath=OUT.replace('.png','.blend'),compress=True)
