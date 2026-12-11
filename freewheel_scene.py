# Freewheel cutaway - one fixed camera, one cut, mechanism inside.
# WHY 18 teeth and not the 40 of a real freehub: the pawl engages over 360/N degrees, so at 40
# teeth that is 9 degrees, which is under 2 pixels of pawl travel at 720 wide and reads as nothing.
# 18 teeth is a real freehub number and gives 20 degrees per tooth, and the pawl swing is
# exaggerated on top of that. The number in the script must be checked against a named product.
import bpy, bmesh, math, sys, argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument('--res', default='720x1280')
ap.add_argument('--samples', type=int, default=12)
ap.add_argument('--start', type=int, default=1)
ap.add_argument('--end', type=int, default=720)
ap.add_argument('--stills', default='')
ap.add_argument('--frame', type=int, default=0)
ap.add_argument('--out', default='/tmp/fw_')
ap.add_argument('--build-only', type=int, default=0)
ap.add_argument('--shadow', type=int, default=2)
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
F_END = 720
TEETH = 18
R_TIP, R_ROOT = 0.0262, 0.0198      # ratchet ring: tooth tips and roots
HUB_R, HUB_H = 0.0320, 0.0420
Y0, Y1 = -HUB_H / 2, HUB_H / 2

sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, F_END
sc.render.fps = 24
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)

def mat(name, color, rough=0.4, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    return m

M_STEEL = mat('steel', (0.30, 0.32, 0.36), rough=0.34, metal=0.9)
M_DARK = mat('dark', (0.10, 0.11, 0.13), rough=0.45, metal=0.8)
M_BRASS = mat('brass', (0.62, 0.47, 0.20), rough=0.28, metal=1.0)
M_SPRING = mat('spring', (0.30, 0.32, 0.36), rough=0.30, metal=1.0)
M_BG = mat('bg', (0.045, 0.048, 0.055), rough=0.7)

def link(o):
    bpy.context.collection.objects.link(o)
    return o

def finish(o, bev=0.0004, seg=2, smooth=True):
    if bev:
        m = o.modifiers.new('bev', 'BEVEL'); m.width = bev; m.segments = seg
        m.limit_method = 'ANGLE'; m.angle_limit = math.radians(30); m.harden_normals = True
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    return o

def cyl(name, loc, r, depth, material, axis='Y', verts=64, bev=0.0004):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=loc)
    o = bpy.context.object; o.name = name
    if axis == 'Y':
        o.rotation_euler = (math.pi / 2, 0, 0)
    o.data.materials.append(material)
    return finish(o, bev)

def box(name, loc, size, material, bev=0.0003):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return finish(o, bev)

# ---------------------------------------------------------------- ratchet ring + shell (cut open)
# WHY the opening is generated rather than boolean-cut: a boolean on a thin annulus gives ragged
# walls and an "applied modifier was not first" warning, and the cut faces are what the camera
# looks at. Building the ring over an arc and capping the two ends gives a clean machined cut.
OPEN = math.radians(72.0)                # half-width of the opening that faces the camera
A0, A1 = -OPEN, OPEN                     # the gap; the metal runs from A1 round to A0 + 2pi
GAP = 2 * OPEN

def arc_ring(name, r_out, r_in, teeth, seg_per_tooth=4):
    """Ratchet ring: r_out at the tips, r_in at the roots, over everything except the gap."""
    verts, faces = [], []
    n = teeth * seg_per_tooth
    span = 2 * math.pi - GAP
    for i in range(n + 1):
        a = A1 + span * i / n
        ph = i % seg_per_tooth
        r = r_out if ph in (0, 1) else r_in
        verts.append((r * math.cos(a), Y0, r * math.sin(a)))
        verts.append((r * math.cos(a), Y1, r * math.sin(a)))
    for i in range(n):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    o = link(bpy.data.objects.new(name, bpy.data.meshes.new(name)))
    o.data.from_pydata(verts, [], faces); o.data.validate()
    o.data.materials.append(M_STEEL)
    s = o.modifiers.new('solid', 'SOLIDIFY'); s.thickness = 0.0032; s.offset = 1
    for p in o.data.polygons:
        p.use_smooth = False
    return o

