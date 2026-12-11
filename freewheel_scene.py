# Cut It Open - film 3: freewheel. Macro cutaway, nine shots of one cut.
# Real sawtooth: a steep seat face the claw presses, and a ramp it rides over.
# Geometry is built so the claw tip seats on R_TIP with a 0.2 mm bite: contact is real, not implied.
import bpy, math, sys, argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument('--res', default='720x1280')
ap.add_argument('--samples', type=int, default=12)
ap.add_argument('--start', type=int, default=1)
ap.add_argument('--end', type=int, default=720)
ap.add_argument('--stills', default='')
ap.add_argument('--build-only', type=int, default=0)
ap.add_argument('--out', default='/tmp/mf_')
ap.add_argument('--shadow', type=int, default=2)
ap.add_argument('--proxy', type=int, default=0)   # motion-measurement pass: no DOF, no raytracing   # accepted for the existing workflow; EEVEE Next has no switch for it
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
F_END = 720
NTOOTH = 18                      # tooth count of the full ring the arc is cut from (in the model, never on screen)
PITCH = 2 * math.pi / NTOOTH
R_IN, TOOTH_H = 0.0680, 0.0080
R_TIP = R_IN - TOOTH_H
R_OUT = 0.0880
DEPTH = 0.0090
SEAT_FRAC = 0.12
ARC_TEETH = 8
A0 = -PITCH
PIV_R = 0.0300
CLAW_LEN = R_TIP - PIV_R + 0.0002

sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, F_END
sc.render.fps = 24
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)

