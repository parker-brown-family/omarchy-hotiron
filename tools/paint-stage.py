"""The plastic strike's four small pictures: the lamps it reflects, the night, the floor and a planet's bands.

  uv run --with numpy --with pillow tools/paint-stage.py window/forge"""
import sys, numpy as np
from PIL import Image, ImageFilter
out=sys.argv[1]; r=np.random.default_rng(7)
# lamps: an equirectangular room, black but for three softboxes and a violet floor glow
W,H=1024,512; a=np.zeros((H,W,3),float); y=np.linspace(0,1,H)[:,None]
a+= (np.clip((y-.5)*2,0,1)**1.5)[...,None]*np.array([26,20,70]) + np.array([5,4,12])
def box(x0,x1,y0,y1,c): a[int(y0*H):int(y1*H),int(x0*W):int(x1*W)]=c
box(.14,.30,.12,.34,[255,244,222]); box(.62,.68,.10,.46,[210,220,255]); box(.42,.56,.03,.09,[255,250,240]); box(.86,.93,.3,.5,[120,90,255])
Image.fromarray(a.clip(0,255).astype('u1')).filter(ImageFilter.GaussianBlur(4)).save(out+'/lamps.png',optimize=True)
# the night
W,H=1920,1200; y=np.linspace(0,1,H)[:,None,None]
a=np.array([4,3,10])*(1-y**1.6)+np.array([74,48,176])*y**1.6; a=np.repeat(a,W,1)
yy,xx=np.mgrid[0:H,0:W]
neb=np.exp(-(((xx-1350)/420)**2+((yy-330)/170)**2)); a+=neb[...,None]*np.array([10,26,64]); neb=np.exp(-(((xx-560)/260)**2+((yy-420)/120)**2)); a+=neb[...,None]*np.array([64,18,26])
a+=r.normal(0,2.2,(H,W,1))
im=Image.fromarray(a.clip(0,255).astype('u1')); s=np.zeros((H,W),float)
for _ in range(520): s[int(r.integers(H*.8)),r.integers(W)]=r.uniform(60,255)
st=np.asarray(Image.fromarray(s.astype('u1')).filter(ImageFilter.GaussianBlur(.9)),float)*4
for _ in range(16):
    cx,cy,L=r.integers(60,W-60),r.integers(40,int(H*.6)),r.integers(8,26)
    for d in range(-L,L+1):
        v=230*(1-abs(d)/L)**2
        for px,py in ((cx+d,cy),(cx,cy+d)): st[py,px]=max(st[py,px],v)
    st[cy-1:cy+2,cx-1:cx+2]=255
Image.fromarray((np.asarray(im,float)+st[...,None]*np.array([1,.93,.8])).clip(0,255).astype('u1')).resize((1440,900)).save(out+'/night.png',optimize=True)
f=np.zeros((128,128,3),'u1'); f[:]=[12,14,44]; f[:64,:64]=f[64:,64:]=[40,74,168]; Image.fromarray(f).save(out+'/floor.png',optimize=True)
b=np.linspace(0,1,256)[:,None,None]; w=.82+.18*np.sin(b*34+1.5*np.sin(b*11)); Image.fromarray((np.repeat(w,8,1)*np.array([255,235,215])).clip(0,255).astype('u1')).save(out+'/planet.png',optimize=True)
