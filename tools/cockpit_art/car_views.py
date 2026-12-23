"""The whole car from behind or in front, by itself: for the app icon and the other drivers' cars.
Blender --background Blender/Pits_car.blend --python car_views.py -- OUTDIR SAMPLES VIEW,VIEW...   (icon, or rear_/front_ + black/red/white/green)"""
import bpy,math,sys
from mathutils import Vector,Matrix
OUT,SAMP,VIEWS=sys.argv[sys.argv.index('--')+1:][:3]; sc=bpy.context.scene; r=sc.render
gm={'Floor','Wall','Dado','Yellow','Tube'}
for o in list(bpy.data.objects):
    y=o.matrix_world.translation.y
    if o.type=='LIGHT' or o.type=='MESH' and (max(o.dimensions)>5 or any(s.material and s.material.name in gm for s in o.material_slots) or y>2.2): o.hide_render=True
def sun(n,d,e,col,ang):
    l=bpy.data.lights.new(n,'SUN'); l.energy=e; l.color=col; l.angle=ang; o=bpy.data.objects.new(n,l); sc.collection.objects.link(o); o.rotation_euler=Vector(d).to_track_quat('-Z','Y').to_euler(); return o
bg=next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND')
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,0)); road=bpy.context.object; road.is_shadow_catcher=True
cd=bpy.data.cameras.new('V'); co=bpy.data.objects.new('V',cd); sc.collection.objects.link(co); sc.camera=co; cd.sensor_width=36
def aim(at,to,lens):
    d=(Vector(at)-Vector(to)).normalized(); x=Vector((0,0,1)).cross(d).normalized(); co.matrix_world=Matrix.Translation(at)@Matrix((x,d.cross(x),d)).transposed().to_4x4(); cd.lens=lens
r.film_transparent=True; r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGBA'; r.resolution_percentage=100; sc.cycles.samples=int(SAMP); sc.cycles.use_denoising=True
cp=bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type='METAL'; cp.get_devices(); [setattr(q,'use',True) for q in cp.devices]; sc.cycles.device='GPU'
BODY={'red':(.55,.012,.012),'black':(.016,.016,.02),'white':(.80,.80,.78),'green':(.015,.22,.035)}; ORIG=[]
for m in bpy.data.materials:
    if m.name in('Livery','PodLivery','Red') and m.node_tree:
        for n in m.node_tree.nodes:
            for s in n.inputs:
                if s.type=='RGBA' and not s.is_linked and s.name in('A','B','Base Color'):
                    c=tuple(s.default_value); ORIG.append((s,c))
for m in bpy.data.materials:   # the rain light: red, not burnt out to pink
    for n in (m.node_tree.nodes if m.node_tree else []):
        if n.type=='BSDF_PRINCIPLED' and n.inputs['Emission Strength'].default_value>0:
            c=n.inputs['Emission Color'].default_value
            if c[0]>.5 and c[1]<.4: n.inputs['Emission Color'].default_value=(1,.02,.01,1); n.inputs['Emission Strength'].default_value=.55
def paint(col):
    b=BODY[col]; st=(.55,.012,.012) if col=='white' else (.82,.83,.85)
    for s,c in ORIG:
        if c[0]>.2 and c[1]<.12 and c[2]<.12: s.default_value=(*b,1)
        elif min(c[:3])>.6: s.default_value=(*st,1)
        else: s.default_value=c
sun('Key',(-.55,.45,-.85),3.6,(1,.95,.87),.03) if 'icon' in VIEWS else None
for v in VIEWS.split(','):
    if v=='icon':
        road.hide_render=True   # the icon draws its own soft shadow
        bg.inputs[0].default_value=(.45,.62,.95,1); bg.inputs[1].default_value=1.0; r.resolution_x=r.resolution_y=1648; aim((6.2,0,1.75),(0,0,.52),62)
    else:
        w,col=v.split('_'); paint(col); road.hide_render=False; bg.inputs[0].default_value=(.55,.68,.92,1); bg.inputs[1].default_value=1.1; r.resolution_x,r.resolution_y=1024,704
        for o in [o for o in bpy.data.objects if o.name.startswith('Car sun')]: bpy.data.objects.remove(o)
        s=1 if w=='rear' else -1; sun('Car sun',(-.6*s,.45,-.9),3.4,(1,.95,.88),.03); aim((14*s,0,1.0),(0,0,.545),36*14/2.02)
    r.filepath=OUT+'/'+v+'.png'; bpy.ops.render.render(write_still=True)
