"""Renders the cockpit's layers. Run after cockpit3d.py, in the same Blender. OUT, SAMPLES and ANGLES (degrees the wheel is turned) are set by the caller.
base: all but the wheel (its shadow stays); wheel_<angle>: the wheel alone; hub: the rev counter's centre, which goes over the needle"""
import bpy,math
from mathutils import Matrix
sc=bpy.context.scene; r=sc.render; sc.cycles.samples=SAMPLES; sc.cycles.use_denoising=True; r.film_transparent=True; r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGBA'; r.resolution_x=1920; r.resolution_y=1170; r.resolution_percentage=100
wh=bpy.data.objects['ck Wheel']; wheel=set(wh.children_recursive); solid=[o for o in bpy.data.objects if o.type in('MESH','CURVE','FONT') and o.name!='ck Card' and not o.name.startswith('ck Card')]; REST=globals().get('REST') or wh.matrix_world.copy(); globals()['REST']=REST
def cam(f):
    for o in solid: o.visible_camera=f(o)
def shot(n): r.filepath=OUT+'/'+n+'.png'; bpy.ops.render.render(write_still=True)
hub={o for o in solid if o.name.startswith('ck Revs hub')}
if BASE:
    cam(lambda o:o not in wheel and o not in hub); shot('base'); cam(lambda o:o in hub); shot('hub')
for a in ANGLES: wh.matrix_world=REST@Matrix.Rotation(-math.radians(a),4,'X'); cam(lambda o:o in wheel); shot(f'wheel_{a:+04d}')
wh.matrix_world=REST; cam(lambda o:True)
print('done')