def mat(name, color, rough=0.35, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m

M_STEEL = mat('steel', (0.20, 0.22, 0.26), rough=0.36, metal=0.9)
M_BRASS = mat('brass', (0.78, 0.58, 0.24), rough=0.24, metal=1.0)
M_DARK = mat('dark', (0.09, 0.10, 0.12), rough=0.45, metal=0.8)
M_SPRING = mat('spring', (0.80, 0.80, 0.84), rough=0.22, metal=1.0)

def link(o):
    bpy.context.collection.objects.link(o); return o

def finish(o, bev=0.0004, seg=2):
    m = o.modifiers.new('bev', 'BEVEL'); m.width = bev; m.segments = seg
    m.limit_method = 'ANGLE'; m.angle_limit = math.radians(30); m.harden_normals = True
    for p in o.data.polygons:
        p.use_smooth = True
    return o

def box(name, loc, size, material, bev=0.0004):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name
    o.scale = (size[0], size[1], size[2])   # cube of size 1 spans 1 unit, so scale == span
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return finish(o, bev)

# ---------------------------------------------------------------- ratchet arc, sawtooth inner wall
prof, STEPS = [], 24
for t in range(ARC_TEETH + 1):
    a = A0 + t * PITCH
    prof.append((a, R_TIP))
    for s in range(1, STEPS + 1):
        u = s / STEPS
        r = R_TIP if u <= SEAT_FRAC else R_TIP + (R_IN - R_TIP) * (u - SEAT_FRAC) / (1.0 - SEAT_FRAC)
        prof.append((a + u * PITCH, r))
verts, faces = [], []
for a, r in prof:
    cx, cz = math.cos(a), math.sin(a)
    verts += [(r * cx, -DEPTH / 2, r * cz), (r * cx, DEPTH / 2, r * cz),
              (R_OUT * cx, -DEPTH / 2, R_OUT * cz), (R_OUT * cx, DEPTH / 2, R_OUT * cz)]
for i in range(len(prof) - 1):
    b, c = 4 * i, 4 * (i + 1)
    faces += [(b, c, c + 2, b + 2), (b + 1, b + 3, c + 3, c + 1), (b, b + 1, c + 1, c), (b + 2, c + 2, c + 3, b + 3)]
for i in (0, len(prof) - 1):
    b = 4 * i
    faces.append((b, b + 2, b + 3, b + 1))
ring = link(bpy.data.objects.new('ring', bpy.data.meshes.new('ring')))
ring.data.from_pydata(verts, [], faces); ring.data.validate()
ring.data.materials.append(M_STEEL)
for p in ring.data.polygons:
    p.use_smooth = False

# ---------------------------------------------------------------- claw, spring, mount
piv = link(bpy.data.objects.new('claw_pivot', None)); piv.location = (PIV_R, 0.0, 0.0)
body = box('claw', (CLAW_LEN / 2, 0, 0), (CLAW_LEN, 0.0080, 0.0090), M_BRASS); body.parent = piv
tip = box('claw_tip', (CLAW_LEN - 0.0015, 0, 0), (0.0030, 0.0080, 0.0070), M_BRASS); tip.parent = piv
pin = box('claw_pin', (0, 0, 0), (0.0070, 0.0110, 0.0070), M_DARK); pin.parent = piv
cu = bpy.data.curves.new('spring', 'CURVE'); cu.dimensions = '3D'
cu.bevel_depth = 0.0009; cu.bevel_resolution = 3
sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
for bp, co in zip(sp.bezier_points, [(-0.005, 0.0, -0.008), (0.008, 0.0, -0.012), (0.020, 0.0, -0.005)]):
    bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'
so = link(bpy.data.objects.new('spring', cu)); so.parent = piv
cu.materials.append(M_SPRING)

# ---------------------------------------------------------------- claw timeline
# Beat 1 the catch: claw snaps into a seat at frame 266 (line 4 starts 11.081 s).
# Beat 2 the slip: claw starts riding the ramp at frame 379 (line 5 starts 15.794 s).
def s_of(f):
    """Claw lag behind the ring, in pitches. 0 = seated and gripping."""
    if f <= 200:                                   # quick clicks while the claw is introduced
        p = (f - 1) % 45
        if p < 20: return p / 20.0
        if p < 25: return 1.0 - (p - 20) / 5.0
        return 0.0
    if f <= 260:                                   # wind up to the catch
        return (f - 200) / 60.0
    if f <= 266:                                   # snap into the seat - the catch
        return 1.0 - (f - 260) / 6.0
    if f <= 372:                                   # gripping: pressed on the seat
        return 0.0
    if f <= 379:
        return 0.0
    if f <= 434:                                   # the slip: rides up and over
        return (f - 379) / 55.0
    if f <= 440:                                   # snaps into the next seat
        return 1.0 - (f - 434) / 6.0
    p = (f - 440) % 45
    if p < 20: return p / 20.0
    if p < 25: return 1.0 - (p - 20) / 5.0
    return 0.0

for f in range(1, F_END + 1):
    s = s_of(f)
    if 266 < f < 372:                              # under load: two slow presses, never dead still
        s = -0.030 * (0.5 - 0.5 * math.cos((f - 266) / 53.0 * 2 * math.pi))
    piv.rotation_euler = (0, -PITCH * s, 0)
    piv.keyframe_insert('rotation_euler', index=1, frame=f)
# The ring creeps a fraction of one pitch, in the direction that presses the claw into its seat.
# WHY not a full turn: the seat face must still be under the claw at frame 266 and at frame 379,
# otherwise the catch and the slip land on a ramp and the two beats look identical.
for f in range(1, F_END + 1, 6):
    ring.rotation_euler = (0, -PITCH * 0.30 * (f - 1) / (F_END - 1), 0)
    ring.keyframe_insert('rotation_euler', index=1, frame=f)

# ---------------------------------------------------------------- set + light
bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0.05, -0.14))
floor = bpy.context.object; floor.name = 'floor'
floor.data.materials.append(mat('bg', (0.030, 0.032, 0.038), rough=0.8))

def area(name, loc, target, size, energy, color=(1, 1, 1)):
    bpy.ops.object.light_add(type='AREA', location=loc)
    L = bpy.context.object; L.name = name
    L.data.size = size; L.data.energy = energy; L.data.color = color
    L.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return L

