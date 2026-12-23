import bpy,sys,math,numpy as np
from mathutils import Vector
OUT,WHAT,SAMP=sys.argv[sys.argv.index('--')+1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def pmat(name,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m,b
def area(loc,size,e,col,tgt=(0,0,0),sy=None):
    l=bpy.data.lights.new('A','AREA'); l.energy=e; l.color=col; l.size=size
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('A',l); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new('C'); co=bpy.data.objects.new('C',cam); sc.collection.objects.link(co); sc.camera=co
def look(loc,tgt,lens):
    from mathutils import Matrix
    z=(Vector(loc)-Vector(tgt)).normalized(); x=Vector((0,1,0)).cross(z).normalized(); y=z.cross(x); co.location=loc; co.rotation_euler=Matrix((x,y,z)).transposed().to_euler(); cam.lens=lens; cam.clip_end=1000
if WHAT=='logo':
    c=bpy.data.curves.new('REVS','CURVE'); c.dimensions='2D'; c.fill_mode='BOTH'
    z=np.load('/Users/mark/Developer/Builds/Revs/title_art/logo.npz')
    for k in z.files:
        p=z[k]; s=c.splines.new('POLY'); s.points.add(len(p)-1); s.points.foreach_set('co',np.c_[p,np.zeros(len(p)),np.ones(len(p))].reshape(-1)); s.use_cyclic_u=True
    c.extrude=1.5; c.bevel_depth=.26; c.bevel_resolution=5; c.offset=-.2
    o=bpy.data.objects.new('REVS',c); sc.collection.objects.link(o); bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.convert(target='MESH'); o=bpy.context.object
    red,_=pmat('Red',Base_Color=(.78,.004,.012,1),Roughness=.3,Coat_Weight=.55,Coat_Roughness=.05,Metallic=.35); ed,_=pmat('Edge',Base_Color=(.9,.92,.95,1),Metallic=1.0,Roughness=.14); side,_=pmat('Side',Base_Color=(.16,.002,.006,1),Roughness=.3,Metallic=.4)
    for m in (red,ed,side): 
        o.data.materials.append(m)
    o.data.materials.clear(); [o.data.materials.append(m) for m in (red,ed,side)]
    for f in o.data.polygons: n=f.normal; f.material_index=0 if n.z>.97 else (2 if abs(n.z)<.2 else 1)
    look((-7,-21,91),(0,-.6,0),62); sc.render.resolution_x=2300; sc.render.resolution_y=1200
    area((-34,44,46),26,36000,(1,.98,.95)); area((52,10,26),12,16000,(.6,.8,1),sy=50); area((0,-50,14),50,12000,(1,.55,.45),sy=8)
else:
    n=260; W=17.; H=13.; u=np.linspace(0,1,n); U,V=np.meshgrid(u,u); amp=.35+1.35*U
    Z=amp*np.sin(U*8.2+V*1.9+.5)+.35*np.sin(U*15-V*3.); X=(U-.5)*W+(V-.5)*2.6; Y=(V-.5)*H+.9*np.sin(U*5+.4)*U
    P=np.stack([X,Y,Z],-1).reshape(-1,3); I=np.arange(n*n).reshape(n,n); f=np.stack([I[:-1,:-1],I[:-1,1:],I[1:,1:],I[1:,:-1]],-1).reshape(-1,4)
    me=bpy.data.meshes.new('Flag'); me.from_pydata(P.tolist(),[],f.tolist()); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); L=me.uv_layers.new(name='UV'); L.data.foreach_set('uv',np.stack([U,V],-1).reshape(-1,2)[f.reshape(-1)].reshape(-1).astype(np.float32))
    o=bpy.data.objects.new('Flag',me); sc.collection.objects.link(o)
    m,b=pmat('Cloth',Roughness=.55,Sheen_Weight=.35); nt=m.node_tree; ch=nt.nodes.new('ShaderNodeTexChecker'); ch.inputs['Scale'].default_value=1; ch.inputs['Color1'].default_value=(.82,.83,.86,1); ch.inputs['Color2'].default_value=(.008,.009,.014,1)
    tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(8,6,1); mp.inputs['Location'].default_value=(.0,.0,.5); nt.links.new(tc.outputs['UV'],mp.inputs[0]); nt.links.new(mp.outputs[0],ch.inputs['Vector']); nt.links.new(ch.outputs['Color'],b.inputs['Base Color']); me.materials.append(m)
    o.rotation_euler=(0,math.radians(-14),math.radians(20)); look((0,-6,46),(0,0,0),68); sc.render.resolution_x=1500; sc.render.resolution_y=1400
    area((-16,14,16),8,7000,(1,.98,.95)); area((20,-6,10),6,3000,(.55,.75,1),sy=18); area((-4,-20,12),16,900,(.7,.8,1))
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.06,.08,.14,1); bg.inputs[1].default_value=.7
sc.render.engine='CYCLES'; cp=bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type='METAL'; cp.get_devices(); [setattr(d,'use',True) for d in cp.devices]; sc.cycles.device='GPU'; sc.cycles.samples=int(SAMP); sc.cycles.use_denoising=True; sc.render.film_transparent=True
sc.view_settings.view_transform='AgX'
try: sc.view_settings.look='AgX - Medium High Contrast'
except TypeError: pass
sc.view_settings.exposure=.35 if WHAT=='flag' else .2; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.filepath=OUT; bpy.ops.render.render(write_still=True); bpy.ops.wm.save_as_mainfile(filepath='/Users/mark/Developer/Builds/Revs/title_art/revs_'+WHAT+'.blend')
