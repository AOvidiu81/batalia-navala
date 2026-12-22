import numpy as np, cv2
from PIL import Image
S=512
def tile_noise(gx, gy, seed):
    r=np.random.default_rng(seed).random((gy,gx)).astype(np.float32)
    big=cv2.resize(np.tile(r,(3,3)),(S*3,S*3),interpolation=cv2.INTER_CUBIC); return big[S:2*S,S:2*S]
yy,xx=np.mgrid[0:S,0:S].astype(np.float32)/S
base=sum(w*tile_noise(g,g,i) for i,(g,w) in enumerate([(3,.5),(6,.3),(12,.2)])); base=(base-base.min())/(base.max()-base.min())
phase=tile_noise(4,4,30)*6.28*2
sw=np.zeros((S,S),np.float32)
for k,(fx,fy,a) in enumerate([(10,3,1),(17,-6,.6),(29,9,.35),(41,-14,.2)]):
    ph=tile_noise(5,5,60+k)*6.28*1.5
    sw+=a*np.sin(2*np.pi*(fx*xx+fy*yy)+ph)
sw=(sw-sw.min())/(sw.max()-sw.min())
crest=np.clip((sw-.72)*3.2,0,1)**1.5
trough=np.clip((.35-sw)*2,0,1)
deep=np.array([0.035,0.15,0.21]); mid=np.array([0.07,0.27,0.35])
col=deep*(1-base[...,None])+mid*base[...,None]
col=col*(1-trough[...,None]*.35)+np.array([.32,.55,.62])*crest[...,None]*.35
cap=np.clip((tile_noise(64,64,90)-.8)*6,0,1)*np.clip((sw-.8)*6,0,1)
col=col*(1-cap[...,None]*.8)+np.array([.86,.93,.95])*cap[...,None]*.8
img=(np.clip(col,0,1)*255).astype(np.uint8)
img=cv2.GaussianBlur(img,(0,0),.6)
Image.fromarray(img).save('/home/claude/batalia/assets/ocean.webp',quality=82,method=6)
Image.fromarray(img).save('/home/claude/blender/out/ocean.png')
import os; print(os.path.getsize('/home/claude/batalia/assets/ocean.webp'))
