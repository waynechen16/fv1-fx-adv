"""Assembled 3D view of FV-1 FX Adv: 10HP panel + front board + main board, rendered with Blender.

Run:  Blender --background --python tools/render_assembly.py -- <dir with Front.glb / Main.glb / Panel.glb> <out dir>
The GLBs come from kicad-cli (see docs): `pcb export glb --user-origin 98.25x39.75mm ...`, so both boards share
the panel's top-left corner as origin (x right, y down = -Y here, F side = +Z).
Stack (mm): panel front z = +1.6, panel back z = 0; front board F surface z = -10 (jack bodies / USB-C reach the panel);
main board F surface 11 mm further back (8.5 mm socket + 2.5 mm header plastic), joined by M3 standoffs.
The panel is FV1_Panel's own GLB (black mask, ENIG art, silk: kicad-cli takes the colours from its stackup); jacks, pots, the encoder, the USB-C and the 2.0" display come from the board GLB.
Writes assembly_front.png, assembly_side.png, assembly_rear.png and assembly.glb (Draco) to <out dir>."""
import bpy, bmesh, math, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)
MM = 0.001
PW, PH, PT = 50.5, 128.5, 1.6            # 10HP panel (FV1_Panel.kicad_pcb, 1.6 mm FR4)
GLB_F = 1.55                            # F copper surface height in kicad-cli's GLB (1.6 mm board)
FRONT_Z, MAIN_Z = -10.0, -22.6           # F surfaces (front board 1.6 thick: back at -11.6; + 11 mm)

# panel parts, panel coordinates (mm, y down) -- same list as the docs' panel drawing
PARTS = [("IN L", "jack", 6.6, 18.3), ("IN R", "jack", 19.1, 18.3), ("OUT L", "jack", 31.6, 18.3), ("OUT R", "jack", 44.1, 18.3),
         ("SELECT", "enc", 42.6, 33.0), ("BANK", "btn", 42.6, 46.4), ("DRY/WET", "pot", 42.6, 57.2), ("PROG CV", "jack", 42.6, 76.2),
         ("USB", "usb", 43.5, 85.6), ("CLIP", "led", 41.5, 91.2), ("TRIG", "led", 47.0, 91.2),
         ("POT1", "pot", 8.3, 93.7), ("POT2", "pot", 20.8, 93.7), ("POT3", "pot", 33.3, 93.7),
         ("CV1", "jack", 6.6, 111.75), ("CV2", "jack", 19.1, 111.75), ("CV3", "jack", 31.6, 111.75), ("TRIG", "jack", 44.1, 111.75)]
HOLE = {"jack": 6.0, "enc": 7.0, "pot": 7.0, "btn": 5.0, "led": 3.2}
WIN = (18.25, 59.1, 32.0, 42.0)          # display window centre x, y, w, h
RAIL = [(7.5, 3.0), (43.06, 3.0), (7.5, 125.5), (43.06, 125.5)]
STANDOFF = [(31.75, 35.25), (44.75, 100.25)]   # board (30, 25) and (43, 90) + (1.75, 10.25)
LCD_POST = (33.25, 27.7)                         # M2 post under the display module, board (31.5, 17.45)


def P(x, y, z=0.0):
    return Vector((x * MM, -y * MM, z * MM))


def mat(name, color, metal=0.0, rough=0.5, emit=None, strength=1.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Specular"].default_value = spec
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def cyl(r, h, loc, verts=48, name="cyl", m=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r * MM, depth=h * MM, location=loc)
    o = bpy.context.object; o.name = name
    if m: o.data.materials.append(m)
    return o


def box(w, h, d, loc, name="box", m=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.scale = (w * MM, h * MM, d * MM)
    bpy.ops.object.transform_apply(scale=True)
    if m: o.data.materials.append(m)
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); objs[0].name = name
    return objs[0]


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- boards
for name, z in (("Front", FRONT_Z), ("Main", MAIN_Z), ("Panel", PT)):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, name + ".glb"))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.parent is None:      # KiCad's GLB has the board's B surface at z 0 and its F surface at +1.55
            o.location.z += (z - GLB_F) * MM
    if name == "Panel":                       # kicad-cli gives the mask alpha 0.83: over the gold-coloured copper it reads pale.
        for m in {sl.material for o in new if o.type == "MESH" for sl in o.material_slots if sl.material}:
            bs = m.node_tree.nodes.get("Principled BSDF")
            c = tuple(bs.inputs["Base Color"].default_value)[:3]
            if max(c) < .1:                       # black mask: nearly opaque, a little gloss (opaque: in this light the tone lines would only wash it out)
                bs.inputs["Base Color"].default_value = (.010, .009, .008, 1); bs.inputs["Alpha"].default_value = 1.0
                bs.inputs["Roughness"].default_value = .55; bs.inputs["Specular"].default_value = .15
                m.blend_method = "OPAQUE"
                for o in new:                     # lift the mask off the copper a hair: no z-fighting speckle
                    if o.type == "MESH" and any(sl.material == m for sl in o.material_slots):
                        o.location.z += .004 * MM
            elif c[0] > .6 and c[2] < .1:         # exposed ENIG
                bs.inputs["Base Color"].default_value = (.92, .56, .06, 1); bs.inputs["Metallic"].default_value = .35
                bs.inputs["Roughness"].default_value = .35

