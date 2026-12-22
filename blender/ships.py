# Construiește navele pentru Bătălia Navală în Blender (bpy) și le exportă ca .glb
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index("--out")+1] if "--out" in sys.argv else "/home/claude/blender/out"
os.makedirs(OUT, exist_ok=True)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------- materiale PBR ----------
MATS = {}
def mat(name, rgb, rough=.55, metal=.3, emit=None):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = 1.0
    MATS[name] = m; return m

def materials():
    MATS.clear()
    return dict(
        hull = mat("Hull",  (0.20,0.235,0.26), .5, .45),
        boot = mat("Boot",  (0.18,0.035,0.03), .7, .1),
        deck = mat("Deck",  (0.13,0.14,0.15), .9, .15),
        sup  = mat("Super", (0.42,0.46,0.49), .5, .35),
        sup2 = mat("Super2",(0.30,0.33,0.36), .55, .35),
        dark = mat("Dark",  (0.05,0.055,0.06), .6, .5),
        black= mat("Black", (0.01,0.01,0.01), .9, .0),
        glass= mat("Glass", (0.01,0.02,0.03), .08, .9),
        white= mat("White", (0.75,0.77,0.78), .45, .1),
        paint= mat("Paint", (0.85,0.85,0.85), .6, .0),
        yell = mat("Yellow",(0.80,0.60,0.05), .6, .0),
        red  = mat("RedLight",(0.9,0.05,0.02), .5, .0, emit=(1,0.05,0.02)),
        subm = mat("SubHull",(0.035,0.04,0.045), .45, .5),
        jet  = mat("Jet",   (0.33,0.36,0.38), .45, .55),
        orange=mat("Orange",(0.9,0.35,0.05), .6, .0),
    )

# ---------- utilitare ----------
PARTS = []
def link(ob):
    bpy.context.scene.collection.objects.link(ob); PARTS.append(ob); return ob

def mesh_from_bm(bm, name, m):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); me.materials.append(m)
    return link(ob)

def apply_mods(ob):
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    for md in list(ob.modifiers):
        try: bpy.ops.object.modifier_apply(modifier=md.name)
        except Exception as e: print("mod fail", e)

def bevel(ob, w=.12, seg=2, ang=40):
    md = ob.modifiers.new("bev", "BEVEL"); md.width = w; md.segments = seg; md.limit_method = "ANGLE"; md.angle_limit = math.radians(ang)
    apply_mods(ob); return ob

