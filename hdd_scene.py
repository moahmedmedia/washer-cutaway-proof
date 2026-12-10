"""
Hard drive cutaway - film 2 for Mo Explains. 800 frames at 24 fps, 9 shots, 1080x1920.

Shot table (frames are FINAL, they are cut to the voice; hard cuts, no cross-fades):
  s01   1- 81  sealed exterior, slow push in, nothing open yet
  s02  82-165  HARD CUT to the cutaway interior, camera pushes across platter and arm
  s03 166-249  platter from above, spinning, rim motion visible
  s04 250-333  side-on low angle, the arm over the spinning platter, slider in profile
  s05 334-405  macro on the slider, platter surface sliding underneath
  s06 406-459  extreme macro, the gap with a human hair shaft beside it for scale
  s07 460-550  pull back to the pivot and the voice coil, the arm swinging across
  s08 551-649  the gap closes to nothing, contact, a bright score mark appears
  s09 650-800  rotation slows to a stop, arm lowers, head settles, lid returns

DECLARED COMPROMISES - these are in the spec or ruled on tonight, and they are NOT to be
"corrected" quietly by anyone downstream:

1. PLATTER SPEED. A real 3.5 inch drive turns at 7200 rpm, which is five full turns per frame
   at 24 fps and renders as a featureless disc. The scene turns the platter at 0.55 turn per
   second and the narration carries the real number (L2: "seven thousand two hundred times a
   minute"). Deliberate, declared in the spec.
2. SLIDER FLYING HEIGHT. The real gap is 3 nanometres. Nothing at that scale is visible on a
   1080x1920 frame, so the gap is modelled at 0.30 mm, which is visible, and the narration
   carries the real number (L4: "The gap is three nanometres").
3. HAIR SCALE in s06. A hair is roughly twenty-five thousand times the gap, so both cannot be
   shown to scale in one frame. s06 is a graphic: the hair shaft reads as a large dark cylinder
   beside the slider, and the ratio is spoken, not measured on screen.
4. SHOT TABLE SUM. The spec's nine ranges sum to 799 frames (81+84+84+84+72+54+91+99+150) but
   the film is 800 frames. s09 therefore runs 650-800, one frame longer than the table, and that
   is the only place the table is extended.
5. STATIC CLOSE. Steve's close repair (head of YouTube, relayed by main): the picture is
   completely static from f700 to f800, no camera drift and no object motion, so the closing
   sentence has 100 frames of complete-sentence dwell on screen. This is a declared departure
   from the spec's "continuous slow push or drift in every shot", scoped to 700-800 only.
6. LID RETURN is partial. The lid slides back over the far half of the case and stops, so the
   settled head stays visible on the stopped platter through the close instead of being hidden
   under a closed lid.

Run:
  blender -b -noaudio --python hdd_scene.py -- --stills 1,120,200,300,370,430,500,600,720
  blender -b -noaudio --python hdd_scene.py -- --build-only 1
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
ap.add_argument('--end', type=int, default=800)
ap.add_argument('--out', default='/tmp/h_')
ap.add_argument('--build-only', type=int, default=0)
ap.add_argument('--shadow', type=int, default=2)
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

RX, RY = (int(v) for v in A.res.split('x'))

# WHY this is a constant and not A.end: every animation and every camera is keyed in FILM
# frames. On film 1 a chunk rendered with --start 199 --end 396 re-timed the whole film into
# 198 frames, because the beat map was built from the chunk's end. The film is 800 frames
# whatever range this job renders.
F_END = 800
FPS = 24
PLATTER_TPS = 0.55          # turns per second, declared compromise 1
STATIC_FROM = 700           # Steve's close repair, declared compromise 5


def F(t):
    """seconds to film frame"""
    return max(1, int(round(t * FPS)))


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


def cyl(name, loc, r, depth, material, axis='Z', verts=48, bev=0.0004, sm=True):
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


def boolean_cut(ob, cutter, mat=None):
    if mat is not None:
        cutter.data.materials.clear()
        cutter.data.materials.append(mat)
    m = ob.modifiers.new('cut', 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.object = cutter
    m.solver = 'EXACT'
    if mat is not None:
        m.material_mode = 'TRANSFER'
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier='cut')
    return ob


def cut_with_box(ob, loc, size, rot=(0, 0, 0), mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    c = bpy.context.object
    c.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    boolean_cut(ob, c, mat=mat)
    bpy.data.objects.remove(c, do_unlink=True)
    return ob


def prism(name, p0, p1, w0, w1, thick, z, material, z1=None):
    """A flat tapered plate from p0 to p1 in XY at height z, ending at z1 - the actuator arm."""
    if z1 is None:
        z1 = z
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    d = (p1 - p0)
    d.normalize()
    n = Vector((-d.y, d.x, 0))
    verts = []
    for p, w, zz in ((p0, w0, z), (p1, w1, z1)):
        for s in (-1, 1):
            verts.append((p.x + n.x * s * w / 2, p.y + n.y * s * w / 2, zz - thick / 2))
        for s in (-1, 1):
            verts.append((p.x + n.x * s * w / 2, p.y + n.y * s * w / 2, zz + thick / 2))
    faces = [(0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5), (0, 2, 3, 1), (4, 5, 7, 6)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def parent_to(child, par):
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()
    return child


def _require(cond, msg):
    if not cond:
        raise RuntimeError('GEOMETRY GUARD FAILED: ' + msg)


# ---------------------------------------------------------------- materials
# WHY the platter is a separate, tighter material: it is the one mirror in the film and the
# only surface the narration calls polished. Roughness 0.045 keeps the softbox reflections
# narrow enough to read as a mirror; at 0.12 it went matte grey under a software-GL render.
# WHY 0.14 and not a true mirror: at 0.045 the 95 mm disc reflected one bright panel and the
# dark world around it, so it rendered as a black hole with a white square in it. A slightly
# blurred reflection spreads the panels into a bright disc with a soft falloff, which is what a
# polished platter looks like under a studio softbox and what makes the arm read on top of it.
M_PLATTER = mat('platter', (0.84, 0.85, 0.88), rough=0.30, metal=0.9)
# WHY 0.55 metallic and not 1.0: a fully metallic lid only shows what it reflects, and with a
# dark studio it rendered almost black. Painted steel picks up the key as well as reflecting it.
M_CASE = mat('case', (0.58, 0.60, 0.63), rough=0.34, metal=0.55)
# WHY the cut face is flat and matte: on film 1 a metal cut face took its value from whatever
# it reflected and read as a streaky smear. A flat mid-grey says "deliberately opened" and
# holds still under any camera. Same lesson, same treatment.
M_CUT = mat('case_cut', (0.085, 0.088, 0.095), rough=0.90, metal=0.0)
M_ARM = mat('arm_anodised', (0.40, 0.42, 0.45), rough=0.36, metal=1.0)
M_CHROME = mat('chrome', (0.80, 0.81, 0.83), rough=0.10, metal=1.0)
M_STEEL = mat('steel', (0.66, 0.67, 0.70), rough=0.24, metal=1.0)
M_STEEL_DARK = mat('steel_dark', (0.34, 0.35, 0.37), rough=0.38, metal=1.0)
M_COPPER = mat('copper', (0.72, 0.34, 0.14), rough=0.32, metal=1.0)
M_MAGNET = mat('magnet', (0.10, 0.10, 0.11), rough=0.55, metal=0.6)
M_DARK = mat('slider', (0.030, 0.030, 0.034), rough=0.42, metal=0.25)
M_HAIR = mat('hair', (0.022, 0.014, 0.010), rough=0.60, metal=0.0)
M_BENCH = mat('bench', (0.040, 0.043, 0.050), rough=0.45, metal=0.0)
# WHY the score mark is emissive: it has to read as a bright fresh score in a single frame on
# a mirror surface that is already reflecting the key. A metal strip on a mirror is invisible.
_m = mat('score', (1.0, 0.98, 0.94), rough=0.25, metal=0.0)
_p = _m.node_tree.nodes['Principled BSDF']
if 'Emission Color' in _p.inputs:
    _p.inputs['Emission Color'].default_value = (1.0, 0.96, 0.88, 1.0)
    _p.inputs['Emission Strength'].default_value = 1.25
M_SCORE = _m

sc = bpy.context.scene
for _o in list(bpy.data.objects):
    bpy.data.objects.remove(_o, do_unlink=True)
print('SCENE cleared, objects now', len(bpy.data.objects))
# WHY the resolution is set here: the camera solver measures the frame with
# world_to_camera_view, which reads the scene resolution. Set later, every camera is solved
# against the default 1920x1080 landscape aspect instead of the portrait film.
sc.render.resolution_x = RX
sc.render.resolution_y = RY
print('ASPECT solve uses %dx%d' % (RX, RY))

# ---------------------------------------------------------------- dimensions (metres)
CASE_X, CASE_Y, CASE_Z = 0.1016, 0.1460, 0.0261     # 3.5 inch drive
WALL = 0.0020
FLOOR = 0.0040
PLAT_R = 0.0475                                     # 95 mm platter
PLAT_T = 0.00127
PLAT_TOP = 0.01250
PC = Vector((0.000, 0.0120, 0.0))                   # platter axis, XY
HUB_R = 0.0125                                      # 25 mm clamp ring
PV = Vector((-0.0360, -0.0580, 0.0))                # actuator pivot, front-left corner
ARM_Z = 0.01450
GAP = 0.00030                                       # declared compromise 2

# ---------------------------------------------------------------- case
# The case is built twice: sealed (s01 only) and cut away (s02 onward). Two objects toggled by
# hide_render is cheaper and far more reliable than boolean-cutting and re-filling a live case
# mid-film, and it guarantees s01 has no seam.
def build_case(name, cutaway):
    # WHY flat shading and a 0.8 mm bevel: smooth-shaded with a 1.2 mm bevel the box read as a
    # soft pillow rather than a machined casting, which is not the padlock's grammar at all.
    body = box(name, (0, 0, CASE_Z / 2), (CASE_X, CASE_Y, CASE_Z), M_CASE, bev=0.0008, sm=False)
    cav = box(name + '_cav', (0, 0, (FLOOR + CASE_Z) / 2 + 0.002),
              (CASE_X - 2 * WALL, CASE_Y - 2 * WALL, CASE_Z - FLOOR + 0.004), M_CASE, bev=0.0)
    boolean_cut(body, cav)
    bpy.data.objects.remove(cav, do_unlink=True)
    if cutaway:
        # WHY this cutter: the front-right quadrant of the top and the side is what a display
        # drive has taken off, and it is the only opening that shows the platter rim, the arm
        # and the voice coil in one frame from the s02 camera. Everything above the floor in
        # that quadrant goes.
        cut_with_box(body, (0.030, -0.040, (FLOOR + 0.0005 + CASE_Z + 0.006) / 2),
                     (0.100, 0.090, CASE_Z + 0.006 - FLOOR - 0.0005))
    # the cut faces take their own flat material, the rest stays brushed aluminium
    body.data.materials.append(M_CUT)
    _cut = 0
    for f in body.data.polygons:
        if (abs(f.normal.z) < 0.35 and cutaway and
                (abs(f.center.x + 0.020) < 0.0012 or abs(f.center.y - 0.005) < 0.0012)):
            f.material_index = 1
            _cut += 1
    print('CASECUT %s faces=%d cutfaces=%d' % (name, len(body.data.polygons), _cut))
    return body


case_sealed = build_case('case_sealed', False)
case_open = build_case('case_open', True)
_require(len(case_open.data.polygons) > 8, 'the cutaway case lost its geometry')
_require(len(case_sealed.data.polygons) > 8, 'the sealed case lost its geometry')

# lid, full, for the sealed opening shot
lid_sealed = box('lid_sealed', (0, 0, CASE_Z - 0.0008), (CASE_X, CASE_Y, 0.0016), M_CASE,
                 bev=0.0008, sm=False)
# the lid that returns in s09: it slides in from the far side and stops over the far half,
# leaving the settled head visible (declared compromise 6)
lid_return = box('lid_return', (0, 0.0590, CASE_Z - 0.0008), (CASE_X, 0.0280, 0.0016), M_CASE,
                 bev=0.0008, sm=False)

# gasket ring on the case rim, s01 and the return only
# WHY four strips and not a torus: a 70 mm ring is wider than a 101.6 mm case, so the first pass
# drew an ellipse floating outside the drive. The gasket follows the rim, so it is four strips.
_gi = 0.0045
_gk = [box('gasket_a', (0, CASE_Y / 2 - _gi / 2, CASE_Z - 0.0003),
           (CASE_X - 2 * _gi, _gi, 0.0007), M_DARK, bev=0.0001),
       box('gasket_b', (0, -CASE_Y / 2 + _gi / 2, CASE_Z - 0.0003),
           (CASE_X - 2 * _gi, _gi, 0.0007), M_DARK, bev=0.0001),
       box('gasket_c', (CASE_X / 2 - _gi / 2, 0, CASE_Z - 0.0003),
           (_gi, CASE_Y - 3 * _gi, 0.0007), M_DARK, bev=0.0001),
       box('gasket_d', (-CASE_X / 2 + _gi / 2, 0, CASE_Z - 0.0003),
           (_gi, CASE_Y - 3 * _gi, 0.0007), M_DARK, bev=0.0001)]
gasket = _gk[0]
for _o in _gk[1:]:
    parent_to(_o, gasket)


# ---------------------------------------------------------------- spindle + platter
spin = bpy.ops.object.empty_add(location=(PC.x, PC.y, 0.0))
spindle = bpy.context.object
spindle.name = 'spindle'

motor = cyl('motor', (PC.x, PC.y, 0.0080), 0.0150, 0.0080, M_STEEL, axis='Z', verts=48)
platter = cyl('platter', (PC.x, PC.y, PLAT_TOP - PLAT_T / 2), PLAT_R, PLAT_T, M_PLATTER,
              axis='Z', verts=128, bev=0.0002)
hub = cyl('hub', (PC.x, PC.y, PLAT_TOP + 0.0010), HUB_R, 0.0020, M_CHROME, axis='Z', verts=64)
hubcap = cyl('hubcap', (PC.x, PC.y, PLAT_TOP + 0.0023), 0.0038, 0.0010, M_DARK, axis='Z', verts=32)
# WHY three screws and not a plain clamp ring: a mirror disc turning is featureless, and the
# film has to show rotation in s03 without a fake marker. Three screws on the clamp ring are
# what a real drive has and they read the rotation honestly.
screws = []
for _k in range(3):
    _a = 2 * math.pi * _k / 3 + 0.4
    screws.append(cyl('screw%d' % _k,
                      (PC.x + 0.0090 * math.cos(_a), PC.y + 0.0090 * math.sin(_a), PLAT_TOP + 0.0021),
                      0.0011, 0.0008, M_DARK, axis='Z', verts=16, bev=0.0001))
for _o in [motor, platter, hub, hubcap] + screws:
    parent_to(_o, spindle)

# ---------------------------------------------------------------- actuator
# Head position: on the platter at 30 mm radius, on the near-left side, which is the side the
# s04 low camera and the s05 macro see without the case wall in front of the lens.
# WHY radius 42 mm and not 30: at 30 the head sat well inside the disc, so a macro frame around it
# held nothing but featureless platter and whatever was behind it. At 42 the head is on the outer
# track, 5.5 mm from the rim, so the rim lands in frame behind the head and the shot says "head over
# the edge of a spinning disc" without a caption. It is also the outer track the narration calls
# "a hundred and twenty kilometres an hour".
_hr = 0.0420
_hdir = (PV - Vector((PC.x, PC.y, 0))).normalized()
HEAD = Vector((PC.x, PC.y, 0)) + _hdir * _hr
HEAD.z = PLAT_TOP + GAP

arm = bpy.ops.object.empty_add(location=(PV.x, PV.y, 0.0))
armpivot = bpy.context.object
armpivot.name = 'armpivot'

# WHY the arm stops 9 mm short of the head and a suspension carries the rest: that is what a real
# actuator looks like, and it is also what makes the macro shots readable - with the slider at the
# arm's tip the arm's own end face filled half of every close shot.
# WHY +hdir: HEAD sits at PV - 0.0328*hdir, so moving by +hdir walks back toward the pivot.
# The first version used -hdir and put the arm's tip 9 mm PAST the head, which parked a bright
# 1.6 mm plate between every macro camera and the slider and filled three shots with the arm.
ATIP = Vector((HEAD.x + _hdir.x * 0.0090, HEAD.y + _hdir.y * 0.0090, 0))
_plate = prism('arm_plate', (PV.x, PV.y), (ATIP.x, ATIP.y), 0.0095, 0.0026, 0.0016, ARM_Z, M_ARM)
_boss = cyl('arm_boss', (PV.x, PV.y, ARM_Z), 0.0048, 0.0026, M_STEEL, axis='Z', verts=32)
_tail = prism('arm_tail', (PV.x, PV.y),
              (PV.x - _hdir.x * 0.0165, PV.y - _hdir.y * 0.0165), 0.0080, 0.0070, 0.0016,
              ARM_Z, M_ARM)
for _o in (_plate, _boss, _tail):
    parent_to(_o, armpivot)

# voice coil at the tail, between two magnet plates on a steel yoke
COIL = Vector((PV.x - _hdir.x * 0.0165, PV.y - _hdir.y * 0.0165, ARM_Z))
coil = box('coil', (COIL.x, COIL.y, ARM_Z), (0.0115, 0.0062, 0.0030), M_COPPER, bev=0.0004, sm=True)
parent_to(coil, armpivot)
mag_lo = box('magnet_lo', (COIL.x, COIL.y, ARM_Z - 0.0034), (0.0135, 0.0082, 0.0016), M_MAGNET,
             bev=0.0003)
mag_hi = box('magnet_hi', (COIL.x, COIL.y, ARM_Z + 0.0034), (0.0135, 0.0082, 0.0016), M_MAGNET,
             bev=0.0003)
_yoke = box('yoke', (COIL.x, COIL.y - 0.0044, ARM_Z), (0.0150, 0.0018, 0.0090), M_STEEL, bev=0.0003)

# head suspension + slider. The suspension is a thin steel strip off the arm tip; the slider is
# the dark block at the very end, a hair above the platter.
_sus = prism('suspension', (ATIP.x, ATIP.y),
             (HEAD.x, HEAD.y), 0.0026, 0.00055, 0.00013, ARM_Z - 0.0001,
             M_STEEL_DARK, z1=PLAT_TOP + GAP + 0.00016)
parent_to(_sus, armpivot)
slider = box('slider', (HEAD.x, HEAD.y, PLAT_TOP + GAP + 0.00014), (0.00145, 0.00110, 0.00028),
             M_DARK, bev=0.00004, sm=True)
parent_to(slider, armpivot)

# screws holding the case floor and the arm pivot
for _k, _p in enumerate(((0.040, 0.062), (-0.042, 0.062), (0.040, -0.062))):
    cyl('fscrew%d' % _k, (_p[0], _p[1], FLOOR + 0.0004), 0.0018, 0.0009, M_DARK, axis='Z',
        verts=16, bev=0.0001)

# bench under the drive
box('bench', (0, 0, -0.0006), (0.9, 0.9, 0.0012), M_BENCH, bev=0.0008)

# ---------------------------------------------------------------- s06 hair + s08 score
# The hair shaft: 60 um radius, lying across the platter surface beside the slider. Declared
# compromise 3 - it is a graphic for scale, not a to-scale diagram.
# WHY 0.25 mm and not the 0.12 mm of a real hair: at the modelled 0.30 mm gap a true-scale hair
# is thinner than the gap it is meant to dwarf, which is the opposite of what the shot says.
# The shaft is a graphic, declared in compromise 3.
_ha = math.radians(-18)
_hp = HEAD + Vector((0.00045, -0.00055, 0))
hair = cyl('hair', (_hp.x + math.cos(_ha) * 0.0011, _hp.y + math.sin(_ha) * 0.0011,
                    PLAT_TOP + 0.000125), 0.000125, 0.0030, M_HAIR, axis='X', verts=24, bev=0.0)
hair.rotation_euler = (0, math.pi / 2, _ha)

# the score mark: a bright arc where the slider takes the surface off. It stays in world space
# (a groove does not rotate with the disc) at the contact radius.
_arc = []
for _k in range(25):
    _a = math.radians(-129 + _k * 1.0)
    _arc.append((PC.x + _hr * math.cos(_a), PC.y + _hr * math.sin(_a), PLAT_TOP + 0.00004))
_me = bpy.data.meshes.new('score')
_v = []
for _k in range(len(_arc) - 1):
    for _w in (-0.00022, 0.00022):
        _ang = math.radians(-129 + _k * 1.0) + math.pi / 2
        _v.append((_arc[_k][0] + _w * math.cos(_ang),
                   _arc[_k][1] + _w * math.sin(_ang),
                   _arc[_k][2]))
_f = []
for _k in range(len(_arc) - 2):
    _f.append((_k * 2, _k * 2 + 1, _k * 2 + 3, _k * 2 + 2))
_me.from_pydata(_v, [], _f)
_me.update()
_me.materials.append(M_SCORE)
score = bpy.data.objects.new('score', _me)
bpy.context.collection.objects.link(score)

# ---------------------------------------------------------------- animation
# WHY the platter turns on a linear f-curve: an eased curve makes a 7200 rpm disc look like it
# is hunting for a track. It spins at a constant 0.55 turn per second until the motor is cut in
# s09, then decays to a full stop by f672, before the static close.
T_STOP_A, T_STOP_B = F(27.50), F(28.00)          # 660, 672
_turns_to_stop = (T_STOP_A / FPS) * PLATTER_TPS
spindle.rotation_euler = (0, 0, 0)
spindle.keyframe_insert('rotation_euler', index=2, frame=1)
spindle.rotation_euler = (0, 0, 2 * math.pi * _turns_to_stop)
spindle.keyframe_insert('rotation_euler', index=2, frame=T_STOP_A)
spindle.rotation_euler = (0, 0, 2 * math.pi * (_turns_to_stop + 0.06))
spindle.keyframe_insert('rotation_euler', index=2, frame=T_STOP_B)
for _fc in spindle.animation_data.action.fcurves:
    if _fc.data_path == 'rotation_euler' and _fc.array_index == 2:
        for _kp in _fc.keyframe_points[:2]:
            _kp.interpolation = 'LINEAR'
        _fc.keyframe_points[-1].interpolation = 'BEZIER'
        _fc.keyframe_points[-1].easing = 'EASE_OUT'
        _kp = _fc.keyframe_points[-1]
        _kp.handle_left_type = 'AUTO_CLAMPED'
        _kp.handle_right_type = 'AUTO_CLAMPED'
print('PLATTER turns to stop %.2f (declared %.2f turns/s, real 7200 rpm = 5 turns/frame)'
      % (_turns_to_stop, PLATTER_TPS))

# arm seek: it steps across the platter in s02, drifts in s04, sweeps in s07, and lands on the
# contact radius in s08. Rotation is about the pivot in the XY plane.
SEEK = [(1, -9.0), (82, -9.0), (150, 2.0), (165, 3.0), (250, 3.0), (330, -2.0),
        (460, -2.0), (548, 6.5), (600, 7.5), (649, 7.5), (700, 7.5), (800, 7.5)]
for _f, _deg in SEEK:
    armpivot.rotation_euler = (0, 0, math.radians(_deg))
    armpivot.keyframe_insert('rotation_euler', index=2, frame=_f)

# the gap closes to nothing in s08: the slider drops onto the surface, and the score mark
# appears where it lands. The suspension and slider drop together (they are one assembly).
TOUCH_A, TOUCH_B = 578, 600
for _o in (slider, _sus):
    _o.keyframe_insert('location', frame=TOUCH_A)
    _o.location.z -= GAP + 0.00002
    _o.keyframe_insert('location', frame=TOUCH_B)
    _o.keyframe_insert('location', frame=800)


# s09: the arm lowers and the head settles as the motor stops
for _f, _dz in ((686, 0.0), (699, -0.00025), (800, -0.00025)):
    armpivot.location = (PV.x, PV.y, _dz)
    armpivot.keyframe_insert('location', index=2, frame=_f)

# visibility: sealed opening, cutaway from s02, lid back in s09
def vis(ob, spans):
    """spans: list of (frame, visible) keyframes"""
    for _f, _v in spans:
        ob.hide_render = not _v
        ob.keyframe_insert('hide_render', frame=_f)


vis(case_sealed, [(1, True), (81, True), (82, False)])
vis(lid_sealed, [(1, True), (81, True), (82, False)])
vis(gasket, [(1, True), (81, True), (82, False), (664, True), (800, True)])
vis(case_open, [(1, False), (82, True)])
vis(lid_return, [(1, False), (664, True)])
vis(hair, [(1, False), (405, False), (406, True), (459, True), (460, False)])
vis(score, [(1, False), (597, False), (598, True)])
vis(motor, [(1, True)])

# the lid slides in from the far side and stops over the far half
lid_return.location = (0, 0.0590 + 0.050, CASE_Z - 0.0008)
lid_return.keyframe_insert('location', frame=664)
lid_return.location = (0, 0.0590, CASE_Z - 0.0008)
lid_return.keyframe_insert('location', frame=678)
lid_return.keyframe_insert('location', frame=800)

# ---------------------------------------------------------------- set + light
def area(name, loc, rot, size, energy, color=(1, 1, 1)):
    bpy.ops.object.light_add(type='AREA', location=loc)
    L = bpy.context.object
    L.name = name
    L.data.size = size
    L.data.energy = energy
    L.data.color = color
    if rot is None:
        _d = Vector((0, 0, 0.008)) - Vector(loc)
        L.rotation_euler = _d.to_track_quat('-Z', 'Y').to_euler()
    else:
        L.rotation_euler = rot
    return L


# Same lighting family as the padlock: dark studio, one key from upper left, a soft rim, no
# environment clutter. Distances scaled for an object three times the padlock's size.
area('key', (-0.30, -0.42, 0.36), None, 0.70, 3.4, (1.0, 0.995, 0.99))
area('hot', (-0.14, -0.26, 0.30), None, 0.12, 1.5, (1.0, 0.97, 0.92))
area('rim', (0.10, 0.40, 0.26), None, 0.55, 3.0, (0.78, 0.85, 0.98))
area('fill', (0.36, -0.22, 0.16), None, 0.42, 0.6, (1.0, 0.99, 0.96))
# WHY a light just above the platter: the three macro shots sit under the arm, which shades the
# slider from the key, and they rendered as a dark block on a dark disc. This is the light that
# makes the gap read.
area('macro_fill', (0.020, 0.030, 0.055), None, 0.05, 0.35, (1.0, 0.97, 0.93))

world = bpy.data.worlds.new('W')
sc.world = world
world.use_nodes = True
nt = world.node_tree
for n in list(nt.nodes):
    if n.type != 'OUTPUT_WORLD':
        nt.nodes.remove(n)
out = nt.nodes['World Output']
bg = nt.nodes.new('ShaderNodeBackground')
bg.inputs['Color'].default_value = (0.012, 0.014, 0.019, 1)
bg.inputs['Strength'].default_value = 1.0
nt.links.new(bg.outputs['Background'], out.inputs['Surface'])


def softbox(name, loc, rot, sx, sy, energy, color):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    p = bpy.context.object
    p.name = name
    p.scale = (sx, sy, 1)
    m = bpy.data.materials.new(name + '_m')
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0, 0, 0, 1)
    bsdf.inputs['Emission Color'].default_value = (color[0], color[1], color[2], 1)
    bsdf.inputs['Emission Strength'].default_value = energy
    p.data.materials.append(m)
    p.visible_camera = False
    return p


# WHY the panels are what the platter reflects: a mirror shows its environment and nothing else,
# so the wide soft panel is what makes the disc read as polished rather than flat grey.
softbox('box_big', (0.0, -0.60, 0.34), (math.radians(-58), 0, 0), 0.60, 0.40, 0.55, (1.0, 0.99, 0.97))
softbox('box_hot', (0.24, -0.42, 0.26), (math.radians(-112), 0, math.radians(25)), 0.14, 0.03, 2.2,
        (1.0, 0.96, 0.90))
# WHY a big overhead panel: the platter is a mirror, and a mirror shows its environment and
# nothing else. With only side panels the 95 mm disc reflected the dark world and rendered as a
# black hole in the middle of the film. This panel is what the disc reflects, and the arm then
# reads as a silhouette across a lit surface.
# WHY 2.5 m wide at 0.45 m: the platter is a mirror, and it only reads as a bright disc if the panel
# fills the whole cone the disc reflects into the lens. At 1.1 m it reflected as one bright square
# on a black disc, which reads as a hole rather than a platter.
softbox('box_top', (0.0, 0.02, 0.75), (math.pi, 0, 0), 1.70, 1.70, 0.55, (1.0, 0.99, 0.98))
softbox('box_rim', (-0.24, 0.10, 0.075), (math.radians(96), 0, math.radians(-30)), 0.26, 0.09, 0.35, (1.0, 0.99, 0.97))

# ---------------------------------------------------------------- cameras
def make_cam(name, loc, target, lens=85):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    # WHY a 3 mm near clip: the macro shots are under 40 mm from the slider and the default
    # 0.1 m clip swallows the whole subject. This cost film 1 three black frames.
    cd.clip_start = 0.003
    cd.clip_end = 8.0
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


def _fit_objs(kind):
    if kind == 'case':
        return [case_sealed]
    if kind == 'platter_arm':
        return [platter, _plate]
    if kind == 'platter':
        return [platter]
    if kind == 'arm_platter':
        return [_plate, platter]
    if kind == 'slider':
        return [slider]
    if kind == 'slider_hair':
        return [slider]
    if kind == 'arm_slider':
        return [_plate, slider]
    if kind == 'arm_coil':
        return [_plate, _tail, coil, mag_lo, mag_hi]
    return [case_open]


SHOTS = [
    # name            f0   f1   az   el  lens  fit            want
    # WHY the wide shots sit at 38-42 degrees of elevation and fill 0.9 of the frame: a 3.5 inch
    # drive is a flat slab in a 9:16 frame, and at a shallow angle it leaves the top and bottom
    # thirds empty. Steeper reads the top face, which is where every part that matters lives.
    ('s01_sealed',      1,   81, -30,  42,  50, 'case',         0.90),
    ('s02_interior',   82,  165, -38,  40,  55, 'platter_arm',  0.92),
    ('s03_platter',   166,  249, -12,  74,  55, 'platter',      0.72),
    ('s04_side',      250,  333, 350,   5,  85, 'arm_slider',   0.85),
    # WHY these three sit at 90 degrees to the arm axis and low: the arm tip is directly above the
    # slider, so any camera steeper than about 15 degrees sees the arm plate instead of the gap.
    ('s05_slider',    334,  405, 334,  16, 100, 'slider',       0.19),
    ('s06_macro',     406,  459, 340,   9, 135, 'slider_hair',  0.45),
    ('s07_coil',      460,  550,  60,  45,  85, 'arm_coil',     0.55),
    ('s08_contact',   551,  649, 330,  12, 110, 'slider',       0.28),
    ('s09_settle',    650,  800, -40,  38,  55, 'platter_arm',  0.90),
]

for _nm, _f0, _f1, _az, _el, _lens, _kind, _want in SHOTS:
    _objs = _fit_objs(_kind)
    _cen = Vector((0, 0, 0))
    for _o in _objs:
        _cen += _o.matrix_world.translation
    _cen /= len(_objs)
    if _kind in ('slider', 'slider_hair'):
        _cen = Vector((HEAD.x, HEAD.y, PLAT_TOP + 0.0002))
    _a, _e = math.radians(_az), math.radians(_el)
    _d = 0.22 if _kind == 'case' else 0.12
    _loc = _cen + Vector((math.cos(_a) * math.cos(_e), math.sin(_a) * math.cos(_e),
                          math.sin(_e))) * _d
    make_cam(_nm, tuple(_loc), tuple(_cen), _lens)

from bpy_extras.object_utils import world_to_camera_view as _w2c


def _corners(objs):
    bpy.context.view_layer.update()
    return [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]


def fit_cam(cam, objs, want):
    """Place the camera so the subject fills `want` of the frame, closed form.

    WHY closed form and not an iterative fit: on film 1 the solver was iterative, and here it
    collapsed the macro cameras to 0.1 mm from the slider because world_to_camera_view stops
    behaving once the subject is nearer than the frame's near plane - the reported span stopped
    scaling with distance and the loop walked the camera in until it was inside the object.
    The projection is linear in 1/distance for a subject in front of the lens, so the distance
    can simply be solved once.
    """
    tgt = cam.constraints[0].target
    pts = _corners(objs)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    cen = (lo + hi) / 2
    tgt.location = cen
    dirv = (cam.location - cen).normalized()
    cam.location = cen + dirv * 1.0
    bpy.context.view_layer.update()
    R = cam.matrix_world.to_3x3()
    right = R @ Vector((1, 0, 0))
    up = R @ Vector((0, 1, 0))
    ext_up = max(p.dot(up) for p in pts) - min(p.dot(up) for p in pts)
    ext_r = max(p.dot(right) for p in pts) - min(p.dot(right) for p in pts)
    # sensor_fit AUTO puts the 36 mm sensor on the longer pixel axis, which is the height here
    tan_h = 18.0 / cam.data.lens
    aspect = float(RX) / float(RY)
    d = max(ext_up, ext_r / aspect) / (2.0 * want * tan_h)
    cam.location = cen + dirv * d
    bpy.context.view_layer.update()
    return d


for _nm, _f0, _f1, _az, _el, _lens, _kind, _want in SHOTS:
    # WHY the frame is set first: the arm swings 9 degrees between shots, which moves the slider
    # 5 mm. A macro camera solved against the arm's build-time pose framed the arm's tail instead
    # of the head, because at a 35 mm lens distance 5 mm is the whole frame.
    sc.frame_set(_f0)
    _objs = _fit_objs(_kind)
    _d = fit_cam(bpy.data.objects[_nm], _objs, _want)
    _cl = bpy.data.objects[_nm].matrix_world.translation
    if _kind in ('slider', 'slider_hair'):
        _in = abs(_cl.x) < CASE_X / 2 - WALL and abs(_cl.y) < CASE_Y / 2 - WALL and _cl.z > PLAT_TOP + 0.001
        print('CAMGUARD %s inside=%s loc=%s' % (_nm, _in, tuple(round(v, 4) for v in _cl)))
        _require(_in, 'macro camera for %s is outside the case or below the platter' % _nm)
    print('CAMFIT %s dist=%.5f want=%.2f' % (_nm, _d, _want))

for _nm, _f0, _f1, _az, _el, _lens, _kind, _want in SHOTS:
    sc.timeline_markers.new(_nm, frame=_f0)
for m in sc.timeline_markers:
    m.camera = bpy.data.objects[m.name]
sc.camera = bpy.data.objects['s01_sealed']

# Every shot drifts or pushes - except s09, which is locked from f700 for the static close.
# WHY the push is keyed on the shot's own frames and not on a beat fraction: film 1's opening
# push was keyed at B(1), which was frame 789, and the whole shot sat frozen at its pushed-in
# position.
for _nm, _f0, _f1, _az, _el, _lens, _kind, _want in SHOTS:
    _c = bpy.data.objects[_nm]
    _t = _c.constraints[0].target
    _v = _c.location - _t.location
    _push_end = STATIC_FROM if _nm == 's09_settle' else _f1
    _k = 0.90 if _nm == 's09_settle' else 0.93
    _c.keyframe_insert('location', frame=_f0)
    _c.location = _t.location + _v * _k
    _c.keyframe_insert('location', frame=_push_end)
    if _nm == 's09_settle':
        _c.keyframe_insert('location', frame=800)

# the bench must not fill the lens on the low shots
_bench = bpy.data.objects['bench']
_bench.hide_render = False
for _nm, _f0, _f1, _az, _el, _lens, _kind, _want in SHOTS:
    _bench.hide_render = _el < 0
    _bench.keyframe_insert('hide_render', frame=_f0)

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
# WHY 0.25 and not the 0.5 default: the platter turns 8.25 degrees per frame at the declared
# speed, and a half-frame shutter smeared a mirror disc into an unreadable grey mass in the
# macro shots. A quarter shutter keeps the rim reading as motion and the surface readable.
sc.render.motion_blur_shutter = 0.25
sc.view_settings.view_transform = 'AgX'
sc.view_settings.exposure = 0.30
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
sc.render.fps = FPS

# --- shot probe: name the object the lens is actually pointed at (cheap, no render) ---
import os as _os2
if _os2.environ.get('HDD_PROBE'):
    for _nm, _f0, _f1, _az, _el, _lens, _kind, _want in SHOTS:
        sc.frame_set(_f0)
        _c = bpy.data.objects[_nm]
        sc.camera = _c
        bpy.context.view_layer.update()
        _dg = bpy.context.evaluated_depsgraph_get()
        _o = _c.matrix_world.translation
        _d = (_c.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        _hit, _loc, _n, _i, _ob, _m = sc.ray_cast(_dg, _o, _d)
        _hid = _ob.hide_render if _hit else None
        print('PROBE %s hit=%s hidden=%s dist=%.4f' % (
            _nm, _ob.name if _hit else None, _hid, (_loc - _o).length if _hit else -1))
    sc.camera = bpy.data.objects['s01_sealed']

if _os2.environ.get('HDD_GRID'):
    _nm = _os2.environ['HDD_GRID']
    _f0 = dict((s[0], s[1]) for s in SHOTS)[_nm]
    sc.frame_set(_f0)
    _c = bpy.data.objects[_nm]
    sc.camera = _c
    bpy.context.view_layer.update()
    _dg = bpy.context.evaluated_depsgraph_get()
    _fr = _c.data.view_frame(scene=sc)
    _tr, _br, _bl, _tl = _fr
    for _iy in (0.1, 0.3, 0.5, 0.7, 0.9):
        _row = []
        for _ix in (0.1, 0.3, 0.5, 0.7, 0.9):
            _top = _tl.lerp(_tr, _ix)
            _bot = _bl.lerp(_br, _ix)
            _p = _c.matrix_world @ _top.lerp(_bot, _iy)
            _d = (_p - _c.matrix_world.translation).normalized()
            _h, _l, _n, _i, _ob, _m = sc.ray_cast(_dg, _c.matrix_world.translation, _d)
            _row.append(('%s@%.0f' % (_ob.name[:10], (_l - _c.matrix_world.translation).length * 1000)) if _h else 'none')
        print('GRID %s y=%.1f %s' % (_nm, _iy, ' | '.join(_row)))

if _os2.environ.get('HDD_CAMDBG'):
    for _nm in ('s05_slider', 's06_macro', 's08_contact'):
        _f0 = dict((s[0], s[1]) for s in SHOTS)[_nm]
        sc.frame_set(_f0)
        _c = bpy.data.objects[_nm]
        print('CAMDBG %s f=%d cam=%s tgt=%s slider=%s armrot=%.2f' % (
            _nm, _f0,
            tuple(round(v, 4) for v in _c.matrix_world.translation),
            tuple(round(v, 4) for v in _c.constraints[0].target.location),
            tuple(round(v, 4) for v in slider.matrix_world.translation),
            math.degrees(armpivot.rotation_euler.z)))

print('MARKERS ' + ' '.join('%s=%d' % (m.name, m.frame) for m in sorted(sc.timeline_markers, key=lambda m: m.frame)))
print('BUILD OK objects=%d cameras=%d' % (len(bpy.data.objects),
      len([o for o in bpy.data.objects if o.type == 'CAMERA'])))
_require(len(bpy.data.objects) > 20, 'scene built with too few objects to be the drive')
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
