"""The Hi-Res game view's four trees, in the four greens of the track menu's models, in real metres. Run in Blender
(or by render.sh); makes one collection, 'Trees', each tree 12 m from the last."""
import bpy,math,random,numpy as np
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
    return m,b
def obj(col,name,v,f,m,smooth=False,fc=None):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(map(float,p)) for p in v],[],[tuple(map(int,q)) for q in f]); me.materials.append(m)
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    if fc is not None:
        a=me.attributes.new('tone','FLOAT','FACE'); a.data.foreach_set('value',np.array(fc,np.float32))
    o=bpy.data.objects.new(name,me); col.objects.link(o); return o
col=fresh('Trees')
bark,bb=pm('Bark',(.105,.062,.036),.95); nt=bark.node_tree; no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=9; bu=nt.nodes.new('ShaderNodeBump'); bu.inputs['Strength'].default_value=.7; nt.links.new(no.outputs[0],bu.inputs['Height']); nt.links.new(bu.outputs[0],bb.inputs['Normal'])
def leafmat(i,c):
    m,b=pm(f'Leaf {i}',c,.62); nt=m.node_tree; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='tone'
    r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(*[q*.42 for q in c],1); r.color_ramp.elements[1].color=(min(c[0]*1.9+.02,1),min(c[1]*1.55,1),c[2]*1.3,1)
    nt.links.new(at.outputs['Fac'],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Base Color'])
    # light through the leaves
    tr=nt.nodes.new('ShaderNodeBsdfTranslucent'); mx=nt.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value=.32; out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    nt.links.new(r.outputs[0],tr.inputs[0]); nt.links.new(b.outputs[0],mx.inputs[1]); nt.links.new(tr.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs['Surface']); return m
def limb(a,b,ra,rb,n=9,bend=0.,rng=None):
    a,b=np.array(a,float),np.array(b,float); steps=7; v=[];f=[]; d=(b-a)/np.linalg.norm(b-a); u=np.cross(d,(0,1,.2)); u/=np.linalg.norm(u); w=np.cross(d,u); off=rng.normal(0,bend,3) if rng is not None else np.zeros(3)
    for i in range(steps+1):
        t=i/steps; c=a+(b-a)*t+off*math.sin(math.pi*t); r=ra+(rb-ra)*t**.8
        for k in range(n): an=2*math.pi*k/n; v.append(c+(u*math.cos(an)+w*math.sin(an))*r)
    for i in range(steps):
        for k in range(n): f.append((i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k))
    return v,f
# height, crown width, how high the crown starts, leaf size, leaves, colour, shape
KINDS=[dict(h=10.0,w=8.8,low=2.1,leaf=.125,n=78000,c=(.060,.165,.022),blobs=62,seed=3),
       dict(h=10.0,w=7.2,low=1.9,leaf=.115,n=74000,c=(.092,.205,.026),blobs=56,seed=8),
       dict(h=10.0,w=8.0,low=2.4,leaf=.120,n=70000,c=(.145,.215,.032),blobs=54,seed=15),
       dict(h=10.0,w=6.6,low=1.6,leaf=.118,n=78000,c=(.036,.120,.032),blobs=60,seed=21)]
for i,K in enumerate(KINDS):
    rng=np.random.default_rng(K['seed']); X=np.array([12*i,0,0]); H,W,L=K['h'],K['w'],K['low']; mid=(H+L)/2; rz=(H-L)/2; rx=W/2
    leaf=leafmat(i,K['c'])
    # the crown: big soft lumps filling an egg, wider below
    B=[]
    while len(B)<K['blobs']:
        p=rng.normal(0,1,3); p/=np.linalg.norm(p); p*=rng.uniform(.30,1)**.5*.86; z=p[2]; fat=1.04-.26*z
        r=rng.uniform(.15,.27); c=np.array([p[0]*rx*fat,p[1]*rx*fat,mid+z*rz]); B.append((c,r*rx*(1.05-.18*z)))
    B.append((np.array([0,0,mid]),rx*.42))
    C=np.array([b[0] for b in B]); R=np.array([b[1] for b in B])
    # leaves in the lumps' outer shells, not inside another lump
    q=[];tone=[]; pick=R**2/np.sum(R**2)
    while len(q)<K['n']:
        k=rng.choice(len(B),4000,p=pick); d=rng.normal(0,1,(4000,3)); d/=np.linalg.norm(d,axis=1,keepdims=True)
        rr=R[k]*(1-np.abs(rng.normal(0,.20,4000))+.13*rng.normal(0,1,4000)); p=C[k]+d*rr[:,None]*(1,1,.86)
        dist=np.min(np.linalg.norm((p[:,None]-C[None])/(1,1,.86),axis=2)/R[None],axis=1); ok=(dist>.62)&(p[:,2]>L*.72)&(p[:,2]<H)
        lump=(np.sin(k*12.9898)*43758.5453)%1
        for a,b,t in zip(p[ok],d[ok],lump[ok]): q.append((a,b)); tone.append(np.clip(.36+.34*t+.24*(a[2]-mid)/rz+rng.normal(0,.12),0,1))
    q=q[:K['n']]; tone=tone[:K['n']]; P=np.array([a for a,_ in q]); D=np.array([b for _,b in q]); n=len(P)
    nr=D*.55+rng.normal(0,.55,(n,3))+(0,0,.35); nr/=np.linalg.norm(nr,axis=1,keepdims=True); u=np.cross(nr,rng.normal(0,1,(n,3))); u/=np.linalg.norm(u,axis=1,keepdims=True); w=np.cross(nr,u); s=K['leaf']*rng.uniform(.6,1.25,n)[:,None]
    V=np.stack([P-u*s*.9,P-w*s*.42,P+u*s*.9,P+w*s*.42],1).reshape(-1,3); F=np.arange(4*n).reshape(-1,4)
    obj(col,f'Tree {i} leaves',V+X,F,leaf,fc=tone)
    # trunk and boughs up into the lumps
    v,f=limb((0,0,-.3),(rng.normal(0,.2),rng.normal(0,.2),mid),.021*H*(W/8)+.02,.07,12,.16,rng); allv=[*v]; allf=[*f]
    for j in np.argsort(C[:,2])[:26:2]:
        a=np.array([0,0,rng.uniform(L*.75,mid*.85)]); v,f=limb(a,C[j]*(.92,.92,1),.075,.02,7,.25,rng); b0=len(allv); allv+=v; allf+=[tuple(z+b0 for z in g) for g in f]
    # flare at the root
    for z in range(12): allv[z]=allv[z]*np.array([1.4,1.4,1])
    obj(col,f'Tree {i} wood',np.array(allv)+X,allf,bark,True)
print('trees',len(col.objects))