def box(name, m, size, loc, taper=(1,1), rot=0, bev=.1):
    """cutie cu fața de sus micșorată (taper x,y) -> forme navale înclinate"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
        if v.co.z > 0: v.co.x *= taper[0]; v.co.y *= taper[1]
    ob = mesh_from_bm(bm, name, m); ob.location = (loc[0], loc[1], loc[2] + size[2]/2); ob.rotation_euler.z = rot
    if bev: bevel(ob, bev, 2)
    return ob

def cyl(name, m, r1, r2, h, loc, rot=(0,0,0), seg=20, bev=0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    ob = mesh_from_bm(bm, name, m); ob.location = loc; ob.rotation_euler = rot
    for p in ob.data.polygons: p.use_smooth = True
    if bev: bevel(ob, bev, 2, 60)
    return ob

def sphere(name, m, r, loc, scale=(1,1,1), seg=20):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg//2, radius=r)
    ob = mesh_from_bm(bm, name, m); ob.location = loc; ob.scale = scale
    for p in ob.data.polygons: p.use_smooth = True
    return ob

def text(name, m, body, size, loc, rot):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body; cu.size = size; cu.extrude = .01; cu.align_x = "CENTER"; cu.align_y = "CENTER"
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot; ob.data.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH"); PARTS.append(ob); return ob

def plane(name, m, sx, sy, loc, rot=0):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    for v in bm.verts: v.co.x *= sx; v.co.y *= sy
    ob = mesh_from_bm(bm, name, m); ob.location = loc; ob.rotation_euler.z = rot; return ob

# ---------- corp de navă (secțiuni transversale) ----------
def hull(L, B, F, D, M, sheer=2.5, rake=6.0, transom=.85, flare=.10, bowstart=.52, name="Hull"):
    NS, NK = 64, 14
    def half(u, z):
        # lățimea la stația u (0 pupa -> 1 prova) și înălțimea z
        if u < bowstart: f = transom + (1-transom)*min(1, u/0.12)
        else: q = (u-bowstart)/(1-bowstart); f = max(0.0, (1 - q**1.9))**0.62
        if z < 0: zz = -z/D; w = f*(1 - 0.55*zz**1.6) * (1 - 0.35*max(0,u-0.75)/0.25*zz)
        else: w = f*(1 + flare*(z/max(F,1))*(0.5 + u))
        return max(0.02, B/2*w)
    def deckz(u): return F + sheer*(u**3)
    bm = bmesh.new(); rows = []
    for i in range(NS+1):
        u = i/NS; ring = []
        top = deckz(u)
        for k in range(NK+1):
            t = k/NK
            z = (-D + (k/6)*(D+0.5)) if k <= 6 else (0.5 + ((k-6)/(NK-6))*(top-0.5))
            x = -L/2 + u*L + (rake*t*max(0,(u-0.9)/0.1) if u>0.9 else 0)
            ring.append((x, z))
        rows.append(ring)
    # puncte: babord (y-) și tribord (y+) pentru fiecare nivel k
    V = []
    for i,ring in enumerate(rows):
        u = i/NS; side = []
        for sgn in (-1, 1):
            col = []
            for k,(x,z) in enumerate(ring):
                y = sgn*half(u, z)
                col.append(bm.verts.new((x, y, z)))
            side.append(col)
        V.append(side)
    bm.verts.ensure_lookup_table()
    for i in range(NS):
        for s in (0,1):
            for k in range(NK):
                a, b, c, d = V[i][s][k], V[i+1][s][k], V[i+1][s][k+1], V[i][s][k+1]
                bm.faces.new((a,b,c,d) if s==1 else (d,c,b,a))
        # chilă
        bm.faces.new((V[i][1][0], V[i+1][1][0], V[i+1][0][0], V[i][0][0]))
    # punte
    for i in range(NS):
        bm.faces.new((V[i][0][NK], V[i+1][0][NK], V[i+1][1][NK], V[i][1][NK]))
    # oglinda pupei
    bm.faces.new([V[0][0][k] for k in range(NK+1)] + [V[0][1][k] for k in range(NK,-1,-1)])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); link(ob)
    me.materials.append(M["hull"]); me.materials.append(M["boot"]); me.materials.append(M["deck"])
    for p in me.polygons:
        c = p.center; p.use_smooth = True
        if p.normal.z > 0.8 and c.z > F*0.6: p.material_index = 2
        elif c.z < 0.5: p.material_index = 1
    me.set_sharp_from_angle(angle=math.radians(35))
    return ob, deckz, half

def rail(points, m, r=.05):
    cu = bpy.data.curves.new("rail", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 1
    sp = cu.splines.new("POLY"); sp.points.add(len(points)-1)
    for i,p in enumerate(points): sp.points[i].co = (*p, 1)
    ob = bpy.data.objects.new("rail", cu); bpy.context.scene.collection.objects.link(ob); ob.data.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH"); PARTS.append(ob); return ob

def deck_rails(L, deckz, half, M, u0=.04, u1=.97):
    for sgn in (-1,1):
        pts = []
        for i in range(41):
            u = u0 + (u1-u0)*i/40; x = -L/2 + u*L; z = deckz(u)
            pts.append((x, sgn*(half(u, z)-.35), z + 1.0))
        rail(pts, MATS["Super2"], .045)

# ---------- elemente ----------
def turret(x, z, s, M, twin=False, dirx=1):
    box("turret", M["sup"], (4.2*s, 3.6*s, 1.8*s), (x, 0, z), taper=(.72,.8), bev=.15*s)
    for dy in ((-.45*s, .45*s) if twin else (0,)):
        cyl("barrel", M["dark"], .2*s, .16*s, 7.5*s, (x + dirx*5.2*s, dy, z + 1.1*s), rot=(0, math.radians(90 - 4*dirx), 0), seg=12)
        cyl("mantlet", M["sup2"], .45*s, .45*s, 1.0*s, (x + dirx*1.9*s, dy, z + 1.05*s), rot=(0, math.radians(90), 0), seg=12)

def vls(x, z, nx, ny, M):
    box("vlsbase", M["sup2"], (nx*1.25+.5, ny*1.25+.5, .45), (x, 0, z), bev=.05)
    for i in range(nx):
        for j in range(ny):
            box("cell", M["dark"], (1.0, 1.0, .12), (x - (nx-1)*1.25/2 + i*1.25, -(ny-1)*1.25/2 + j*1.25, z + .45), bev=0)

def mast(x, z, h, M, wide=4.0):
    cyl("mast", M["sup2"], .55, .22, h, (x, 0, z + h/2), seg=10)
    for f, w in ((.55, wide), (.78, wide*.7)):
        box("yard", M["dark"], (.25, w, .2), (x, 0, z + h*f), bev=0)
    sphere("dome", M["white"], 1.1, (x, 0, z + h + .9))
    sphere("light", M["red"], .18, (x, 0, z + h + 2.1), seg=8)
    box("radar", M["dark"], (.4, 3.0, .7), (x + .6, 0, z + h*.45), bev=.05)

def spy(x, y, z, ry, M):
    ob = cyl("spy", M["sup2"], 1.9, 1.9, .25, (x, y, z), rot=(math.radians(90), 0, ry), seg=8); return ob

def funnel(x, z, w, h, M, B):
    box("funnel", M["sup2"], (w, B*.34, h), (x, 0, z), taper=(.78,.82), bev=.2)
    box("cap", M["black"], (w*.75, B*.26, .5), (x, 0, z + h), bev=.05)

def boat(x, y, z, M):
    sphere("boat", M["orange"], 1.0, (x, y, z), scale=(2.6, .75, .55), seg=16)
    box("davit", M["dark"], (.15, .15, 1.6), (x-1.6, y, z-1.3), bev=0); box("davit", M["dark"], (.15, .15, 1.6), (x+1.6, y, z-1.3), bev=0)

def ciws(x, z, M):
    cyl("ciwsb", M["white"], .9, 1.0, 1.2, (x, 0, z + .6), seg=16)
    sphere("ciwsd", M["white"], .95, (x, 0, z + 1.6), scale=(1,1,1.2), seg=16)
    cyl("ciwsg", M["dark"], .12, .12, 2.2, (x + 1.2, 0, z + 1.2), rot=(0, math.radians(90), 0), seg=8)

def windows(x, z, w, h, M, tilt=-.3):
    ob = box("win", M["glass"], (.18, w, h), (x, 0, z), bev=0); ob.rotation_euler.y = tilt

def hull_numbers(txt, x, z, B, M):
    for sgn in (-1, 1):
        text("num", M["paint"], txt, B*.3, (x, sgn*(B/2*1.0 + .04), z), (math.radians(90), 0, 0 if sgn<0 else math.pi))

def jet(x, y, z, rot, M):
    g = []
    g.append(cyl("fus", M["jet"], .55, .8, 14, (x, y, z + .9), rot=(0, math.radians(90), rot), seg=12))
    bm = bmesh.new()
    pts = [(2.5,0),(-3,5.4),(-4.6,5.4),(-3.6,0),(-4.6,-5.4),(-3,-5.4)]
    vs = [bm.verts.new((px,py,0)) for px,py in pts]; bm.faces.new(vs)
    slab(bm, .18)
    w = mesh_from_bm(bm, "wing", M["jet"]); w.location = (x, y, z + .8); w.rotation_euler.z = rot
    t = box("tail", M["jet"], (2.4, .12, 2.6), (x - 5.6*math.cos(rot), y - 5.6*math.sin(rot), z + .9), taper=(.5,1), bev=0); t.rotation_euler.z = rot
    sphere("canopy", M["glass"], .55, (x + 3.6*math.cos(rot), y + 3.6*math.sin(rot), z + 1.5), scale=(2.4,.8,.8)).rotation_euler.z = rot

def slab(bm, th):
    r = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    vs = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=vs, vec=(0, 0, th))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

def finish(name):
    # unește toate piesele într-un singur obiect și exportă
    bpy.ops.object.select_all(action="DESELECT")
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    tris = sum(len(p.vertices)-2 for p in ob.data.polygons)
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_texcoords=False, export_normals=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"))
    print("EXPORT", name, tris, "tris", os.path.getsize(path), "bytes")
    return ob

# ---------- nave ----------
def destroyer(cruiser=False):
    reset(); M = materials(); PARTS.clear()
    L, B, F, D = (142, 16.5, 8.5, 6.2) if cruiser else (118, 13.6, 7.2, 5.2)
    _, deckz, half = hull(L, B, F, D, M, sheer=3.0 if cruiser else 2.6, rake=7)
    dz = lambda x: deckz((x + L/2)/L)
    deck_rails(L, deckz, half, M)
    s = 1.15 if cruiser else 1.0
    turret(L*.36, dz(L*.36), s, M, twin=cruiser)
    if cruiser: turret(L*.27, dz(L*.27) + 1.2, 1.05, M, twin=True); box("barb", M["sup2"], (4.5,4.5,1.2), (L*.27, 0, dz(L*.27)), bev=.1)
    vls(L*(.2 if cruiser else .265), dz(L*.26), 6 if cruiser else 5, 4, M)
    x0, sl = (L*.02, L*.18) if cruiser else (L*.03, L*.165)
    base = dz(x0)
    box("superA", M["sup"], (sl, B*.82, 8.4), (x0, 0, base), taper=(.9,.9), bev=.25)
    box("superB", M["sup"], (sl*.55, B*.66, 4.6), (x0 + sl*.18, 0, base + 8.4), taper=(.85,.88), bev=.2)
    windows(x0 + sl*.18 + sl*.55/2*.86 + .2, base + 11.1, B*.55, 1.3, M)
    spy(x0 + sl*.38, B*.41, base + 6, math.radians(-25), M); spy(x0 + sl*.38, -B*.41, base + 6, math.radians(25), M)
    mast(x0 + sl*.1, base + 13, 17 if cruiser else 14, M)
    ciws(x0 + sl*.38, base + 13, M)
    funnel(-L*.06, dz(-L*.06), 7 if cruiser else 6, 6.5, M, B)
    if cruiser: funnel(-L*.17, dz(-L*.17), 6.5, 6, M, B)
    boat(-L*.09, B*.44, dz(-L*.09) + 4.2, M); boat(-L*.09, -B*.44, dz(-L*.09) + 4.2, M)
    box("hangar", M["sup"], (L*.22, B*.86, 6.6), (-L*.25, 0, dz(-L*.25)), taper=(.97,.95), bev=.25)
    ciws(-L*.25, dz(-L*.25) + 6.6, M)
    if cruiser:
        turret(-L*.41, dz(-L*.41), 1.05, M, twin=True, dirx=-1)
        vls(-L*.33, dz(-L*.33), 5, 4, M)
    else:
        z = dz(-L*.42) + .05
        cyl("pad", M["paint"], B*.36, B*.36, .03, (-L*.42, 0, z), seg=40)
        cyl("padin", M["deck"], B*.33, B*.33, .05, (-L*.42, 0, z+.01), seg=40)
        text("H", M["paint"], "H", B*.3, (-L*.42, 0, z + .06), (0, 0, math.radians(90)))
    hull_numbers("C 62" if cruiser else "D 154", L*.24, dz(L*.24) - 3, B, M)
    # detalii: plute de salvare, antene, aripi de comandă, ancore
    for k in range(4):
        for sgn in (-1,1):
            cyl("raft", M["white"], .45, .45, 1.4, (-L*.02 + k*1.6, sgn*(B*.42), dz(0) + .5), rot=(0, math.radians(90), 0), seg=12)
    for ax in (x0 - sl*.3, -L*.16, -L*.3):
        cyl("whip", M["dark"], .05, .03, 6, (ax, B*.3, dz(ax) + 9), seg=6); cyl("whip", M["dark"], .05, .03, 6, (ax, -B*.3, dz(ax) + 9), seg=6)
    box("wingP", M["sup"], (2.2, 1.6, .9), (x0 + sl*.3, B*.4, base + 10.4), bev=.08); box("wingS", M["sup"], (2.2, 1.6, .9), (x0 + sl*.3, -B*.4, base + 10.4), bev=.08)
    for sgn in (-1,1):
        box("anchor", M["dark"], (1.2, .25, 1.0), (L*.43, sgn*(half(.93, dz(L*.43)-1.5)+.05), dz(L*.43) - 2.6), bev=0)
    box("bulwark", M["hull"], (L*.08, B*.55, .9), (L*.42, 0, dz(L*.42)), taper=(.6, .5), bev=.08)
    box("eq1", M["sup2"], (3, 2.4, 1.6), (L*.12, B*.15, dz(L*.12)), bev=.1); box("eq2", M["sup2"], (2.2, 1.8, 1.2), (-L*.37, B*.25, dz(-L*.37)), bev=.08)
    return finish("cruiser" if cruiser else "destroyer")

def carrier():
    reset(); M = materials(); PARTS.clear()
    L, B, F, D = 190, 27, 9.5, 9
    _, deckz, half = hull(L, B, F, D, M, sheer=1.0, rake=5, flare=.25, bowstart=.6)
    fz = F + 4.5   # partea de jos a punții de zbor
    # punte de zbor cu extensie oblică
    bm = bmesh.new()
    poly = [(-L*.52, -B*.55), (L*.42, -B*.55), (L*.53, -B*.2), (L*.53, B*.25), (L*.1, B*.8), (-L*.25, B*.95), (-L*.52, B*.62)]
    vs = [bm.verts.new((x, y, 0)) for x,y in poly]; bm.faces.new(vs); slab(bm, 1.6)
    fd = mesh_from_bm(bm, "flight", mat("FlightDeck", (0.16,0.17,0.18), .85, .1)); fd.location.z = fz
    box("hangarwall", M["hull"], (L*.92, B*1.0, fz - F + .1), (0, 0, F - .1), bev=.2)
    fz = fz + 1.6   # de aici: suprafața punții de zbor
    # marcaje
    plane("cl", M["paint"], L*.9, .35, (0, 0, fz + .02))
    import math as m_
    ang = math.radians(9)
    p = plane("al", M["yell"], L*.6, .35, (-L*.05, B*.32, fz + .025), rot=ang)
    for i in range(14): plane("dash", M["paint"], 3.5, .25, (-L*.45 + i*12, B*.55, fz + .02))
    for (ex, ey) in ((L*.05, -B*.42), (-L*.2, -B*.42), (-L*.3, B*.5)):
        plane("elev", M["sup2"], 15, 13, (ex, ey, fz + .015))
    # insula
    ix = L*.12; iy = -B*.5
    box("island", M["sup"], (22, 7, 14), (ix, iy, fz), taper=(.92,.85), bev=.3)
    box("island2", M["sup"], (12, 5.5, 5), (ix + 2, iy, fz + 14), taper=(.9,.85), bev=.25)
    windows(ix + 2 + 12*.45*.9 + .3, fz + 17.4, 4.5, 1.2, M)
    spy(ix + 9, iy + 3.6, fz + 10, math.radians(-15), M); spy(ix - 9, iy + 3.6, fz + 10, math.radians(15), M)
    mast(ix + 1, fz + 19, 13, M, wide=6)
    box("stack", M["sup2"], (6, 5, 4), (ix - 6, iy, fz + 14), bev=.2)
    for (x, y, r) in ((-70,-8,.5),(-58,-8,.5),(-46,-8,.5),(-82,10,.4),(-70,12,.4),(-30,18,-.2),(55,16,2.6),(68,16,2.6),(30,-6,0),(5,22,.3)):
        jet(x, y, fz, r, M)
    hull_numbers("72", L*.38, F - 1.5, B, M)
    text("deck72", M["paint"], "72", 14, (L*.38, 0, fz + .03), (0, 0, math.radians(90)))
    return finish("carrier")

def submarine():
    reset(); M = materials(); PARTS.clear()
    L, R = 76, 4.2
    bm = bmesh.new(); NS, NR = 60, 24; rings = []
    for i in range(NS+1):
        u = i/NS; x = -L/2 + u*L
        if u > .88: r = R*math.sqrt(max(0, 1 - ((u-.88)/.12)**2))
        elif u > .35: r = R
        else: r = R*(.12 + .88*(u/.35)**.7)
        ring = []
        for j in range(NR):
            a = 2*math.pi*j/NR; ring.append(bm.verts.new((x, r*math.cos(a), r*math.sin(a))))
        rings.append(ring)
    for i in range(NS):
        for j in range(NR):
            bm.faces.new((rings[i][j], rings[i][(j+1)%NR], rings[i+1][(j+1)%NR], rings[i+1][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.03); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    sub = mesh_from_bm(bm, "subhull", M["subm"]); sub.location.z = 1.9 - R
    box("deckline", M["dark"], (L*.42, 1.6, .08), (L*.02, 0, 1.88), bev=0)
    box("sail", M["subm"], (10, 2.2, 6.4), (L*.18, 0, 1.6), taper=(.86,.75), bev=.6)
    box("planes", M["subm"], (2.4, 8, .25), (L*.2, 0, 5.6), bev=.1)
    for k,(h) in enumerate((3.2, 2.4, 1.6)):
        cyl("periscope", M["dark"], .12, .12, h, (L*.16 + k*.9, 0, 8 + h/2), seg=8)
    box("rudderV", M["subm"], (3.5, .3, 9), (-L*.46, 0, 1.9 - R - 4.5 + .5), bev=.1)
    box("rudderH", M["subm"], (3.5, 9, .3), (-L*.46, 0, 1.9 - R), bev=.1)
    cyl("prop", M["dark"], .6, .2, 1.4, (-L*.5 - .4, 0, 1.9 - R), rot=(0, math.radians(90), 0), seg=10)
    return finish("submarine")

def patrol():
    reset(); M = materials(); PARTS.clear()
    L, B, F, D = 42, 7.2, 3.4, 2.1
    _, deckz, half = hull(L, B, F, D, M, sheer=1.3, rake=3, transom=.9, flare=.18, bowstart=.55)
    dz = lambda x: deckz((x + L/2)/L)
    MATS["Super"] = M["white"]
    deck_rails(L, deckz, half, M, .06, .95)
    box("cabin", M["white"], (L*.32, B*.74, 3.4), (L*.0, 0, dz(0)), taper=(.88,.9), bev=.25)
    box("bridge", M["white"], (L*.17, B*.62, 2.0), (L*.04, 0, dz(0) + 3.4), taper=(.85,.9), bev=.2)
    windows(L*.04 + L*.17*.5*.85 + .1, dz(0) + 4.4, B*.55, .9, M, tilt=-.5)
    windows(L*.0 + L*.32*.5*.88 + .1, dz(0) + 2.4, B*.62, .7, M, tilt=-.35)
    mast(L*.0, dz(0) + 5.4, 5.5, M, wide=2.2)
    turret(L*.3, dz(L*.3), .38, M)
    box("rhib", M["orange"], (5.5, 2.2, .7), (-L*.36, 0, dz(-L*.36)), bev=.3)
    hull_numbers("P 158", L*.12, dz(L*.12) - 1.6, B, M)
    return finish("patrol")

def missile():
    reset(); M = materials(); PARTS.clear()
    cyl("body", M["white"], .27, .27, 5.2, (0,0,0), rot=(0, math.radians(90), 0), seg=20)
    cyl("nose", M["white"], .27, .0, 1.4, (3.3,0,0), rot=(0, math.radians(90), 0), seg=20)
    cyl("band", M["red"], .28, .28, .3, (1.6,0,0), rot=(0, math.radians(90), 0), seg=20)
    for k in range(4):
        a = k*math.pi/2
        f = box("fin", M["dark"], (1.0, .05, .9), (-2.2, .55*math.cos(a), .55*math.sin(a) - .45), bev=0); f.rotation_euler.x = a
        w = box("wing", M["dark"], (1.2, .04, .6), (.6, .45*math.cos(a+math.pi/4), .45*math.sin(a+math.pi/4) - .3), bev=0); w.rotation_euler.x = a + math.pi/4
    return finish("missile")

if __name__ == "__main__":
    which = sys.argv[sys.argv.index("--only")+1].split(",") if "--only" in sys.argv else ["destroyer","cruiser","carrier","submarine","patrol","missile"]
    for w in which:
        {"destroyer": lambda: destroyer(False), "cruiser": lambda: destroyer(True), "carrier": carrier, "submarine": submarine, "patrol": patrol, "missile": missile}[w]()