def shell_body(name, r_out, r_in):
    """The hub wall as a thick arc with capped ends, so the cut faces read as machined metal."""
    verts, faces = [], []
    n = 96
    span = 2 * math.pi - GAP
    for i in range(n + 1):
        a = A1 + span * i / n
        for r in (r_out, r_in):
            verts.append((r * math.cos(a), Y0, r * math.sin(a)))
            verts.append((r * math.cos(a), Y1, r * math.sin(a)))
    # verts per station: [out,Y0],[out,Y1],[in,Y0],[in,Y1]
    for i in range(n):
        b = 4 * i
        faces.append((b, b + 4, b + 6, b + 2))          # outer wall
        faces.append((b + 1, b + 3, b + 7, b + 5))      # inner wall
        faces.append((b, b + 1, b + 5, b + 4))          # front face (Y0)
        faces.append((b + 2, b + 6, b + 7, b + 3))      # back face (Y1)
    o = link(bpy.data.objects.new(name, bpy.data.meshes.new(name)))
    o.data.from_pydata(verts, [], faces); o.data.validate()
    o.data.materials.append(M_STEEL)
    return finish(o, 0.0006)

ring = arc_ring('ratchet_ring', R_TIP, R_ROOT, TEETH)
shell = shell_body('hub_shell', HUB_R, R_TIP + 0.0004)

# ---------------------------------------------------------------- driver + pawls
driver = cyl('driver', (0, 0.004, 0), 0.0125, 0.030, M_DARK, axis='Y', verts=64)
cap = cyl('driver_cap', (0, Y1 - 0.004, 0), 0.0105, 0.008, M_BRASS, axis='Y', verts=48)

PAWLS = 2
pawl_objs, spring_objs, PAWL_ANG = [], [], []
for i in range(PAWLS):
    # WHY the pawls sit at +50 and -130 degrees: that is just outside the opening, so the camera
    # looks along the cut edge and sees the pawl against the teeth instead of the driver's flank.
    ang = math.radians(90.0) + i * math.pi
    px, pz = 0.0145 * math.cos(ang), 0.0145 * math.sin(ang)
    # pawl: a small lever pivoting on a pin, tip reaching out to the ring
    piv = link(bpy.data.objects.new('pawl_pin%d' % i, None)); piv.location = (px, 0.002, pz)
    body = box('pawl%d' % i, (0, 0, 0), (0.0110, 0.0075, 0.0032), M_BRASS)
    body.location = (0.0042, 0, 0)
    body.parent = piv
    tip = box('pawl_tip%d' % i, (0, 0, 0), (0.0022, 0.0060, 0.0026), M_BRASS)
    tip.location = (0.0098, 0, 0.0004)
    tip.parent = piv
    # WHY one curved wire and not a coil: at this size a coil either vanishes or becomes a blob.
    # A single bent wire reads as a spring and costs nothing to draw.
    cu = bpy.data.curves.new('spring%d' % i, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = 0.00055; cu.bevel_resolution = 2
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(2)
    pts = [(-0.0015, 0.0035, -0.0055), (0.0035, 0.0035, -0.0042), (0.0075, 0.0035, -0.0012)]
    for bp, co in zip(sp.bezier_points, pts):
        bp.co = co; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    so = link(bpy.data.objects.new('spring%d' % i, cu)); so.parent = piv
    cu.materials.append(M_SPRING)
    # WHY the pivot carries the pawl's own angle: the body is modelled along +X, so without this
    # rotation every pawl points along world +X instead of out at the ring, and none of them reach
    # the teeth. Rotating about Y by -ang aims the body radially outward.
    piv.rotation_euler = (0, -ang, 0)
    pawl_objs.append(piv); spring_objs.append(so)
    PAWL_ANG.append(ang)

# ---------------------------------------------------------------- motion
# WHY the click is exaggerated: a real pawl engages over 20 degrees at this tooth count, and the
# visible travel of the tip at 720 wide is a couple of pixels. The swing here is 26 degrees with a
# snap, which is the smallest motion that reads on a phone.
TURNS = 1.0
v = 2 * math.pi * TURNS / (F_END - 1)
for f in range(1, F_END + 1, 2):
    driver.rotation_euler = (0, -v * (f - 1), 0)
    driver.keyframe_insert('rotation_euler', index=1, frame=f)
    cap.rotation_euler = (0, -v * (f - 1), 0)
    cap.keyframe_insert('rotation_euler', index=1, frame=f)
    for i, piv in enumerate(pawl_objs):
        base = -PAWL_ANG[i]
        phase = (f - 1) / (F_END - 1)
        # one ratchet cycle per tooth, and the two pawls are half a tooth apart
        cyc = (phase * TEETH * TURNS + i * 0.5) % 1.0
        # WHY the swing is 32 degrees and shaped as a sawtooth: the claw only clears a tooth if its
        # tip travels further along the ring than one tooth pitch. At 18 teeth and a 0.024 m tip
        # radius that pitch is 8.4 mm, and the real engagement angle moved the tip 4.4 mm - it could
        # not get over a tooth at all, which is why the engagement never read from any camera and
        # five framings in a row looked wrong. 32 degrees moves the tip about 12 mm - one and a half
        # teeth' worth - so it rides up over a tooth and snaps down into the next one. Ride up over
        # rest for the remainder.
        if cyc < 0.62:
            swing = math.radians(32.0) * (cyc / 0.62)
        elif cyc < 0.78:
            swing = math.radians(32.0) * (1.0 - (cyc - 0.62) / 0.16)
        else:
            swing = 0.0
        piv.rotation_euler = (0, base - swing, 0)
        piv.keyframe_insert('rotation_euler', index=1, frame=f)

# ---------------------------------------------------------------- set + light
bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0.02, -0.075))
floor = bpy.context.object; floor.name = 'floor'
floor.data.materials.append(M_BG)

