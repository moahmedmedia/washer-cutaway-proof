"""
Padlock cutaway - film 1 for the channel. 789 frames at 24 fps, 12 beats.

WHY a padlock: the pipeline already renders metal and mechanism well, and a padlock
needs no water and no cloth, so the first film ships on what is proven.

FIVE pins, five chambers. The bitting heights differ; lifting all five stacks so their
breaks land on the shear line is the entire subject of the film.

Beats (frame numbers are nominal - the voice sets the real timing, so every animation
is driven by a beat fraction, not a hard frame):
  1  0.00  wide 3/4 of the closed lock, body sliced open
  2  0.09  macro on a shackle notch, bolt seated
  3  0.15  both legs, both bolts
  4  0.21  underside: key enters the keyway
  5  0.28  inside the plug, end-on: five holes
  6  0.35  section through one stack: spring, driver, key pin, shear line
  7  0.44  all five stacks, drivers hanging across the shear line
  8  0.53  key cuts lift the key pins
  9  0.62  all five breaks snap to the shear line
 10  0.72  quarter turn, cam swings, bolts withdraw
 11  0.81  shackle springs up
 12  0.89  full open, slow orbit

Run:
  blender -b -noaudio --python padlock_scene.py -- --stills 40,300,500,600,760
"""
import bpy
import math
import sys
import argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument('--res', default='1080x1920')
ap.add_argument('--samples', type=int, default=12)
ap.add_argument('--frame', type=int, default=0)
ap.add_argument('--stills', default='')
ap.add_argument('--start', type=int, default=1)
ap.add_argument('--end', type=int, default=789)
ap.add_argument('--out', default='/tmp/p_')
ap.add_argument('--build-only', type=int, default=0)
ap.add_argument('--shadow', type=int, default=2)
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

RX, RY = (int(v) for v in A.res.split('x'))
F_END = A.end

def B(t):
    """beat fraction to frame"""
    return max(1, int(round(t * F_END)))

