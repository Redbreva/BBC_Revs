"""Copies one finished .blend into the repository's Blender folder: pictures packed inside it, compressed.
Blender --background FILE.blend --python collect_blender.py -- OUT.blend"""
import bpy,sys
for i in bpy.data.images:
    if i.source=='FILE' and i.filepath and not i.packed_file: i.pack()
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--')+1],compress=True,copy=True)