# ---------------------------------------------------------------- materials (the panel itself is Panel.glb, imported above)
alu = mat("alu", (0.8, 0.8, 0.82), metal=1.0, rough=0.25)
brass = mat("brass", (0.78, 0.6, 0.25), metal=1.0, rough=0.3)

# ---------------------------------------------------------------- hardware on the panel
for n, t, x, y in PARTS:
    if t == "jack":       # hex nut on the PJ398SM thread (the jack itself is the KiCad STEP model)
        cyl(4.0, 2.0, P(x, y, PT + 1.0), 6, "nut", alu)
    elif t == "enc":      # hex nut on the EC11 M7 thread (encoder = STEP model; like the RV09 pots, no knob)
        cyl(5.0, 1.6, P(x, y, PT + 0.8), 6, "nut", alu)
    elif t == "btn":
        cyl(2.2, 2.5, P(x, y, PT + 0.6), 32, "button", mat("btn", (0.85, 0.1, 0.1), rough=0.4))
    elif t == "led":
        c = (1.0, 0.15, 0.1) if n == "CLIP" else (0.2, 1.0, 0.45)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.5 * MM, location=P(x, y, PT - 0.6))
        o = bpy.context.object; o.data.materials.append(mat("led_" + n, c, rough=0.2, emit=c, strength=4.0))

# ---------------------------------------------------------------- panel parts
# all come from the board GLB: kicad/3d/PJ398SM_WQP518MA.step, Alpha_RV09AF-40-20K-B10K.step,
# EC11-THT-20K-thread-black.step and USB_C_SHOUHAN_TYPE-C-16PLT-H10.0.step (drawn by tools/gen_usbc_step.py)

# ---------------------------------------------------------------- 2.0" display: the module is J11's STEP in the board GLB
# (kicad/3d/LCD_2.0in_ST7789_36x63.2.step); only a lit active area is added on its glass
glass_m = mat("screen", (0.0, 0.0, 0.0), rough=0.4, emit=(0.02, 0.12, 0.35), strength=2.0, spec=0.05)
box(30.6, 40.8, 0.05, P(18.25, 59.1, 0.2), "lcd_aa", glass_m)

# ---------------------------------------------------------------- M3 standoffs between the boards
for x, y in STANDOFF:
    cyl(2.75, 11.0, P(x, y, MAIN_Z + 5.5), 6, "standoff", brass)
cyl(1.75, 6.6, P(LCD_POST[0], LCD_POST[1], FRONT_Z + 3.3), 16, "lcd_post", brass)   # front board F -> module PCB

# ---------------------------------------------------------------- lights, world, render
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.91, 0.93, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
for loc, e, s in (((0.2, 0.05, 0.22), 3, 0.25), ((-0.2, -0.2, 0.12), 2, 0.3), ((0.15, -0.1, -0.25), 9, 0.3)):
    bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object
    l.data.energy = e; l.data.size = s
    l.rotation_euler = (Vector((0.025, -0.064, -0.006)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "BLENDER_EEVEE"
sc.eevee.use_soft_shadows = True; sc.eevee.use_gtao = True; sc.eevee.taa_render_samples = 64
sc.render.film_transparent = False
sc.view_settings.view_transform = "Filmic"

centre = Vector((PW / 2 * MM, -PH / 2 * MM, -0.010))


def shot(name, eye, res=(1400, 1800), lens=60, target=centre):
    bpy.ops.object.camera_add(location=eye); cam = bpy.context.object
    cam.rotation_euler = (target - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens; cam.data.clip_start = 0.001
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)
    print("wrote", sc.render.filepath)


shot("assembly_front.png", (-0.075, -0.17, 0.26), res=(1400, 1700), lens=70)
shot("assembly_side.png", (0.30, -0.13, 0.03), res=(1800, 1100), lens=75)
shot("assembly_rear.png", (0.13, -0.19, -0.26), res=(1400, 1700), lens=55)

# ---------------------------------------------------------------- web model
for o in bpy.data.objects:
    o.select_set(o.type in ("MESH", "FONT", "CURVE", "EMPTY"))
for o in [o for o in bpy.data.objects if o.type == "FONT"]:   # text -> mesh for glTF
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target="MESH")
bpy.ops.object.select_all(action="SELECT")
for o in bpy.data.objects:
    if o.type in ("CAMERA", "LIGHT"): o.select_set(False)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "assembly.glb"), use_selection=True, export_draco_mesh_compression_enable=True,
                          export_draco_mesh_compression_level=6, export_apply=True)
print("wrote", os.path.join(OUT, "assembly.glb"))
