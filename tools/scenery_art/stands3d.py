"""A block of grandstand and a block of pit garages, as on the track menu's models, in real metres: 24 m along (x), 9 m
deep (y, the road is at -y). Scenery.swift builds the same shapes from pictures of these, so sizes here and there go
together. Run in Blender (or by render.sh) after trees3d.py; makes the collections 'Stand' and 'Pits'."""
import bpy,math,numpy as np
from mathutils import Vector
W,D=24.,9.; TALL,LOW,HIGH=8.6,1.0,5.6; RUN=D*.92      # the stand; the seats rise from LOW to HIGH over RUN
PT=7.2                                                  # the pits' height
def fresh(name):
    c=bpy.data.collections.get(name)
    if c:
        for o in list(c.objects): bpy.data.objects.remove(o,do_unlink=True)
    else: c=bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c
def pm(name,col,rough=.6,**k):
    m=bpy.data.materials.get(name)
    if m: bpy.data.materials.remove(m)
    m=bpy.data.materials.new(name); m.use_nodes=True; b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m
def box(col,name,x0,x1,y0,y1,z0,z1,m,rot=0,bev=0.):
    v=[(x,y,z) for x in (x0,x1) for y in (y0,y1) for z in (z0,z1)]; f=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.materials.append(m); o=bpy.data.objects.new(name,me); col.objects.link(o)
    if bev: b=o.modifiers.new('B','BEVEL'); b.width=bev; b.segments=2
    return o
conc=pm('Concrete',(.60,.62,.66),.75); seat=pm('Seats',(.02,.09,.42),.45); white=pm('White paint',(.86,.87,.89),.4); steel=pm('Steel',(.35,.37,.41),.4,Metallic=.6); red=pm('Red paint',(.60,.015,.02),.35); glass=pm('Glass',(.02,.045,.08),.08,Metallic=.4); dark=pm('Inside',(.03,.033,.04),.8); clad=pm('Cladding',(.50,.55,.62),.45); door=pm('Door',(.16,.18,.22),.5)
S=fresh('Stand'); X0=0.
rows=12; run,rise=RUN/rows,(HIGH-LOW)/rows
for r in range(rows):
    y,z=-D/2+r*run,LOW+r*rise; box(S,'step',X0-W/2,X0+W/2,y,y+run+.02,0,z,conc)
    for a,b in ((-W/2+.15,-W/6-.45),(-W/6+.45,W/6-.45),(W/6+.45,W/2-.15)):         # two gangways
        box(S,'seat',X0+a,X0+b,y+run*.42,y+run*.95,z+.30,z+.36,seat); box(S,'seat back',X0+a,X0+b,y+run*.90,y+run*.97,z+.36,z+.74,seat)
box(S,'front wall',X0-W/2,X0+W/2,-D/2-.12,-D/2+.02,0,LOW+.02,white); box(S,'stripe',X0-W/2,X0+W/2,-D/2-.14,-D/2-.11,LOW*.62,LOW*.86,red); box(S,'rail',X0-W/2,X0+W/2,-D/2-.05,-D/2,LOW+.55,LOW+.62,steel)
for k in range(13): x=X0-W/2+.05+k*(W-.1)/12; box(S,'rail post',x-.03,x+.03,-D/2-.05,-D/2,LOW,LOW+.6,steel)
# the crowd: a body, a head and sometimes a hat, in every colour
rng=np.random.default_rng(5); cols=[(.75,.75,.76),(.55,.03,.03),(.03,.08,.40),(.70,.55,.08),(.05,.05,.06),(.08,.30,.12),(.75,.35,.08),(.30,.45,.70),(.45,.40,.34),(.55,.10,.30)]; cloth=[pm(f'Cloth {i}',c,.85) for i,c in enumerate(cols)]; skin=[pm(f'Skin {i}',c,.6) for i,c in enumerate(((.62,.36,.24),(.42,.21,.12),(.17,.08,.045)))]
import bmesh
def blob(name,sx,sy,sz,m):
    me=bpy.data.meshes.new(name); b=bmesh.new(); bmesh.ops.create_icosphere(b,subdivisions=2,radius=1); [setattr(v,'co',Vector((v.co.x*sx,v.co.y*sy,v.co.z*sz))) for v in b.verts]; b.to_mesh(me); b.free(); me.materials.append(m); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); return me
bodies=[blob(f'body {i}',.215,.15,.33,m) for i,m in enumerate(cloth)]; heads=[blob(f'head {i}',.105,.115,.135,m) for i,m in enumerate(skin)]; hats=[blob(f'hat {i}',.118,.13,.075,m) for i,m in enumerate(cloth)]
def put(me,x,y,z,t=0): o=bpy.data.objects.new(me.name,me); o.location=(x,y,z); o.rotation_euler=(0,0,t); S.objects.link(o)
people=0
for r in range(rows):
    for k in range(int((W-.6)/.52)):
        x=X0-W/2+.45+k*.52
        if min(abs(x-X0+W/6),abs(x-X0-W/6))<.62 or rng.random()<.24: continue
        y,z=-D/2+r*run+run*.62+rng.normal(0,.03),LOW+r*rise+.36; x+=rng.normal(0,.04); up=.22 if rng.random()<.10 else 0   # some are on their feet
        put(bodies[rng.integers(10)],x,y,z+.30+up,rng.normal(0,.3)); put(heads[rng.choice(3,p=(.72,.16,.12))],x+rng.normal(0,.02),y-.03,z+.74+up)
        if rng.random()<.45: put(hats[rng.integers(10)],x,y-.03,z+.83+up)
        people+=1
