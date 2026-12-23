"""Helmet outline taken from the side, front and top views. Units: 1 = 100 px of the side view; front is -X, up is +Z."""
import numpy as np
Q=lambda h: np.sqrt(np.maximum(0,9.0-h))
def pchip(xs,ys):
    xs=np.array(xs,float); ys=np.array(ys,float); o=np.argsort(xs); xs=xs[o]; ys=ys[o]
    h=np.diff(xs); d=np.diff(ys)/h; m=np.zeros_like(ys)
    for i in range(1,len(xs)-1):
        if d[i-1]*d[i]>0:
            w1=2*h[i]+h[i-1]; w2=h[i]+2*h[i-1]; m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])
    m[0]=d[0]; m[-1]=d[-1]
    def f(x):
        x=np.asarray(x,float); i=np.clip(np.searchsorted(xs,x)-1,0,len(h)-1); t=(np.clip(x,xs[0],xs[-1])-xs[i])/h[i]
        return ((2*t**3-3*t**2+1)*ys[i]+(t**3-2*t**2+t)*h[i]*m[i]+(-2*t**3+3*t**2)*ys[i+1]+(t**3-t**2)*h[i]*m[i+1])
    return f
F=[(0.1,262),(0.5,240),(1.5,229),(2.5,236),(3.05,262),(4.0,300),(5.0,350),(6.0,412),(6.7,466),(7.3,520),(7.9,585),(8.42,665),(8.75,742),(8.93,815),(9.0,880)]
B=[(0.1,1238),(0.5,1258),(1.1,1298),(1.9,1343),(2.8,1374),(3.8,1386),(4.6,1378),(5.7,1342),(6.7,1283),(7.6,1206),(8.3,1115),(8.75,1022),(8.93,950),(9.0,880)]
Wd=[(0.1,3.42),(0.67,3.52),(1.45,3.8),(2.5,4.08),(3.8,4.22),(4.8,4.2),(5.57,4.06),(6.2,3.82),(6.8,3.5),(7.4,3.06),(8.0,2.42),(8.4,1.88),(8.75,1.22),(8.93,.65),(9.0,0)]
xf=pchip([Q(h) for h,_ in F],[(v-830)/100 for _,v in F]); xb=pchip([Q(h) for h,_ in B],[(v-830)/100 for _,v in B]); wd=pchip([Q(h) for h,_ in Wd],[v for _,v in Wd])
def smooth(f,odd0,s=.10,d=.002):
    q=np.arange(-1.0,4.0,d); v=np.where(q<0,2*odd0-f(-q),f(np.minimum(q,3.0))); k=np.exp(-.5*(np.arange(-3*s,3*s+d,d)/s)**2); k/=k.sum(); v=np.convolve(v,k,'same'); return lambda x: np.interp(x,q,v)
xf,xb,wd=smooth(xf,.5),smooth(xb,.5),smooth(wd,0)
def surf(phi,h):
    """phi in radians from the front, positive towards the viewer's side (-Y)"""
    phi=np.asarray(phi,float); h=np.asarray(h,float); q=Q(h)
    t=np.clip((h-5.5)/3.5,0,1); xc=0.1+0.4*t*t; n=2.35-0.35*np.clip(h/8.0,0,1)
    c=np.cos(phi); s=np.sin(phi); e=2/n
    C=np.sign(c)*np.abs(c)**e; S=np.sign(s)*np.abs(s)**e
    x=np.where(c>=0, xc-(xc-xf(q))*C, xc-(xb(q)-xc)*C)
    return np.stack([x,-wd(q)*S,h*np.ones_like(x)],-1)
def normal(phi,h,d=1e-3):
    a=surf(phi+d,h)-surf(phi-d,h); hh=np.minimum(h,8.98); b=surf(phi,hh+d)-surf(phi,hh-d)
    n=np.cross(a,b); n/= np.linalg.norm(n,axis=-1,keepdims=True)+1e-12
    c=surf(phi,h)-np.array([0.3,0,4.0]); return n*np.sign((n*c).sum(-1,keepdims=True)+1e-12)
D=np.pi/180
VMAX=102; vU=pchip([0,30,63,84,95,VMAX],[6.32,6.24,5.86,5.6,5.32,4.80]); vL=pchip([0,30,55,70,82,92,98,VMAX],[3.4,3.2,2.92,2.7,2.72,3.3,3.95,4.80])
PMAX=76; pU=pchip([0,40,60,70,PMAX],[6.0,5.9,5.6,5.15,4.4]); pL=pchip([0,40,60,70,PMAX],[3.5,3.45,3.5,3.75,4.4])
