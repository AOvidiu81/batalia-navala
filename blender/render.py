# Randări: previzualizare 3/4 și vedere de sus (transparent) pentru table
import bpy, math, sys, os
from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
name, mode = args[0], args[1]          # mode: preview | top
cells = int(args[2]) if len(args) > 2 else 3
OUT = "/home/claude/blender/out"
bpy.ops.wm.open_mainfile(filepath=f"{OUT}/{name}.blend")
sc = bpy.context.scene
ob = [o for o in sc.objects if o.type == "MESH"][0]
bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
L = mx.x - mn.x; Bw = mx.y - mn.y

sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"; sc.cycles.samples = int(args[3]) if len(args) > 3 else 24
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.35, 0.42, 0.5, 1); bg.inputs[1].default_value = 0.9

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 3.2; sun.data.angle = math.radians(2)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam

if len(args) > 4 and args[4] == "wreck":
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        b = m.node_tree.nodes.get("Principled BSDF")
        if not b: continue
        c = b.inputs["Base Color"].default_value
        b.inputs["Base Color"].default_value = (c[0]*.22+.02, c[1]*.18+.012, c[2]*.16+.01, 1)
        b.inputs["Roughness"].default_value = .95
        try: b.inputs["Emission Strength"].default_value = 0
        except: pass
if mode == "preview":
    sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    sc.render.resolution_x, sc.render.resolution_y = 1200, 620
    cam.data.lens = 50
    tgt = Vector((0, 0, 3)); pos = Vector((L*.75, -L*1.25, L*.38))
    cam.location = pos; d = tgt - pos; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    # mare simplă
    bpy.ops.mesh.primitive_plane_add(size=2000, location=(0, 0, 0))
    sea = bpy.context.active_object; m = bpy.data.materials.new("sea"); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (0.02, 0.07, 0.09, 1); p.inputs["Roughness"].default_value = .18
    sea.data.materials.append(m)
    sc.render.filepath = f"{OUT}/{name}_preview.png"
else:
    # vedere de sus, ortografică, fundal transparent; nava pe lungime = cells pătrate
    sun.rotation_euler = (math.radians(28), 0, math.radians(-40))
    px = 256
    sc.render.resolution_x, sc.render.resolution_y = cells*px, px
    sc.render.film_transparent = True
    cam.data.type = "ORTHO"
    cx = (mn.x + mx.x)/2
    # lungimea navei ocupă ~94% din lățimea imaginii; lățimea navei e scalată la ~50% din pătrat
    margin = .94
    cam.data.ortho_scale = L/margin
    target_beam_px = px*.5; beam_px = Bw*(cells*px)/(L/margin)
    ob.scale.y = target_beam_px/beam_px if beam_px > 0 else 1
    cam.location = (cx, 0, 300); cam.rotation_euler = (0, 0, 0)
    sc.render.filepath = f"{OUT}/top_{name}{'_wreck' if len(args)>4 and args[4]=='wreck' else ''}.png"
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
bpy.ops.render.render(write_still=True)
print("RENDER", sc.render.filepath)
