"""The lamps the plastic strike reflects.

  uv run --with numpy --with pillow tools/paint-stage.py window/forge"""
import sys, numpy as np
from PIL import Image, ImageFilter
out=sys.argv[1]
# lamps: an equirectangular room, black but for three softboxes and a violet floor glow
W,H=1024,512; a=np.zeros((H,W,3),float); y=np.linspace(0,1,H)[:,None]
a+= (np.clip((y-.5)*2,0,1)**1.5)[...,None]*np.array([26,20,70]) + np.array([5,4,12])
def box(x0,x1,y0,y1,c): a[int(y0*H):int(y1*H),int(x0*W):int(x1*W)]=c
box(.14,.30,.12,.34,[255,244,222]); box(.62,.68,.10,.46,[210,220,255]); box(.42,.56,.03,.09,[255,250,240]); box(.86,.93,.3,.5,[120,90,255])
Image.fromarray(a.clip(0,255).astype('u1')).filter(ImageFilter.GaussianBlur(4)).save(out+'/lamps.png',optimize=True)