area('key', (0.14, -0.20, 0.20), (0.062, 0, 0), 0.26, 3.2, (1.0, 0.96, 0.90))
area('rim', (-0.16, 0.14, 0.10), (0.062, 0, 0), 0.26, 2.2, (0.78, 0.86, 1.0))
area('fill', (0.02, -0.09, -0.13), (0.062, 0, 0), 0.30, 1.1, (0.88, 0.93, 1.0))
wd = bpy.data.worlds.new('W'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs['Color'].default_value = (0.028, 0.030, 0.036, 1)
wd.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.5

# ---------------------------------------------------------------- nine shots, one cutaway
# (start, end, cam start, cam end, target, lens). First cut by frame 72; every shot moves.
SHOTS = [
    (1,   65,  (0.048, -0.235, -0.020), (0.048, -0.225, 0.030), (0.062, 0.0, 0.008), 60.0),
    (66,  130, (0.032, -0.132, 0.048), (0.032, -0.126, 0.096), (0.062, 0.0, 0.004), 70.0),
    (131, 195, (0.040, -0.128, -0.088), (0.040, -0.122, -0.036), (0.062, 0.0, 0.002), 70.0),
    (196, 260, (0.058, -0.177, -0.026), (0.058, -0.170, 0.024), (0.058, 0.0, 0.004), 85.0),
    (261, 325, (0.058, -0.177, -0.022), (0.058, -0.168, 0.028), (0.060, 0.0, 0.004), 85.0),
    (326, 390, (0.044, -0.142, -0.012), (0.044, -0.134, 0.038), (0.064, 0.0, 0.006), 85.0),
    (391, 455, (0.050, -0.150, -0.016), (0.050, -0.140, 0.034), (0.064, 0.0, 0.008), 80.0),
    (456, 520, (0.024, -0.105, -0.038), (0.024, -0.098, 0.006), (0.038, 0.0, -0.006), 90.0),
    (521, 585, (0.008, -0.152, -0.024), (0.008, -0.142, 0.026), (0.062, 0.0, 0.004), 75.0),
    (586, 650, (0.078, -0.145, -0.046), (0.078, -0.136, 0.002), (0.062, 0.0, 0.008), 85.0),
    (651, 720, (0.046, -0.255, -0.024), (0.046, -0.236, 0.028), (0.062, 0.0, 0.006), 60.0),
]
cam_d = bpy.data.cameras.new('cam'); cam_d.clip_start = 0.001; cam_d.clip_end = 5.0
cam = link(bpy.data.objects.new('cam', cam_d))
tgt = link(bpy.data.objects.new('cam_tgt', None))
c = cam.constraints.new('TRACK_TO'); c.target = tgt
c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
sc.camera = cam
cam_d.dof.use_dof = True
cam_d.dof.focus_object = tgt
cam_d.dof.aperture_fstop = 6.3
if A.proxy:
    cam_d.dof.use_dof = False
for (s0, s1, p0, p1, tg, lens) in SHOTS:
    for fr, pos in ((s0, p0), (s1, p1)):
        cam.location = pos
        cam.keyframe_insert('location', frame=fr)
        tgt.location = tg
        tgt.keyframe_insert('location', frame=fr)
        cam_d.lens = lens
        cam_d.keyframe_insert('lens', frame=fr)
for ob in (cam, tgt, cam_d):
    ad = ob.animation_data
    if not ad or not ad.action:
        continue
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'

sc.render.resolution_x, sc.render.resolution_y = [int(x) for x in A.res.split('x')]
sc.render.image_settings.file_format = 'PNG'
sc.render.film_transparent = False
try:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
except Exception:
    sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = A.samples
if A.proxy:
    try:
        sc.eevee.use_raytracing = False
    except Exception:
        pass
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'

print('GEOM pitch_mm=%.2f tooth_mm=%.2f R_TIP=%.4f claw_tip_r=%.4f bite_mm=%.2f shots=%d'
      % (PITCH * R_TIP * 1000, TOOTH_H * 1000, R_TIP, PIV_R + CLAW_LEN, (PIV_R + CLAW_LEN - R_TIP) * 1000, len(SHOTS)))
if A.build_only:
    print('BUILD OK objects=%d' % len(bpy.data.objects)); sys.exit(0)
if A.stills:
    for fr in [int(x) for x in A.stills.split(',')]:
        sc.frame_set(fr); sc.render.filepath = A.out + '%04d' % fr
        bpy.ops.render.render(write_still=True); print('STILL %d' % fr)
else:
    # WHY the range comes from --start/--end: the workflow renders the film in eight chunks in
    # parallel, and every chunk must render only its own frames or the encode sees duplicates.
    sc.frame_start, sc.frame_end = A.start, A.end
    sc.render.filepath = A.out + '####'
    print('RANGE %d-%d' % (sc.frame_start, sc.frame_end))
    bpy.ops.render.render(animation=True)
