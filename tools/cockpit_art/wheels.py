"""The cockpit's layers. Blender --background Blender/Cockpit.blend --python wheels.py -- OUTDIR
base and hub, then the wheel every 6 degrees from -72 to 72 (the game's lock is 72.6)"""
import bpy,os,sys
OUT=os.path.abspath(sys.argv[sys.argv.index('--')+1]); here=os.path.dirname(os.path.abspath(__file__))
p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices(); [setattr(q,'use',True) for q in p.devices]; bpy.context.scene.render.engine='CYCLES'; bpy.context.scene.cycles.device='GPU'
src=compile(open(os.path.join(here,'passes.py')).read(),'passes.py','exec')
exec(src,{'OUT':OUT,'SAMPLES':128,'ANGLES':[],'BASE':True}); exec(src,{'OUT':OUT,'SAMPLES':80,'ANGLES':list(range(-72,73,6)),'BASE':False})
