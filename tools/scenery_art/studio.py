"""Light and cameras for the scenery's pictures: every one is seen square on, with no perspective."""
import bpy,math
from mathutils import Vector
sc=bpy.context.scene
for o in list(bpy.data.objects):
    if o.name in ('Cube','Light','Camera') and o.users_collection and o.users_collection[0].name in ('Collection','Scene Collection'): bpy.data.objects.remove(o,do_unlink=True)
def get(name,make):
    o=bpy.data.objects.get(name)
    if not o: o=bpy.data.objects.new(name,make()); sc.collection.objects.link(o)
    return o
sun=get('Sun',lambda: bpy.data.lights.new('Sun','SUN')); sun.data.energy=4.2; sun.data.angle=.02; sun.data.color=(1,.93,.80); sun.rotation_euler=(math.radians(48),0,math.radians(-38))
w=bpy.data.worlds.get('Sky') or bpy.data.worlds.new('Sky'); sc.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.42,.58,.90,1); bg.inputs[1].default_value=.85
cam=get('Picture',lambda: bpy.data.cameras.new('Picture')); cam.data.type='ORTHO'; sc.camera=cam
sc.render.engine='CYCLES'
try:
    cp=bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type='METAL'; cp.get_devices(); [setattr(d,'use',True) for d in cp.devices]; sc.cycles.device='GPU'
except Exception as e: print(e)
sc.cycles.use_denoising=True; sc.render.film_transparent=True; sc.view_settings.view_transform='AgX'
try: sc.view_settings.look='AgX - Medium High Contrast'
except TypeError: pass
sc.view_settings.exposure=.35; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'
def picture(path,centre,look,up,width,height,px,samples=96,see=None):
    """What lies along 'look' from in front of 'centre', width by height metres, px dots across. see: only these collections"""
    look,up=Vector(look).normalized(),Vector(up).normalized(); z=-look; x=up.cross(z).normalized(); y=z.cross(x)
    from mathutils import Matrix
    cam.matrix_world=Matrix.Translation(Vector(centre)-look*60)@Matrix((x,y,z)).transposed().to_4x4()
    cam.data.ortho_scale=max(width,height); cam.data.clip_end=200; sc.render.resolution_x=px; sc.render.resolution_y=round(px*height/width); sc.render.resolution_percentage=100; sc.cycles.samples=samples; sc.render.filepath=path
    for c in sc.collection.children:
        if see is not None: c.hide_render=c.name not in see
    bpy.ops.render.render(write_still=True)
