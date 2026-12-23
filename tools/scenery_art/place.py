"""Trees and stands beside the road in the Hi-Res game view, where the track menu's models have them.

The layout is track3d.py's own (same sums, same random numbers), so each tree and stand is at the same place on the
lap and on the same side. The models are miniatures (a tree there would be 80 m tall), so here each keeps its place
but is brought to a real size and a real distance from the verge; one tree of the model is a clump here.
Needs RevsApp --survey's files (render.sh). Lengths are the game's: SEG units to a segment, of about 4.6 m.
usage: place.py <survey dir> <track_circuits.json> <scenery.json> [<layout.json>]"""
import json,math,sys
import numpy as np
SURVEY,CIRC,OUT=sys.argv[1:4]; M=121/4.61   # units to a metre
HEIGHT=1/10.87                               # the game's height unit, in the units it uses along the ground
w16=lambda a:(np.asarray(a)+32768)%65536-32768

def layout(P0):
    """track3d.py's trees [x, y, r] and stands [kind, side, x, y] and the line they were placed from"""
    rng=np.random.default_rng(7); P=np.array(P0,float); n0=len(P)
    def cg(a,s):
        k=np.arange(-int(4*s),int(4*s)+1); w=np.exp(-.5*(k/s)**2); w/=w.sum(); m=len(k)//2; return np.stack([np.convolve(np.r_[a[-m:,i],a[:,i],a[:m,i]],w,'valid') for i in range(a.shape[1])],1)
    P=cg(P,2.2); lo,hi=P.min(0),P.max(0); size=hi-lo; k=10/max(size[1],size[0]*.95); P=(P-(lo+hi)/2)*k; HX,HY=size*k/2
    t0=np.r_[0,np.cumsum(np.hypot(*np.diff(np.r_[P,P[:1]],axis=0).T))]; N=2400; s=np.linspace(0,t0[-1],N+1)[:-1]; Q=np.r_[P,P[:1]]
    C=cg(np.stack([np.interp(s,t0,Q[:,i]) for i in (0,1)],1),4); LEN=t0[-1]; st=int(t0[32%n0]/LEN*N)
    T=np.roll(C,-1,0)-np.roll(C,1,0); T/=np.linalg.norm(T,axis=1,keepdims=True); NM=np.stack([-T[:,1],T[:,0]],1)
    W=.17; MX=MY=.85; occupied=[]; stands=[]
    clear=lambda p: np.min(np.hypot(*(C-p).T))
    inside=lambda p,m=.35: abs(p[0])<HX+MX-m and abs(p[1])<HY+MY-m
    def put(kind,d,sd):
        j=(st+int(round(d/LEN*N)))%N; p=C[j]+NM[j]*sd*(W+.55); ends=[p+T[j]*e for e in (-.55,0,.55)]
        if min(clear(e) for e in ends)<W+.3 or not all(inside(e) for e in ends) or any(np.hypot(*(p-q))<1.25 for q in occupied): return False
        if kind=='stand' and (NM[j]*sd)[1]<-.45: return False
        occupied.append(p); stands.append((kind,sd,j)); return True
    for sd in (1,-1):
        if put('pits',.75,sd):
            [put('stand',d,-sd) for d in (.6,-.75,1.9)]; put('stand',-.8,sd); break
    for fr in (.2,.38,.55,.72,.87):
        for sd in (1,-1):
            if put('stand',fr*LEN,sd): break
    for _ in range(4): rng.uniform(0,6,3)
    pts=[]; cl=[np.array([rng.uniform(-HX-MX,HX+MX),rng.uniform(-HY-MY,HY+MY)]) for _ in range(26)]
    for _ in range(9000):
        p=cl[rng.integers(26)]+rng.normal(0,.62,2) if rng.random()<.8 else np.array([rng.uniform(-HX-MX,HX+MX),rng.uniform(-HY-MY,HY+MY)])
        if not inside(p,.2) or clear(p)<W+.42 or any(np.hypot(*(p-q))<.95 for q in occupied): continue
        r=rng.uniform(.10,.19)
        if any(np.hypot(p[0]-a,p[1]-b)<(r+c)*.72 for a,b,c,_ in pts): continue
        kind=int(rng.integers(4)); pts.append((p[0],p[1],r,kind)); rng.uniform(.95,1.25); rng.uniform(0,6); rng.uniform(.95,1.25); rng.uniform(0,6)
        if len(pts)>420: break
    at=lambda j: float(np.interp(s[j],t0,np.arange(n0+1)))   # the circuit's own numbering
    trees=[]
    for x,y,r,kind in pts:
        d=C-(x,y); j=int(np.argmin((d**2).sum(1))); trees.append((at(j),float(-d[j]@NM[j]),W,kind,x,y))
    return trees,[(kind,sd,at(j)) for kind,sd,j in stands],pts