# ---------------------------------------------------------------- helpers
def mat(name, color, rough=0.4, metal=0.0, trans=0.0, ior=1.45, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for key, val in (('Transmission Weight', trans), ('IOR', ior), ('Coat Weight', coat)):
        if key in p.inputs:
            p.inputs[key].default_value = val
    return m

def smooth(ob):
    for f in ob.data.polygons:
        f.use_smooth = True
    return ob

def bevel(ob, w=0.0005, seg=2):
    b = ob.modifiers.new('bev', 'BEVEL')
    b.width = w
    b.segments = seg
    b.limit_method = 'ANGLE'
    b.angle_limit = math.radians(35)
    return ob

def cyl(name, loc, r, depth, material, axis='Y', verts=48, bev=0.0004, sm=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = {'Y': (math.pi / 2, 0, 0), 'Z': (0, 0, 0), 'X': (0, math.pi / 2, 0)}[axis]
    ob.data.materials.append(material)
    if bev:
        bevel(ob, bev)
    if sm:
        smooth(ob)
    return ob

def box(name, loc, size, material, bev=0.0006, sm=False):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(material)
    if bev:
        bevel(ob, bev)
    if sm:
        smooth(ob)
    return ob

def boolean_cut(ob, cutter):
    m = ob.modifiers.new('cut', 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.object = cutter
    m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier='cut')
    return ob

def cut_with_plane(ob, axis, value, keep_positive=True):
    """Remove everything on one side of an axis-aligned plane.

    WHY the sign is what it is: the cutter is the part that gets subtracted, so to KEEP
    the positive side the cutter has to sit on the negative side. The first version had
    this backwards and quietly kept the wrong half of the body, the plug and every pin,
    which is why the section showed an empty bore.
    """
    size = 2.0
    loc = [0, 0, 0]
    loc[axis] = value - (size / 2 if keep_positive else -size / 2)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    c = bpy.context.object
    c.scale = (size, size, size)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    boolean_cut(ob, c)
    bpy.data.objects.remove(c, do_unlink=True)
    return ob

def cut_with_box(ob, loc, size, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    c = bpy.context.object
    c.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    boolean_cut(ob, c)
    bpy.data.objects.remove(c, do_unlink=True)
    return ob

# ---------------------------------------------------------------- materials
M_BRASS = mat('brass', (0.74, 0.55, 0.22), rough=0.28, metal=1.0)
M_BRASS_CUT = mat('brass_cut', (0.58, 0.42, 0.17), rough=0.42, metal=1.0)
M_STEEL = mat('steel', (0.70, 0.71, 0.73), rough=0.22, metal=1.0)
M_STEEL_DARK = mat('steel_dark', (0.42, 0.43, 0.45), rough=0.30, metal=1.0)
M_PIN = mat('pin', (0.84, 0.78, 0.60), rough=0.16, metal=1.0)
M_KEY = mat('key', (0.66, 0.60, 0.46), rough=0.24, metal=1.0)
M_SPRING = mat('spring', (0.52, 0.53, 0.55), rough=0.28, metal=1.0)
M_BENCH = mat('bench', (0.10, 0.11, 0.13), rough=0.6)

sc = bpy.context.scene

# ---------------------------------------------------------------- dimensions
BODY_X, BODY_Y, BODY_Z = 0.048, 0.024, 0.042
PLUG_R = 0.0115
PLUG_L = 0.021
PIN_R = 0.0021
NPIN = 5
PIN_Y0 = -0.0105
PIN_DY = 0.0070
LEG_X = 0.0155
LEG_R = 0.0042

# ---------------------------------------------------------------- body
body = box('body', (0, 0, 0), (BODY_X, BODY_Y, BODY_Z), M_BRASS, bev=0.0035, sm=True)
# the bore the plug rides in
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=PLUG_R + 0.0004, depth=BODY_Y + 0.02,
                                    location=(0, 0, 0), rotation=(math.pi / 2, 0, 0))
bore = bpy.context.object
boolean_cut(body, bore)
bpy.data.objects.remove(bore, do_unlink=True)

# WHY a wedge and not a flat slice: a single flat cut hides the far bolt. A wedge taken
# out of the front-right quadrant exposes both bolts and the whole pin row at once,
# which is what a display cutaway lock does.
# WHY a single plane at x = 0 and not a wedge: the pin row runs along the key axis, so
# the only section that shows all five stacks at once is the plane through their axes.
# A wedge at an angle cut across the row and showed one pin at best.
cut_with_plane(body, 0, 0.0, keep_positive=False)
body.data.materials.append(M_BRASS_CUT)
for f in body.data.polygons:
    if f.normal.y < -0.6 or abs(f.normal.x) < 0.2 and f.normal.z > 0.9:
        pass
# the cut faces read darker: pick faces whose normal points into the removed wedge
for f in body.data.polygons:
    if f.normal.x > 0.55 and f.normal.y < 0.2:
        f.material_index = 1

# shackle: two legs + an arc, in the x-z plane
def build_shackle():
    cu = bpy.data.curves.new('shackle_c', 'CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = 20
    cu.bevel_depth = LEG_R
    cu.bevel_resolution = 5
    cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER')
    sp.bezier_points.add(4)
    top = 0.040
    pts = [(-LEG_X, 0, 0.004), (-LEG_X, 0, top - 0.008),
           (0, 0, top + 0.003), (LEG_X, 0, top - 0.008), (LEG_X, 0, 0.004)]
    for bp, co in zip(sp.bezier_points, pts):
        bp.co = co
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
    ob = bpy.data.objects.new('shackle', cu)
    bpy.context.collection.objects.link(ob)
    cu.materials.append(M_STEEL)
    return ob

shackle = build_shackle()
bpy.context.view_layer.objects.active = shackle
shackle.select_set(True)
bpy.ops.object.convert(target='MESH')     # a curve cannot take a boolean; the notches need one
shackle = bpy.context.object

# notches in the shackle legs where the bolts seat
notches = []
for sx in (-1, 1):
    n = cyl('notch%d' % sx, (sx * LEG_X, 0.0, 0.0175), LEG_R * 1.0, 0.010,
            M_STEEL_DARK, axis='X', verts=24)
    boolean_cut(shackle, n)
    bpy.data.objects.remove(n, do_unlink=True)

# ---------------------------------------------------------------- plug
plug = cyl('plug', (0, -0.001, 0), PLUG_R, PLUG_L, M_BRASS, axis='Y', verts=56, bev=0.0003)
# WHY the plug and pins are sectioned 0.8 mm proud of the body's own cut face: cut on
# exactly the same plane, their flat faces are coplanar with the body's and the render
# shows whichever wins, which is how the first pass lost the entire pin stack.
cut_with_plane(plug, 0, 0.0008, keep_positive=False)     # section the plug
plug.data.materials.append(M_BRASS_CUT)

# keyway slot in the plug face
kw = box('keyway', (0, -0.0112, -0.001), (0.0032, 0.006, 0.0075), M_BRASS_CUT, bev=0.0002)
boolean_cut(plug, kw)
bpy.data.objects.remove(kw, do_unlink=True)

# cam at the rear of the plug
cam = box('cam', (0, PLUG_L / 2 - 0.001, 0), (0.0055, 0.0022, 0.016), M_STEEL, bev=0.0004)
cam.location = (0, PLUG_L / 2 + 0.002, 0)

# ---------------------------------------------------------------- pins
BITTING = (0.0052, 0.0034, 0.0066, 0.0044, 0.0028)
key_pins, driver_pins, springs = [], [], []
for i in range(NPIN):
    y = PIN_Y0 + i * PIN_DY
    h = BITTING[i]
    kp_len = (PLUG_R - h) + PLUG_R
    kp = cyl('keypin%d' % i, (0, y, -PLUG_R + kp_len / 2), PIN_R, kp_len, M_PIN, axis='Z', verts=20, bev=0.0002)
    cut_with_plane(kp, 0, 0.0008, keep_positive=False)
    dp_len = 0.0062
    dp = cyl('drv%d' % i, (0, y, dp_len / 2), PIN_R, dp_len, M_PIN, axis='Z', verts=20, bev=0.0002)
    cut_with_plane(dp, 0, 0.0008, keep_positive=False)
    cu = bpy.data.curves.new('spr%d' % i, 'CURVE')
    cu.dimensions = '3D'
    cu.resolution_u = 5
    cu.bevel_depth = 0.00075
    cu.bevel_resolution = 2
    sp = cu.splines.new('POLY')
    turns, seg = 4, 12
    sp.points.add(turns * seg)
    z0 = dp_len + 0.0004
    pitch = 0.0034 / (turns * seg)
    for k, p in enumerate(sp.points):
        a = 2 * math.pi * k / seg
        p.co = (PIN_R * 0.92 * math.cos(a), y + PIN_R * 0.92 * math.sin(a), z0 + pitch * k, 1.0)
    so = bpy.data.objects.new('spring%d' % i, cu)
    bpy.context.collection.objects.link(so)
    cu.materials.append(M_SPRING)
    key_pins.append(kp)
    driver_pins.append(dp)
    springs.append(so)

# ---------------------------------------------------------------- bolts
bolts = []
for sx in (-1, 1):
    b = cyl('bolt%d' % sx, (sx * (LEG_X - 0.0016), 0.0, 0.0175), 0.0022, 0.0085, M_STEEL_DARK,
            axis='X', verts=20, bev=0.0002)
    bolts.append(b)

# ---------------------------------------------------------------- key
def build_key():
    blade = box('key_blade', (0, -0.028, -0.0012), (0.0030, 0.030, 0.0060), M_KEY, bev=0.0003)
    bow = cyl('key_bow', (0, -0.046, -0.0012), 0.0090, 0.0030, M_KEY, axis='Y', verts=40, bev=0.0004)
    parts = [blade, bow]
    # the cuts: one notch per pin, each at its own depth, cut from the top edge
    for i in range(NPIN):
        y = PIN_Y0 + i * PIN_DY
        d = 0.0012 + BITTING[i] * 0.62
        n = box('cut%d' % i, (0, y, 0.0030 - d / 2 + 0.0004), (0.0040, 0.0042, d), M_KEY, bev=0.0)
        boolean_cut(blade, n)
        bpy.data.objects.remove(n, do_unlink=True)
    return parts

key_parts = build_key()

# ---------------------------------------------------------------- animation
# pins lift by their own bitting height so every break lands on the shear line
LIFT_A, LIFT_B = 0.50, 0.63
for i in range(NPIN):
    h = BITTING[i]
    lag = 0.012 * i
    f0 = B(LIFT_A + lag)
    f1 = B(LIFT_B + lag * 0.5)
    for ob in (key_pins[i], driver_pins[i], springs[i]):
        ob.keyframe_insert('location', frame=f0)
        ob.location.z += h
        ob.keyframe_insert('location', frame=f1)

# key slides in during beat 8
KEY_A, KEY_B = 0.455, 0.525
for ob in key_parts:
    ob.keyframe_insert('location', frame=B(KEY_A))
    ob.location.y += 0.024
    ob.keyframe_insert('location', frame=B(KEY_B))

# plug turns a quarter turn, cam swings with it
TURN_A, TURN_B = 0.735, 0.795
for ob in (plug, cam):
    ob.keyframe_insert('rotation_euler', index=1, frame=B(TURN_A))
    ob.rotation_euler = (0, math.pi / 2, 0)
    ob.keyframe_insert('rotation_euler', index=1, frame=B(TURN_B))

# bolts withdraw inward as the cam turns
for b in bolts:
    sx = -1 if b.location.x < 0 else 1
    b.keyframe_insert('location', frame=B(TURN_A + 0.01))
    b.location.x -= sx * 0.0045
    b.keyframe_insert('location', frame=B(TURN_B))

# shackle springs up
OPEN_A, OPEN_B = 0.815, 0.885
shackle.keyframe_insert('location', frame=B(OPEN_A))
shackle.location.z += 0.020
shackle.keyframe_insert('location', frame=B(OPEN_B))

# ---------------------------------------------------------------- set + light
box('bench', (0, 0, -BODY_Z / 2 - 0.0015), (0.6, 0.6, 0.003), M_BENCH, bev=0.0008)

def area(name, loc, rot, size, energy, color=(1, 1, 1)):
    bpy.ops.object.light_add(type='AREA', location=loc)
    L = bpy.context.object
    L.name = name
    L.data.size = size
    L.data.energy = energy
    L.data.color = color
    L.rotation_euler = rot
    return L

area('key', (0.13, -0.16, 0.16), (math.radians(50), 0, math.radians(40)), 0.20, 70.0)
area('fill', (-0.20, -0.12, 0.05), (math.radians(80), 0, math.radians(-62)), 0.30, 22.0)
area('rim', (0.02, 0.18, 0.12), (math.radians(-62), 0, math.radians(180)), 0.24, 40.0, (1.0, 0.95, 0.88))

world = bpy.data.worlds.new('W')
sc.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.015, 0.017, 0.021, 1)

# ---------------------------------------------------------------- cameras per beat
def make_cam(name, loc, target, lens=85):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    # WHY the near clip is 5 mm: the sheet's macro distances are under 10 cm and the
    # default 0.1 m near clip swallows the entire lock. This cost three black frames.
    cd.clip_start = 0.005
    cd.clip_end = 5.0
    ob = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    bpy.ops.object.empty_add(location=target)
    tg = bpy.context.object
    tg.name = name + '_t'
    c = ob.constraints.new('TRACK_TO')
    c.target = tg
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return ob

CAMS = {
    'b1_wide':   ((0.115, -0.115, 0.062), (0.0, 0.0, 0.012), 70),
    'b6_sect':   ((0.058, -0.018, 0.010), (0.0, -0.004, 0.001), 100),
    'b9_pins':   ((0.050, -0.026, 0.014), (0.0, -0.002, 0.002), 100),
    'b10_turn':  ((0.056, -0.040, 0.020), (0.0, -0.002, 0.002), 90),
    'b12_open':  ((0.110, -0.100, 0.080), (0.0, 0.0, 0.018), 70),
}
for nm, (loc, tgt, lens) in CAMS.items():
    make_cam(nm, loc, tgt, lens)

BEAT_CAM = [(0.00, 'b1_wide'), (0.09, 'b1_wide'), (0.21, 'b1_wide'),
            (0.28, 'b9_pins'), (0.35, 'b6_sect'), (0.44, 'b9_pins'),
            (0.53, 'b9_pins'), (0.62, 'b9_pins'), (0.72, 'b10_turn'),
            (0.81, 'b12_open'), (0.89, 'b12_open')]
for t, nm in BEAT_CAM:
    sc.timeline_markers.new(nm, frame=B(t))
for m in sc.timeline_markers:
    m.camera = bpy.data.objects[m.name]
sc.camera = bpy.data.objects['b1_wide']

# slow push on the wide
c1 = bpy.data.objects['b1_wide']
c1.keyframe_insert('location', frame=1)
c1.location = (0.096, -0.096, 0.054)
c1.keyframe_insert('location', frame=B(0.21))

# ---------------------------------------------------------------- render settings
sc.render.resolution_x = RX
sc.render.resolution_y = RY
sc.render.resolution_percentage = 100
sc.render.engine = 'BLENDER_EEVEE_NEXT'
ee = sc.eevee
ee.taa_render_samples = A.samples
try:
    ee.use_raytracing = True
except Exception:
    pass
try:
    ee.use_shadows = (A.shadow > 0)
    ee.shadow_ray_count = 2
    ee.shadow_step_count = 8
except Exception:
    pass
sc.render.use_motion_blur = True
sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 40
sc.frame_start = A.start
sc.frame_end = A.end
sc.render.filepath = A.out

print('BUILD OK objects=%d' % len(bpy.data.objects))
if A.build_only:
    sys.exit(0)

if A.stills:
    for fr in [int(v) for v in A.stills.split(',')]:
        sc.frame_set(fr)
        sc.render.filepath = A.out + '%04d' % fr
        bpy.ops.render.render(write_still=True)
        print('STILL %d -> %s cam=%s' % (fr, sc.render.filepath, sc.camera.name))
elif A.frame:
    sc.frame_set(A.frame)
    sc.render.filepath = A.out + '%04d' % A.frame
    bpy.ops.render.render(write_still=True)
    print('STILL %d -> %s cam=%s' % (A.frame, sc.render.filepath, sc.camera.name))
else:
    for fr in range(A.start, A.end + 1):
        sc.frame_set(fr)
        sc.render.filepath = A.out + '%04d' % fr
        bpy.ops.render.render(write_still=True)