def area(name, loc, target, size, energy, color=(1, 1, 1)):
    bpy.ops.object.light_add(type='AREA', location=loc)
    L = bpy.context.object; L.name = name
    L.data.size = size; L.data.energy = energy; L.data.color = color
    d = Vector(target) - Vector(loc)
    L.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return L

area('key', (0.55, -0.55, 0.55), (0, 0, 0), 0.7, 90, (1.0, 0.97, 0.92))
area('rim', (-0.5, 0.55, 0.35), (0, 0, 0), 0.8, 70, (0.80, 0.88, 1.0))
area('fill', (0.25, -0.30, -0.35), (0, 0, 0), 0.9, 40, (0.9, 0.95, 1.0))

# WHY lights inside the hub: the cut hub is a closed metal box, and every light in the set is
# outside it, so without these the cavity renders black. At these distances the falloff is brutal -
# a point light 10 mm from the pawl needs hundredths of a watt, not watts.
for loc, en in [((0.012, -0.012, 0.014), 0.040), ((-0.012, 0.006, -0.004), 0.020), ((0.000, -0.014, 0.027), 0.030)]:
    bpy.ops.object.light_add(type='POINT', location=loc)
    _L = bpy.context.object
    _L.name = 'inner_light'
    _L.data.energy = en
    _L.data.shadow_soft_size = 0.004
    _L.data.use_shadow = False

wd = bpy.data.worlds.new('W'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs['Color'].default_value = (0.03, 0.033, 0.04, 1)
wd.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6

# ---------------------------------------------------------------- camera (one, fixed)
# WHY clip_start 1 mm: the camera sits inside the cut hub, centimetres from the pawl, and
# Blender's default near plane of 100 mm clips everything in front of it to black.
cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 50; cam_d.clip_start = 0.001; cam_d.clip_end = 5.0
cam = link(bpy.data.objects.new('cam', cam_d))
cam.location = (0.014, -0.026, 0.014)
tgt = link(bpy.data.objects.new('cam_tgt', None)); tgt.location = (0.000, 0.000, 0.0225)
c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
sc.camera = cam
cam_d.dof.use_dof = True
cam_d.dof.focus_object = tgt
cam_d.dof.aperture_fstop = 16.0

# ---------------------------------------------------------------- render settings
sc.render.resolution_x, sc.render.resolution_y = [int(x) for x in A.res.split('x')]
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.film_transparent = False
try:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
except Exception:
    sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = A.samples
try:
    sc.eevee.use_raytracing = True
except Exception:
    pass
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'

if A.build_only:
    print('BUILD OK objects=%d teeth=%d' % (len(bpy.data.objects), TEETH)); sys.exit(0)
if A.stills:
    for fr in [int(x) for x in A.stills.split(',')]:
        sc.frame_set(fr); sc.render.filepath = A.out + '%04d' % fr
        bpy.ops.render.render(write_still=True); print('STILL %d' % fr)
elif A.frame:
    sc.frame_set(A.frame); sc.render.filepath = A.out + '%04d' % A.frame
    bpy.ops.render.render(write_still=True); print('STILL %d' % A.frame)
else:
    sc.render.filepath = A.out + '####'
    bpy.ops.render.render(animation=True)