out={}; plan={}
for name,P0 in json.load(open(CIRC)).items():
    S=np.array(json.load(open(f'{SURVEY}/survey_{name}.json')),float); n=len(S); P=np.array(P0,float)
    inner=S[:,[0,2]]; outer=inner+w16(S[:,[3,4]]-inner); mid=(inner+outer)/2
    # the map's outline is the middle of the road, 32 segments on, and does not wrap round at 65536
    mid=np.roll(P,-32,0)+w16(mid-np.roll(P,-32,0)); assert np.abs(mid-np.roll(P,-32,0)).max()<40,name
    half=float(np.hypot(*(outer-inner).T).mean()/2); y=S[:,1]
    T=np.roll(mid,-2,0)-np.roll(mid,2,0); T/=np.linalg.norm(T,axis=1,keepdims=True); L=np.stack([-T[:,1],T[:,0]],1)
    side=np.sign((w16(inner-mid)*L).sum(1)); assert abs(side.sum())==n,name
    def there(raw,off):                       # raw: the map's numbering
        q=(raw-32)%n; a=int(q)%n; b=(a+1)%n; f=q-int(q); t=T[a]*(1-f)+T[b]*f; t/=np.hypot(*t)
        return mid[a]+(mid[b]-mid[a])*f+np.array([-t[1],t[0]])*off, t, y[a]*(1-f)+y[b]*f
    gap=lambda p: np.min(np.hypot(*(mid-p).T))-half   # to the nearest verge anywhere on the circuit
    # The inside of a bend is kept clear, as on a real circuit: a driver can see the road up to 140 m on
    sight=[(mid,np.roll(mid,-k,0)) for k in range(4,31,2)]
    def hides(p,r):
        near=np.hypot(*(mid-p).T)<32*121
        for a,b in sight:
            a,d=a[near],(b-a)[near]
            t=np.clip(((p-a)*d).sum(1)/(d*d).sum(1),0,1)
            if (np.hypot(*(a+d*t[:,None]-p).T)<r).any(): return True
        return False
    trees,stands,pts=layout(P0); rng=np.random.default_rng(11); blocks=[]; BL,BD=24*M,9*M
    for kind,sd,raw in stands:
        k=5 if kind=='pits' else 3; row=[]
        for i in range(k):
            # each block stands square to its own piece of road, a step from the one before
            p,t,h=there(raw+(i-(k-1)/2)*(BL+1.0*M)/121,sd*(half+(9 if kind=='stand' else 12)*M+BD/2)); nn=np.array([-t[1],t[0]])*sd
            corners=[p+t*a*BL/2+nn*b*BD/2 for a in (-1,-.5,0,.5,1) for b in (-1,1)]
            if min(gap(c) for c in corners)<6*M or any(np.hypot(*(p-q[0]))<BL*.92 for q in blocks+row): continue
            if any(hides(c,1.5*M) for c in corners): continue
            row.append((p,t*sd,h,kind))        # t*sd: along the block, so that the road is on its right... front faces -nn
        blocks+=row
    got=[]
    for raw,o,W,kind,_,_ in trees:
        e=abs(o)-W; sd=1 if o>0 else -1; metres=8+(e-.42)*42
        for i in range(int(rng.integers(3,6))):
            p,t,h=there(raw+rng.normal(0,2.6 if i else 0),sd*(half+(metres+abs(rng.normal(0,5))*(i>0))*M))
            tall=rng.uniform(7,12.5)
            if gap(p)<7*M or any(np.hypot(*(p-q[0]))<BL*.5+7*M for q in blocks) or any(np.hypot(*(p-q[0]))<3.4*M for q in got[-60:]): continue
            if hides(p,4.5*M): continue
            near=int(np.argmin(((mid-p)**2).sum(1))); got.append((p,y[near],kind,tall*M))
    r=lambda v:int(round(float(v)))
    out[name]=dict(half=round(half,1),inner=int(side[0]),height=[r(v) for v in y],
        trees=[[r(p[0]),r(p[1]),r(h),k,r(t)] for p,h,k,t in got],
        stands=[[r(p[0]),r(p[1]),r(h),round(math.atan2(t[0],t[1]),4),0 if k=='stand' else 1] for p,t,h,k in blocks])
    plan[name]=dict(trees=[[a,b,c] for a,b,c,_ in pts],stands=len(stands))
    print(f'{name}: model {len(pts)} trees, {len(stands)} stands and pits; here {len(got)} trees, {len(blocks)} blocks; half width {half:.0f}, inner side {int(side[0])}, nearest tree {min(gap(t[0]) for t in got)/M:.1f} m')
json.dump(out,open(OUT,'w'),separators=(',',':'))
if len(sys.argv)>4: json.dump(plan,open(sys.argv[4],'w'))