# back, sides, posts and roof
box(S,'back',X0-W/2,X0+W/2,D/2-.15,D/2,0,TALL-.8,clad)
for k in range(33): x=X0-W/2+k*W/32; box(S,'rib',x-.035,x+.035,D/2,D/2+.05,0,TALL-.8,clad)
for sx in (-1,1):
    x=X0+sx*W/2; v=[(x,-D/2,0),(x,D/2,0),(x,D/2,HIGH+1.1),(x,-D/2+RUN,HIGH+1.0),(x,-D/2,LOW+.9)]; me=bpy.data.meshes.new('side'); me.from_pydata([Vector(q)-Vector((sx*.05,0,0)) for q in v]+[Vector(q)+Vector((sx*.08,0,0)) for q in v],[],[(0,1,2,3,4),(9,8,7,6,5)]+[(i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5)]); me.materials.append(clad); S.objects.link(bpy.data.objects.new('side',me))
    box(S,'post',x-.10 if sx>0 else x-.12,x+.12 if sx>0 else x+.10,-D/2+.1,-D/2+.28,0,TALL-.05,white); box(S,'post',x-.10 if sx>0 else x-.12,x+.12 if sx>0 else x+.10,D/2-.3,D/2-.1,0,TALL-.8,white)
def roof(col,name,m):
    v=[(X0-W/2,-D/2-.8,TALL),(X0+W/2,-D/2-.8,TALL),(X0+W/2,D/2+.2,TALL-.9),(X0-W/2,D/2+.2,TALL-.9)]; me=bpy.data.meshes.new(name); me.from_pydata([(a,b,c+.35) for a,b,c in v]+v,[],[(0,1,2,3),(7,6,5,4)]+[(i,(i+1)%4,(i+1)%4+4,i+4)[::-1] for i in range(4)]); me.materials.append(m); o=bpy.data.objects.new(name,me); col.objects.link(o); return o
roof(S,'Stand roof',white); [box(S,'roof beam',X0-W/2+k*W/6-.06,X0-W/2+k*W/6+.06,-D/2-.7,D/2-.2,TALL-1.35,TALL-1.05,steel) for k in range(7)]
# the pits
G=fresh('Pits'); X1=40.
box(G,'walls',X1-W/2,X1+W/2,-D/2+.6,D/2,0,PT,white); bays=4
box(G,'balcony',X1-W/2,X1+W/2,-D/2,-D/2+.7,3.35,3.65,conc); box(G,'top',X1-W/2,X1+W/2,-D/2,-D/2+.7,PT-.75,PT,white); box(G,'top stripe',X1-W/2,X1+W/2,-D/2-.03,-D/2,PT-.42,PT-.16,red)
for k in range(bays+1):
    x=X1-W/2+k*W/bays; x=min(max(x,X1-W/2+.2),X1+W/2-.2); box(G,'pier',x-.2,x+.2,-D/2,-D/2+.7,0,PT-.7,white)
for k in range(bays):
    x=X1-W/2+(k+.5)*W/bays; w=W/bays/2-.32; shut=k==2
    box(G,'garage',x-w,x+w,-D/2+.55,-D/2+.62,.02,2.95,door if shut else dark)
    if shut: [box(G,'slat',x-w,x+w,-D/2+.52,-D/2+.56,.08+j*.29,.30+j*.29,steel) for j in range(10)]
    else:
        box(G,'half door',x-w,x+w,-D/2+.50,-D/2+.56,2.45,2.95,door); box(G,'bench',x-w+.3,x-w+1.5,-D/2+.50,-D/2+.54,.05,.95,red); [box(G,'tyres',x+w-.95,x+w-.30,-D/2+.48,-D/2+.53,.05+j*.27,.28+j*.27,dark) for j in range(4)]
        box(G,'light',x-w*.6,x+w*.6,-D/2+.50,-D/2+.53,2.28,2.36,pm(f'Lamp {k}',(1,1,1),.5,Emission_Color=(1,.93,.8,1),Emission_Strength=3.))
    box(G,'window',x-w,x+w,-D/2+.52,-D/2+.60,3.95,PT-1.0,glass); [box(G,'frame',x+q*w-.04,x+q*w+.04,-D/2+.48,-D/2+.56,3.95,PT-1.0,white) for q in (-.5,0,.5)]
for j in (4.05,4.45): box(G,'balcony rail',X1-W/2,X1+W/2,-D/2+.02,-D/2+.06,j,j+.05,steel)
for k in range(25): x=X1-W/2+.05+k*(W-.1)/24; box(G,'balcony post',x-.02,x+.02,-D/2+.02,-D/2+.06,3.65,4.5,steel)
print('people',people,'stand',len(S.objects),'pits',len(G.objects))
