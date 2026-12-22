# Generează animații de foc, fum și explozie ca benzi de cadre (WebP cu transparență)
import numpy as np, cv2, os
from PIL import Image
OUT = "/home/claude/blender/out/fx"; os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
S = 128

def tile_noise(g, size, seed):
    r = np.random.default_rng(seed).random((g, g)).astype(np.float32)
    big = cv2.resize(np.tile(r, (3, 3)), (size*3, size*3), interpolation=cv2.INTER_CUBIC)
    return big[size:2*size, size:2*size]

def fbm(size, seed, octs=((4,.5),(8,.25),(16,.15),(32,.1))):
    n = sum(w*tile_noise(g, size, seed+i) for i,(g,w) in enumerate(octs))
    return (n - n.min())/(n.max()-n.min())

def scroll(img, dy):
    dy = int(round(dy)) % img.shape[0]
    return np.roll(img, -dy, axis=0)

def ramp(v, stops):
    xs = np.array([s[0] for s in stops], np.float32); cs = np.array([s[1] for s in stops], np.float32)
    out = np.zeros(v.shape + (3,), np.float32)
    for c in range(3): out[..., c] = np.interp(v, xs, cs[:, c])
    return out

def save_strip(frames, name, cols=None):
    n = len(frames); cols = cols or n; rows = (n + cols - 1)//cols
    h, w = frames[0].shape[:2]
    sheet = np.zeros((rows*h, cols*w, 4), np.uint8)
    for i,f in enumerate(frames):
        r, c = divmod(i, cols); sheet[r*h:(r+1)*h, c*w:(c+1)*w] = f
    Image.fromarray(sheet, "RGBA").save(f"{OUT}/{name}.webp", quality=88, method=6)
    Image.fromarray(sheet, "RGBA").save(f"{OUT}/{name}.png")
    print(name, sheet.shape, os.path.getsize(f"{OUT}/{name}.webp"))

yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
u = (xx - S/2)/(S/2); v = 1 - yy/S          # v: 0 jos, 1 sus

FIRE_COL = [(0,(0,0,0)),(.25,(.35,.02,0)),(.45,(.85,.18,.02)),(.65,(1,.5,.08)),(.82,(1,.8,.3)),(1,(1,.97,.85))]

def fire(n=16, seed=1):
    n1 = fbm(S, seed); n2 = fbm(S, seed+20, ((6,.6),(12,.3),(24,.1)))
    frames = []
    for i in range(n):
        t = i/n
        a = scroll(n1, t*S); b = scroll(n2, t*S*2)
        warp = (b - .5)*14
        a = cv2.remap(a, (xx + warp).astype(np.float32), yy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        width = .62*(1 - v**1.4) + .04
        shape = np.clip(1 - (np.abs(u)/np.maximum(width, .01))**2, 0, 1) * np.clip(v*6, 0, 1)
        inten = np.clip(shape*(.55 + .9*a) - v*.55, 0, 1)
        inten = np.clip((inten - .08)*1.35, 0, 1)
        col = ramp(inten, FIRE_COL)
        alpha = np.clip(inten*2.2, 0, 1)
        frames.append(np.dstack([col*255, alpha[...,None]*255]).astype(np.uint8))
    return frames

def smoke(n=16, seed=5, dark=.22):
    n1 = fbm(S, seed); n2 = fbm(S, seed+40, ((5,.6),(10,.3),(20,.1)))
    frames = []
    for i in range(n):
        t = i/n
        a = scroll(n1, t*S); b = scroll(n2, t*S)
        warp = (b - .5)*22
        a = cv2.remap(a, (xx + warp).astype(np.float32), yy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        width = .22 + .55*v
        shape = np.clip(1 - (np.abs(u - .25*v*v)/width)**2, 0, 1) * np.clip(v*5, 0, 1) * np.clip((1 - v)*2.2, 0, 1)
        dens = np.clip(shape*(.35 + 1.0*a) - .25, 0, 1)
        g = dark + .35*a*(.4 + v)
        col = np.dstack([g, g*.97, g*.95])
        alpha = np.clip(dens*1.6, 0, .92)
        frames.append(np.dstack([np.clip(col,0,1)*255, alpha[...,None]*255]).astype(np.uint8))
    return frames

def explosion(n=24, seed=9):
    n1 = fbm(S, seed); n2 = fbm(S, seed+3, ((6,.6),(12,.3),(24,.1)))
    r = np.sqrt(u**2 + ((v-.45)*1.1/1)**2 *1.0)
    frames = []
    for i in range(n):
        t = i/(n-1)
        R = .18 + .78*(1 - (1-t)**2.2)
        a = scroll(n1, t*S*.6); b = scroll(n2, t*S*.3)
        edge = R*(.78 + .35*a)
        body = np.clip(1 - r/edge, 0, 1)
        heat = np.clip(1.25 - t*1.6, 0, 1)
        inten = np.clip(body*1.6*(0.5 + .8*b), 0, 1)
        fire_c = ramp(np.clip(inten*heat*1.2, 0, 1), FIRE_COL)
        sm = .18 + .25*a
        smoke_c = np.dstack([sm, sm*.96, sm*.94])
        mix = np.clip((t - .25)*1.8 + (1-inten)*.6, 0, 1)[...,None]
        col = fire_c*(1-mix) + smoke_c*mix
        alpha = np.clip(body*3.0, 0, 1) * np.clip((1 - t)*2.4, 0, 1)
        frames.append(np.dstack([np.clip(col,0,1)*255, alpha[...,None]*255]).astype(np.uint8))
    return frames

save_strip(fire(), "fire")
save_strip(smoke(), "smoke")
save_strip(smoke(seed=11, dark=.5), "smoke_light")
save_strip(explosion(), "explosion")
