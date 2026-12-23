import bpy,sys,math,numpy as np
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from shape import *
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]; OUT=args[0]; RES=int(args[1]); SAMP=int(args[2]); AZ=float(args[3]) if len(args)>3 else 38
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def grid(name,P,uv,wrap=False):
    n,m=P.shape[:2]; v=P.reshape(-1,3); I=np.arange(n*m).reshape(n,m); f=np.stack([I[:-1,:-1],I[:-1,1:],I[1:,1:],I[1:,:-1]],-1).reshape(-1,4)
    me=bpy.data.meshes.new(name); me.from_pydata(v.tolist(),[],f.tolist()); L=me.uv_layers.new(name='UV'); U=uv.reshape(-1,2)[f.reshape(-1)]; L.data.foreach_set('uv',U.reshape(-1).astype(np.float32))
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
def mat(name,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m,b
def img(m,path,data=False):
    t=m.node_tree.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(path); t.interpolation='Cubic'; 
    if data: t.image.colorspace_settings.name='Non-Color'
    return t
# shell
N,M=420,900; a=np.linspace(-np.pi,np.pi,M); q=np.linspace(0,3,N)*.999+1e-3; h=np.clip(9-q*q,0.1,9); A,H=np.meshgrid(a,h)
P=surf(A,H); uv=np.stack([(A/np.pi+1)/2,1-np.sqrt(9-H)/3],-1); shell=grid('Shell',P,uv)
m,b=mat('Paint',Roughness=.28,Coat_Weight=1.0,Coat_Roughness=.03,Metallic=0.0); nt=m.node_tree; t=img(m,'/Users/mark/Developer/Builds/Revs/title_art/shell.png'); nt.links.new(t.outputs['Color'],b.inputs['Base Color'])
p=img(m,'/Users/mark/Developer/Builds/Revs/title_art/port.png',True); inv=nt.nodes.new('ShaderNodeInvert'); nt.links.new(p.outputs['Color'],inv.inputs['Color']); nt.links.new(inv.outputs['Color'],b.inputs['Alpha']); shell.data.materials.append(m)
# dark lining just inside
Nn=normal(A,H); lin=grid('Lining',P-Nn*.35,uv); m,b=mat('Lining',Base_Color=(.012,.013,.018,1),Roughness=.9); lin.data.materials.append(m)
rub,_=mat('Rubber',Base_Color=(.012,.012,.013,1),Roughness=.45); steel,_=mat('Steel',Base_Color=(.75,.76,.78,1),Metallic=1.0,Roughness=.22); blk,_=mat('BlackPlastic',Base_Color=(.01,.01,.011,1),Roughness=.3,Coat_Weight=.4)
def tube(name,pts,r,mt,closed=True,flat=1):
    c=bpy.data.curves.new(name,'CURVE'); c.dimensions='3D'; s=c.splines.new('POLY'); s.points.add(len(pts)-1); s.points.foreach_set('co',np.c_[pts,np.ones(len(pts))].reshape(-1)); s.use_cyclic_u=closed; c.bevel_depth=r; c.bevel_resolution=6
    o=bpy.data.objects.new(name,c); sc.collection.objects.link(o); c.materials.append(mt); return o
def ring(U,L,mx,off,n=300):
    a=mx*np.sin(np.linspace(-np.pi/2,np.pi/2,n)); hu=U(np.abs(a)); hl=L(np.abs(a)); aa=np.r_[a,a[::-1][1:-1]]; hh=np.r_[hu,hl[::-1][1:-1]]
    return surf(aa*D,hh)+normal(aa*D,hh)*off
tube('PortTrim',ring(pU,pL,PMAX,.02),.085,rub)
z=np.linspace(-np.pi,np.pi,400)[:-1]; base=surf(z,np.full_like(z,.12)); tube('BaseTrim',base,.17,rub)
# seam line above the base trim
tube('BaseLine',surf(z,np.full_like(z,.52))+normal(z,np.full_like(z,.52))*-.008,.018,rub)
# visor
Va,Vb=np.meshgrid(VMAX*np.sin(np.linspace(-np.pi/2,np.pi/2,500)),np.linspace(0,1,140)); ab=np.abs(Va); vh=vL(ab)+(vU(ab)-vL(ab))*Vb; off=.13+.05*np.cos(Va*D).clip(0)
VP=surf(Va*D,vh)+normal(Va*D,vh)*off[...,None]; vis=grid('Visor',VP,np.stack([(Va/VMAX+1)/2,Vb],-1))
m=bpy.data.materials.new('Visor'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); nn=nt.nodes.new
o=nn('ShaderNodeOutputMaterial'); tr=nn('ShaderNodeBsdfTransparent'); tc=nn('ShaderNodeTexCoord'); sx=nn('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['UV'],sx.inputs[0]); s1=nn('ShaderNodeMath'); s1.operation='SUBTRACT'; s1.inputs[1].default_value=.5; nt.links.new(sx.outputs[0],s1.inputs[0]); s2=nn('ShaderNodeMath'); s2.operation='ABSOLUTE'; nt.links.new(s1.outputs[0],s2.inputs[0]); cr=nn('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position=.30; cr.color_ramp.elements[0].color=(.34,.5,.62,1); cr.color_ramp.elements[1].position=.40; cr.color_ramp.elements[1].color=(.80,.86,.9,1); nt.links.new(s2.outputs[0],cr.inputs[0]); nt.links.new(cr.outputs[0],tr.inputs[0]); gl=nn('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value=.02; gl.inputs[0].default_value=(.62,.9,1,1)
fr=nn('ShaderNodeFresnel'); fr.inputs[0].default_value=1.75; mx=nn('ShaderNodeMixShader'); nt.links.new(fr.outputs[0],mx.inputs[0]); nt.links.new(tr.outputs[0],mx.inputs[1]); nt.links.new(gl.outputs[0],mx.inputs[2])
st=nn('ShaderNodeBsdfPrincipled'); st.inputs['Roughness'].default_value=.25; st.inputs['Coat Weight'].default_value=1; im=img(m,'/Users/mark/Developer/Builds/Revs/title_art/visor.png'); nt.links.new(im.outputs['Color'],st.inputs['Base Color'])
m2=nn('ShaderNodeMixShader'); nt.links.new(im.outputs['Alpha'],m2.inputs[0]); nt.links.new(mx.outputs[0],m2.inputs[1]); nt.links.new(st.outputs[0],m2.inputs[2]); nt.links.new(m2.outputs[0],o.inputs[0]); vis.data.materials.append(m)
tube('VisorEdge',ring(vU,vL,VMAX,.17),.028,blk)
# fittings on both sides
def disc(phi,hh,r,d,mt,off,bev=.03):
    for s in (1,-1):
        c=surf(np.array([s*phi*D]),np.array([hh]))[0]; n=normal(np.array([s*phi*D]),np.array([hh]))[0]
        bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=d,location=(c+n*(off+d/2)).tolist()); ob=bpy.context.object; ob.rotation_mode='QUATERNION'; ob.rotation_quaternion=Vector(n).to_track_quat('Z','Y'); ob.data.materials.append(mt)
        w=ob.modifiers.new('B','BEVEL'); w.width=bev; w.segments=4
        for f in ob.data.polygons: f.use_smooth=True
        bpy.ops.object.shade_auto_smooth(angle=.6) if hasattr(bpy.ops.object,'shade_auto_smooth') else None
def slot(phi,hh,off):
    for s in (1,-1):
        c=surf(np.array([s*phi*D]),np.array([hh]))[0]; n=normal(np.array([s*phi*D]),np.array([hh]))[0]
        bpy.ops.mesh.primitive_cube_add(size=1,location=(c+n*off).tolist()); ob=bpy.context.object; ob.scale=(.07,.5,.05); ob.rotation_mode='QUATERNION'; ob.rotation_quaternion=Vector(n).to_track_quat('Z','Y'); ob.data.materials.append(blk)
disc(94,4.9,.52,.14,blk,.12); disc(94,4.9,.43,.12,steel,.2,.05); disc(94,4.9,.24,.1,steel,.28); slot(94,4.9,.37)
disc(80,4.62,.4,.16,blk,.14,.05); disc(80,4.62,.23,.1,steel,.26); slot(80,4.62,.35)
disc(66,3.42,.23,.34,blk,.14,.05)
# crown scoop and brow vent
def blob(name,phi0,q0,l,w,hgt,mt):
    pass
K1=np.linspace(0,1,60); K2=np.linspace(-1,1,60); S,T=np.meshgrid(K1,K2); X=1.15+S*2.35; Wm=.28+.72*S**1.2; Y=T*Wm
def topz(x,y):
    lo=np.full_like(x,4.0); hi=np.full_like(x,8.999)
    for _ in range(40):
        md=(lo+hi)/2; f=.5; xx=surf(np.zeros_like(md),md)[...,0]; xk=surf(np.full_like(md,np.pi),md)[...,0]; w=surf(np.full_like(md,np.pi/2),md)[...,1]; cx=.5; r=np.where(x<cx,(x-cx)/(xx-cx),(x-cx)/(xk-cx)); ins=(np.abs(r)**2+np.abs(y/w)**2)<1; lo=np.where(ins,md,lo); hi=np.where(ins,hi,md)
    return lo
Z=topz(X,Y)-.03+.42*np.clip(S*1.05,0,1)**1.3*(1-np.abs(T)**2.6)**.6-.10*np.exp(-(T/.22)**2)*S
g=grid('Scoop',np.stack([X,Y,Z],-1),np.stack([S,T],-1)); nv,nb=mat('Navy',Base_Color=(.0032,.0061,.034,1),Roughness=.28,Coat_Weight=1.0,Coat_Roughness=.03); so=g.modifiers.new('S','SOLIDIFY'); so.thickness=.07; g.data.materials.append(nv)
# lights and world
def area(loc,size,e,col=(1,1,1),tgt=(0,0,4.5),sy=None):
    l=bpy.data.lights.new('A','AREA'); l.energy=e; l.color=col; l.size=size; 
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('A',l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
area((-13,-13,17),9,4200,(1,.97,.93)); area((-19,-3,7),2.2,1300,(.9,.96,1),sy=12); area((10,-15,9),3,1500,(.75,.87,1),sy=11); area((9,13,12),8,3600,(.55,.78,1)); area((-9,14,8),6,2600,(1,.5,.35)); area((0,-12,-5),12,380,(.6,.75,1))
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.05,.07,.12,1); bg.inputs[1].default_value=.6
cam=bpy.data.cameras.new('C'); cam.lens=112; co=bpy.data.objects.new('C',cam); sc.collection.objects.link(co); sc.camera=co
R=41; el=8*D; az=AZ*D; T0=Vector((.0,0,4.45)); co.location=T0+Vector((-math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))*R; co.rotation_euler=(T0-co.location).to_track_quat('-Z','Y').to_euler()
sc.render.engine='CYCLES'; cp=bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type='METAL'; cp.get_devices(); [setattr(d,'use',True) for d in cp.devices]; sc.cycles.device='GPU'
sc.cycles.samples=SAMP; sc.cycles.use_denoising=True; sc.cycles.transparent_max_bounces=24; sc.render.film_transparent=True; sc.render.resolution_x=RES; sc.render.resolution_y=RES
sc.view_settings.view_transform='AgX'; sc.view_settings.exposure=.42
try: sc.view_settings.look='AgX - Medium High Contrast'
except TypeError: pass
sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.filepath=OUT
bpy.ops.render.render(write_still=True); bpy.ops.wm.save_as_mainfile(filepath='/Users/mark/Developer/Builds/Revs/title_art/revs_helmet.blend')
