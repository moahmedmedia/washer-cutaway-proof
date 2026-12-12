# Cut It Open - film 4: the zipper. Macro cutaway, ten shots of one joint.
#
# The mechanism, in geometry: every tooth carries a HOOK (a lip at its far end) and a CAVITY
# (a notch cut into its side). The slider's wedge drives each hook into the cavity of the tooth
# beside it. When the tapes are pulled apart the hooks sit deeper in their cavities, so pulling
# cannot separate them; only the wedge, travelling back, splits them.
#
# WHY the numbers are what they are: the two rows interleave in X at half a pitch, and a tooth's
# hook lands in the neighbour's cavity at the exact Z band that the neighbour's notch occupies.
# Clearance is 0.15 mm on every mating face, so nothing intersects and the interlock is real
# contact rather than implied. Geometry prints its own dimensions at build time.
import bpy, math, sys, argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument('--res', default='1080x1920')
ap.add_argument('--samples', type=int, default=12)
ap.add_argument('--start', type=int, default=1)
ap.add_argument('--end', type=int, default=720)
ap.add_argument('--stills', default='')
ap.add_argument('--build-only', type=int, default=0)
ap.add_argument('--out', default='/tmp/zp_')
ap.add_argument('--shadow', type=int, default=2)
ap.add_argument('--lights', type=float, default=0.14, help='scale every light, for exposure calibration')
ap.add_argument('--probe', default='', help='one tooth, filling the frame: "x,y,z,lens"')
ap.add_argument('--proxy', type=int, default=0)   # motion-measurement pass: no DOF, no raytracing
A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
F_END = 720

# ---------------------------------------------------------------- the joint, in metres
P      = 0.0045          # pitch along the tapes
TW     = 0.0024          # tooth width along the tape (wider than it is long)
TL     = 0.0026          # tooth length across, from the tape edge to its tip
FL     = 0.0015          # hook lip height above the tip
Z0     = 0.0035          # tape edge to the centre line
GAP    = 0.0007          # gap between neighbours along the tape
CLR    = 0.00015         # clearance on every mating face
CVX    = 0.00065         # cavity width, fixed
HK     = P / 2 + CVX - TW - CLR            # hook reach derived from it: lands CLR short of the end
LD     = 0.0009          # how far the hook lip hangs below the body top (the J)
TIPW   = 0.0006          # lip thickness along the tape
VC0    = 2 * Z0 - TL - FL                  # where the neighbour's lip lands, in local v
TH     = 0.0010          # body slab thickness in Y (the crown sits on its top face)
NT     = 28              # teeth per row (the open tail sits off-frame at the start)
TAPEW  = 0.0095          # tape width: the fabric has to extend past the teeth to read as cloth
TAPET  = 0.0007          # tape thickness
SPREAD = 0.25            # tan of the V: how fast the rows part ahead of the slider

sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, F_END
sc.render.fps = 24
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)

# ---------------------------------------------------------------- materials
def link(o):
    bpy.context.collection.objects.link(o); return o

def base_mat(name, color, rough, metal):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m, b

def machined(name, color, rough, metal, line_scale=340.0, line_amp=0.020, brush=0.06):
    """Metal with a made surface: fine tool lines along the tape and a brushed roughness break-up.
    WHY: a perfectly clean metal reads as a render, not a manufactured part. The lines are a bump
    only - they carry no colour, so they show up as highlights on the bevels where a real part
    shows them, and they stay invisible in flat areas."""
    m, b = base_mat(name, color, rough, metal)
    nt = m.node_tree
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (line_scale, 6.0, 1.0)
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'
    wv.inputs['Scale'].default_value = 1.0; wv.inputs['Distortion'].default_value = 0.6
    wv.inputs['Detail'].default_value = 2.0
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = line_amp
    bump.inputs['Distance'].default_value = 0.00004
    ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 900.0
    ns.inputs['Detail'].default_value = 4.0
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'FLOAT'; mix.inputs['Factor'].default_value = brush
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
    nt.links.new(b.inputs['Roughness'], mix.inputs[2])
    nt.links.new(ns.outputs['Fac'], mix.inputs[3])
    nt.links.new(mix.outputs[0], b.inputs['Roughness'])
    return m

# no tool lines on the teeth: at macro distance the wave bump read as thin scratches crossing the
# face, which the eye takes for a crack. Everything else about the shader is unchanged.
M_TOOTH  = machined('tooth',  (0.74, 0.67, 0.54), 0.40, 1.0, line_scale=520.0, line_amp=0.0)
M_HEAD   = machined('head',   (0.86, 0.62, 0.22), 0.26, 1.0, line_scale=420.0, line_amp=0.028)
M_SLIDER = machined('slider', (0.40, 0.41, 0.44), 0.26, 1.0, line_scale=260.0, line_amp=0.040)
# the tape is the thing that says 'zipper': a dark woven strip, not black-on-black. It has to
# catch the top light along its length or the shape floats.
M_TAPE   = base_mat('tape',   (0.030, 0.029, 0.031), 0.92, 0.0)[0]
M_CLOTH  = base_mat('cloth',  (0.019, 0.019, 0.021), 0.96, 0.0)[0]
_t = M_TAPE.node_tree
_tc = _t.nodes.new('ShaderNodeTexCoord')
_nz = _t.nodes.new('ShaderNodeTexNoise'); _nz.inputs['Scale'].default_value = 800.0
_nz.inputs['Detail'].default_value = 6.0
_bp = _t.nodes.new('ShaderNodeBump'); _bp.inputs['Strength'].default_value = 0.06
_bp.inputs['Distance'].default_value = 0.00002
_t.links.new(_tc.outputs['Object'], _nz.inputs['Vector'])
_t.links.new(_nz.outputs['Fac'], _bp.inputs['Height'])
_t.links.new(_bp.outputs['Normal'], _t.nodes['Principled BSDF'].inputs['Normal'])
M_BG     = base_mat('bg',     (0.020, 0.022, 0.028), 0.85, 0.0)[0]

# ---------------------------------------------------------------- tooth + tape geometry
def profile():
    """One tooth, in local (u along the tape, v across toward the interlock)."""
    NW = 0.26 * TW                             # neck: the tab is narrower than the body
    return [(0.0, 0.0), (TW, 0.0), (TW, TL),
            (TW + HK - TIPW, TL),
            (TW + HK - TIPW, TL - LD),
            (TW + HK, TL - LD),
            (TW + HK, TL + FL),
            (NW, TL + FL), (NW, TL), (0.0, TL),
            (0.0, VC0 + FL + LD), (CVX, VC0 + FL + LD), (CVX, VC0), (0.0, VC0)]

def extrude(name, poly, thick, mat, bev=0.00045):
    """Extrude a 2D polygon (u,v) along Y by `thick`, centred on Y=0."""
    n = len(poly)
    verts = [(u, -thick / 2, v) for u, v in poly] + [(u, thick / 2, v) for u, v in poly]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.validate()
    import bmesh
    _bm = bmesh.new(); _bm.from_mesh(me)
    bmesh.ops.triangulate(_bm, faces=_bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bmesh.ops.recalc_face_normals(_bm, faces=_bm.faces[:])
    _bm.to_mesh(me); _bm.free()
    o = link(bpy.data.objects.new(name, me)); o.data.materials.append(mat)
    md = o.modifiers.new('bev', 'BEVEL'); md.width = bev; md.segments = 2
    md.limit_method = 'ANGLE'; md.angle_limit = math.radians(35); md.harden_normals = False
    md.segments = 3
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def crown(name, poly, thick, mat, bev=0.00045, slices=6, shrink=0.18):
    """A cast tooth is not a flat plate: it is domed across its thickness, so the top is a crown
    and the sides taper into it. Build it as slices across Y, each slice the profile scaled about
    its own centre by s(y) = 1 - shrink*(1 - sqrt(1-(y/h)^2)). Both mating faces are built the same
    way, so the 0.15 mm clearance holds on the centre plane and only grows toward the edges -
    a dome can never make two teeth touch."""
    n = len(poly)
    h = thick / 2.0
    uc = max(u for u, v in poly) / 2.0
    verts, faces, rings = [], [], []
    for k in range(slices):
        y = -h + thick * k / (slices - 1.0)
        t = min(1.0, abs(y) / h)
        sc = 1.0 - shrink * (1.0 - math.sqrt(max(0.0, 1.0 - t * t)))
        ring = []
        for u, v in poly:
            ring.append(len(verts))
            verts.append((uc + (u - uc) * sc, y, v * sc))
        rings.append(ring)
    for k in range(slices - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            faces.append((a[i], a[j], b[j], b[i]))
    faces.append(tuple(reversed(rings[0])))
    faces.append(tuple(rings[-1]))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.validate()
    import bmesh
    _bm = bmesh.new(); _bm.from_mesh(me)
    bmesh.ops.triangulate(_bm, faces=_bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bmesh.ops.recalc_face_normals(_bm, faces=_bm.faces[:])
    _bm.to_mesh(me); _bm.free()
    o = link(bpy.data.objects.new(name, me)); o.data.materials.append(mat)
    md = o.modifiers.new('bev', 'BEVEL'); md.width = bev; md.segments = 2
    md.limit_method = 'ANGLE'; md.angle_limit = math.radians(35); md.harden_normals = True
    for pp in o.data.polygons:
        pp.use_smooth = True
    if NO_BEVEL:
        o.modifiers.remove(md)
    return o

TEETH, TAPES = [], []
NO_BEVEL = False
PROF = profile()
for k in range(NT):
    xa = (k - (NT - 1) / 2.0) * P
    for row, x, zs in (('a', xa, -1.0), ('b', xa + P / 2, +1.0)):
        # edges: a real cast part has no knife edges. 0.05 mm, two segments, hardened normals.
        o = crown('tooth_%s%02d' % (row, k), PROF, 0.00005, M_TOOTH)
        # the crown: a half-cylinder lying along u, so the top is a curved surface with a running
        # highlight instead of a flat face. It is a child, so it inherits every key the tooth has.
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.00070, depth=TL * 0.94,
                                            location=(0, 0, 0))
        cp = bpy.context.object; cp.name = 'crown_%s%02d' % (row, k)
        cp.rotation_euler = (math.radians(90), 0.0, 0.0)
        cp.data.materials.append(M_TOOTH)
        for pp in cp.data.polygons:
            pp.use_smooth = True
        cp.parent = o
        cp.location = (TW * 0.50, TH * 0.50, TL * 0.50)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.00022, depth=TW * 0.34,
                                            location=(0, 0, 0))
        hp = bpy.context.object; hp.name = 'head_%s%02d' % (row, k)
        hp.rotation_euler = (0.0, math.radians(90), 0.0)
        hp.data.materials.append(M_HEAD)
        for pp in hp.data.polygons:
            pp.use_smooth = True
        hp.parent = o
        hp.location = (TW + HK * 0.55, 0.0, TL + FL * 0.5)
        cp.matrix_parent_inverse.identity()
        # row a comes up from -Z (profile v runs +Z); row b is the same tooth mirrored across Z
        # the two rows interlock, so their faces were exactly coplanar in Y and z-fought along
        # every overlap edge: that was the dashed line. Row b is 1.5% thinner.
        o.scale = (1.0, 1.0 if zs < 0 else 0.985, -zs)
        o.location = (x, 0.0, zs * Z0)
        o['row'] = row; o['x0'] = x
        TEETH.append(o)


TAPE_EDGE = Z0 - 0.0007          # the cloth reaches 0.7 mm past the tooth base, so no hole shows
XLEN = (NT + 1) * P
for row, zs in (('a', -1.0), ('b', +1.0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0, 0.0, zs * (TAPE_EDGE + TAPEW / 2)))
    t = bpy.context.object; t.name = 'tape_' + row
    t.scale = (XLEN, TAPET, TAPEW)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    t.data.materials.append(M_TAPE)
    for pp in t.data.polygons:
        pp.use_smooth = True
    t['row'] = row; t['z0'] = t.location.z
    TAPES.append(t)

# ---------------------------------------------------------------- cloth folds
# The teeth must sit inside the fabric, not on top of it. Two rolls of cloth run the length of each
# row: one hugging the tooth base (the fold the teeth come out of) and one at the tape's outer seam.
# They stand 0.20 mm proud of the tooth faces, which is what catches the key light as a fabric edge.
for row, zs in (('a', -1.0), ('b', +1.0)):
    for tag, zline, rad, yoff in (('fold', Z0, 0.00028, TH * 0.5 + 0.00018),
                                  ('seam', TAPE_EDGE + 0.0003, 0.00034, TAPET * 0.5 + 0.00016)):
        for sgn in (-1.0, +1.0):
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=rad, depth=XLEN,
                                                location=(0.0, sgn * yoff, zs * zline))
            r = bpy.context.object
            r.name = 'cloth_%s_%s_%s' % (row, tag, 'n' if sgn < 0 else 'f')
            r.rotation_euler = (0.0, math.radians(90), 0.0)
            r.data.materials.append(M_CLOTH)
            for pp in r.data.polygons:
                pp.use_smooth = True
            r['row'] = row

# ---------------------------------------------------------------- slider: cutaway body, wedge, tab
sl_body = extrude('slider_body', [(-0.0062, -0.0090), (0.0062, -0.0090), (0.0062, 0.0090),
                                  (-0.0062, 0.0090)], 0.0012, M_SLIDER, bev=0.00018)
# the far wall stays, the near wall is cut away so the channel and the wedge are visible
sl_body.location = (0.0, 0.0034, 0.0)
sl_rail_n = extrude('slider_rail_n', [(-0.0062, -0.0090), (0.0062, -0.0090), (0.0050, -0.0072),
                                      (-0.0050, -0.0072)], 0.0018, M_SLIDER, bev=0.00012)
sl_rail_n.location = (0.0, 0.0034, 0.0)
sl_rail_s = extrude('slider_rail_s', [(-0.0062, 0.0090), (0.0062, 0.0090), (0.0050, 0.0072),
                                      (-0.0050, 0.0072)], 0.0018, M_SLIDER, bev=0.00012)
sl_rail_s.location = (0.0, 0.0034, 0.0)
# the wedge: two plates converging toward +X, the end that closes the joint
wedge_a = extrude('wedge_a', [(-0.0016, -0.0026), (0.0052, -0.0007), (0.0052, 0.0007),
                              (-0.0016, -0.0006)], 0.0060, M_SLIDER, bev=0.00010)
wedge_b = extrude('wedge_b', [(-0.0016, 0.0026), (0.0052, 0.0007), (0.0052, -0.0007),
                              (-0.0016, 0.0006)], 0.0060, M_SLIDER, bev=0.00010)
# pull tab: a bridge at the open end and a flat tab standing toward the camera
tab_bridge = extrude('tab_bridge', [(-0.0078, -0.0018), (-0.0060, -0.0018), (-0.0060, 0.0018),
                                    (-0.0078, 0.0018)], 0.0050, M_SLIDER, bev=0.00012)
tab = extrude('tab', [(-0.0150, -0.0022), (-0.0078, -0.0016), (-0.0078, 0.0016), (-0.0150, 0.0022)],
              0.0014, M_SLIDER, bev=0.00016)
tab.location = (0.0, -0.0042, 0.0)
tab.rotation_euler = (math.radians(18), 0.0, 0.0)
SLIDER = [sl_body, sl_rail_n, sl_rail_s, wedge_a, wedge_b, tab_bridge, tab]

# ---------------------------------------------------------------- animation
# One rule for the whole film: the -X side of the slider is the open side. When the slider travels
# -X it is closing the tape ahead of it; when it travels +X the wedge is splitting the tape behind
# it. Both are the same geometry, so the V never has to be rebuilt.
def slider_x(f):
    # The open side of this joint is +X and it never changes. So a closing run is a +X run: the V
    # of open tape is ahead of the slider and collapses behind it, hook into cavity, tooth by
    # tooth. An opening run is a -X run: the wedge walks into closed tape and leaves the V behind.
    if f <= 178:   return 0.0200                        # parked where the open tail begins, off-frame
    if f <= 264:   return 0.0200 + 0.0360 * (f - 178) / 86.0     # S4 closing run, +X
    if f <= 420:   return 0.0560                        # S5-S6 held while the tapes are pulled
    if f <= 528:   return 0.0560 - 0.0460 * (f - 420) / 108.0    # S7 the wedge splits, returning -X
    if f <= 600:                                        # S8 parked, then one forward and back
        if f <= 534: return 0.0100
        u = (f - 534) / 66.0
        return 0.0100 + 0.0050 * (0.5 - 0.5 * math.cos(2 * math.pi * 2 * u))
    return 0.0100                                       # S9-S10 parked

def tension(f):
    """S5-S6: the tapes are pulled apart while the joint is closed. The teeth cannot part, so the
    strain goes into the tape blocks: they peel away in Y and bend. 0 outside that beat."""
    if f < 264: return 0.0
    if f < 300: return (f - 264) / 36.0
    if f < 384: return 1.0
    if f < 420: return 1.0 - (f - 384) / 36.0
    return 0.0

FR = list(range(1, F_END + 1, 2))
XS = {f: slider_x(f) for f in FR}
TN = {f: tension(f) for f in FR}

def key_series(ob, path, index, pairs):
    """Write an fcurve straight from a list of (frame, value) - 30x faster than keyframe_insert."""
    ob.animation_data_create()
    ad = ob.animation_data
    if ad.action is None:
        ad.action = bpy.data.actions.new(ob.name + '_act')
    fc = ad.action.fcurves.find(path, index=index) or ad.action.fcurves.new(path, index=index,
                                                                            action_group=ob.name)
    fc.keyframe_points.add(len(pairs))
    co = []
    for f, v in pairs:
        co += [f, v]
    fc.keyframe_points.foreach_set('co', co)
    fc.keyframe_points.foreach_set('interpolation', [1] * len(pairs))   # 1 = LINEAR
    fc.update()

for ob in TEETH:
    zs = -1.0 if ob['row'] == 'a' else +1.0
    x0 = ob['x0']
    lz, ly, rx = [], [], []
    z0 = ob.location.z
    for f in FR:
        dz = min(max(0.0, x0 - XS[f]) * SPREAD, 0.0055)
        t = TN[f]
        # In the open V the rows part in Z and also peel in Y, so the hook slides out of the
        # cavity instead of being dragged through the neighbour's body.
        peel = -zs * dz * 1.0
        tilt = -zs * (dz * 42.0 + t * math.radians(5.0))
        lz.append((f, z0 + zs * dz))
        ly.append((f, peel))
        rx.append((f, tilt))
    key_series(ob, 'location', 2, lz)
    key_series(ob, 'location', 1, ly)
    key_series(ob, 'rotation_euler', 0, rx)

for ob in TAPES:
    zs = -1.0 if ob['row'] == 'a' else +1.0
    key_series(ob, 'location', 2, [(f, ob['z0'] + zs * TN[f] * 0.0009) for f in FR])

for ob in SLIDER:
    key_series(ob, 'location', 0, [(f, ob.location.x + XS[f]) for f in FR])

# ---------------------------------------------------------------- set + light
bpy.ops.mesh.primitive_plane_add(size=1.4, location=(0, 0.075, -0.02))
back = bpy.context.object; back.name = 'backdrop'
back.rotation_euler = (math.radians(90), 0, 0)
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
back.data.materials.append(M_BG)
# a soft vertical gradient on the backdrop, so the part has an edge to sit against instead of a void
bg = back.data.materials[0]; bg.use_nodes = True
nt = bg.node_tree
for n in list(nt.nodes):
    if n.type != 'OUTPUT_MATERIAL':
        nt.nodes.remove(n)
em = nt.nodes.new('ShaderNodeEmission')
out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
gr = nt.nodes.new('ShaderNodeTexGradient'); gr.gradient_type = 'LINEAR'
mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, math.radians(90), 0)
tc = nt.nodes.new('ShaderNodeTexCoord')
cr = nt.nodes.new('ShaderNodeValToRGB')
cr.color_ramp.elements[0].position = 0.10; cr.color_ramp.elements[0].color = (0.0010, 0.0012, 0.0016, 1)
cr.color_ramp.elements[1].position = 0.95; cr.color_ramp.elements[1].color = (0.0035, 0.0040, 0.0050, 1)
nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
nt.links.new(mp.outputs['Vector'], gr.inputs['Vector'])
nt.links.new(gr.outputs['Fac'], cr.inputs['Fac'])
nt.links.new(cr.outputs['Color'], em.inputs['Color'])

def area(name, loc, target, size, energy, color=(1, 1, 1)):
    bpy.ops.object.light_add(type='AREA', location=loc)
    L = bpy.context.object; L.name = name
    L.data.size = size; L.data.energy = energy; L.data.color = color
    for attr in ('use_shadow_jitter', 'use_soft_shadows'):
        if hasattr(L.data, attr):
            setattr(L.data, attr, False)
    L.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return L

area('key',  (0.060, -0.020, 0.014), (0.0, 0.0, 0.0), 0.070, 0.22, (1.0, 0.90, 0.76))
area('rim',  (-0.052, 0.042, 0.026), (0.0, 0.0, 0.002), 0.028, 0.0, (0.60, 0.76, 1.0))
area('edge', (0.010, 0.055, 0.105), (0.0, 0.0, 0.004), 0.10, 0.0, (0.86, 0.92, 1.0))
area('fill', (-0.020, -0.100, -0.055), (0.0, 0.0, 0.0), 0.22, 0.0, (0.88, 0.93, 1.0))
# grazing kicker: almost along the joint, so it catches bevels and the tooth flanks and nothing
# else. This is the light that stops the teeth reading as flat cards.
area('soft',  (0.012, -0.034, 0.030), (0.0, 0.0, 0.0), 0.090, 0.60, (1.0, 0.97, 0.93))
area('kicker', (0.002, -0.012, 0.052), (0.002, 0.0, 0.0), 0.055, 1.0, (1.0, 0.98, 0.94))
area('kicker2', (-0.030, -0.016, -0.040), (-0.030, 0.0, 0.0), 0.060, 0.0, (0.80, 0.88, 1.0))
for L in [o for o in bpy.data.objects if o.type == 'LIGHT']:
    L.data.energy *= A.lights
wd = bpy.data.worlds.new('W'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs['Color'].default_value = (0.115, 0.125, 0.145, 1)
wd.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0

# ---------------------------------------------------------------- ten shots, one joint
# (start, end, cam start, cam end, target start, target end, lens start, lens end)
# The opener is the one addition this film is allowed: the whole zipper reads as a zipper by
# frame 40, then a single unbroken move takes it into the teeth and lands on one pair at frame 72.
SHOTS = [
    (1,   40,  (0.0480, -0.0420, 0.0135), (0.0300, -0.0470, 0.0160), (0.0000, 0.0, 0.0015), (0.0000, 0.0, 0.0015), 58.0, 60.0),
    (41,  72,  (0.004, -0.0700, 0.024), (0.002, -0.0480, 0.014), (-0.006, 0.0, 0.002), (0.004, 0.0, 0.002), 54.0, 64.0),
    (73,  96,  (0.002, -0.0480, 0.014), (0.002, -0.0390, 0.010), (0.004, 0.0, 0.002), (0.004, 0.0, 0.002), 64.0, 78.0),
    (97,  180, (-0.0012, -0.0330, 0.0042), (-0.0012, -0.0300, 0.0062), (-0.0014, 0.0, 0.0012), (-0.0014, 0.0, 0.0008), 85.0, 85.0),
    (181, 264, (0.0170, -0.0570, 0.0075), (0.0530, -0.0570, 0.0075), (0.0170, 0.0, 0.0012), (0.0530, 0.0, 0.0012), 82.0, 82.0),
    (265, 348, (0.0042, -0.0420, 0.0070), (0.0042, -0.0390, 0.0090), (0.0040, 0.0, 0.0010), (0.0040, 0.0, 0.0006), 92.0, 92.0),
    (349, 420, (-0.0120, -0.1060, 0.0090), (-0.0120, -0.0980, 0.0125), (-0.0120, 0.0, 0.0010), (-0.0120, 0.0, 0.0008), 72.0, 72.0),
    (421, 528, (0.0520, -0.0480, 0.0065), (0.0140, -0.0480, 0.0065), (0.0520, 0.0, 0.0012), (0.0140, 0.0, 0.0012), 84.0, 84.0),
    (529, 600, (0.0100, -0.0480, 0.0060), (0.0100, -0.0440, 0.0085), (0.0100, 0.0, 0.0012), (0.0100, 0.0, 0.0006), 80.0, 80.0),
    (601, 656, (0.0080, -0.0440, 0.0050), (0.0070, -0.0410, 0.0080), (0.0075, 0.0, 0.0012), (0.0070, 0.0, 0.0010), 85.0, 85.0),
    (657, 720, (0.004, -0.0950, 0.004), (0.004, -0.0860, 0.008), (-0.006, 0.0, 0.001), (-0.006, 0.0, 0.002), 56.0, 58.0),
]
# --- macro distance: the 9 post-transition shots must frame ONE interlock, not three teeth.
# Portrait 1080x1920 puts the 36 mm sensor on the vertical, so the framed WIDTH at distance d is
# d*20.25/lens (mm). One pitch is P*1000 = 4.5 mm; frame 5.0 mm of it and one hook in one cavity
# fills the frame. The opener and the move-in keep their wide distance; the shot list is untouched.
_W_MM = 5.0
# S7 (421-528) tracks the slider down the row: at 5 mm the wedge fills the frame by mid-shot and
# the teeth leave it, so that one shot frames 7 mm and keeps the teeth in the picture.
_W_MM_BY_SHOT = {421: 7.0}
def _macro(shots):
    out = list(shots)
    for i in range(2, len(shots) - 1):
        s0, s1, p0, p1, t0, t1, l0, l1 = shots[i]
        lens = 0.5 * (l0 + l1)
        w = _W_MM_BY_SHOT.get(s0, _W_MM)
        want = w * lens / 20.25 / 1000.0        # metres, 3-D distance to the target
        def fix(cam, tgt):
            dx, dy = cam[0] - tgt[0], cam[1] - tgt[1]
            dz = cam[2] - tgt[2]
            xy = (dx * dx + dy * dy) ** 0.5
            need = max(want * want - dz * dz, 1e-8) ** 0.5
            f = need / xy if xy > 1e-9 else 1.0
            return (tgt[0] + dx * f, tgt[1] + dy * f, cam[2])
        out[i] = (s0, s1, fix(p0, t0), fix(p1, t1), t0, t1, l0, l1)
    return out
SHOTS = _macro(SHOTS)
print('CAM macro width_mm=%.2f pitch_mm=%.2f ratios=%s'
      % (_W_MM, P * 1000,
         ','.join('%.1f' % (((c[0]-t[0])**2+(c[1]-t[1])**2+(c[2]-t[2])**2)**0.5
                            * 20.25 / (0.5*(c_[6]+c_[7])) * 1000 / (P*1000) / 1000)
                  for c, t, c_ in [(sh[2], sh[4], sh) for sh in SHOTS[2:10]])))

cam_d = bpy.data.cameras.new('cam'); cam_d.clip_start = 0.001; cam_d.clip_end = 5.0
cam = link(bpy.data.objects.new('cam', cam_d))
tgt = link(bpy.data.objects.new('cam_tgt', None))
c = cam.constraints.new('TRACK_TO'); c.target = tgt
c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
sc.camera = cam
cam_d.dof.use_dof = False
cam_d.dof.focus_object = tgt
cam_d.dof.aperture_fstop = 8.0
if A.proxy:
    cam_d.dof.use_dof = False
for (s0, s1, p0, p1, t0, t1, l0, l1) in SHOTS:
    for fr, pos, tg, ln in ((s0, p0, t0, l0), (s1, p1, t1, l1)):
        cam.location = pos; cam.keyframe_insert('location', frame=fr)
        tgt.location = tg; tgt.keyframe_insert('location', frame=fr)
        cam_d.lens = ln; cam_d.keyframe_insert('lens', frame=fr)
for ob in (cam, tgt, cam_d):
    ad = ob.animation_data
    if not ad or not ad.action:
        continue
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'

# ---- one tooth, filling the frame. This is the only shot that can answer "is this a zipper": a
# row hides the tooth, and the tooth is the thing under test.
if A.probe:
    # frame the tooth from its OWN matrix. Hand-typed camera coordinates kept landing on the tape
    # or on a neighbour, because a 4.5 mm tooth at this pitch has a lot of company in a 4 mm frame.
    nm, rake, frame_mm = A.probe.split(',')
    partner = nm.replace('_a', '_b')
    keep = (nm, partner)
    for oo in bpy.data.objects:
        base = oo.name
        for pre in ('crown_', 'head_'):
            if base.startswith(pre):
                base = 'tooth_' + base[len(pre):]
        if base.startswith('tooth_') and base not in keep:
            oo.hide_render = True
    o = bpy.data.objects[nm]
    bpy.context.view_layer.update()
    mw = o.matrix_world
    centre = mw @ Vector((TW * 0.45, 0.0, (TL + FL) * 0.50))   # body AND head, not the body alone
    axis = mw.to_3x3() @ Vector((0.30, -1.0, float(rake))).normalized()
    dist = 0.0045
    cam.animation_data_clear(); tgt.animation_data_clear(); cam_d.animation_data_clear()
    tgt.location = centre
    cam.location = centre + axis.normalized() * dist
    cam_d.lens = 36.0 * dist / (float(frame_mm) / 1000.0)
    print('PROBE tooth=%s centre_mm=%.2f,%.2f,%.2f lens=%.1f frame_mm=%s' %
          (nm, centre.x * 1000, centre.y * 1000, centre.z * 1000, cam_d.lens, frame_mm))
sc.render.resolution_x, sc.render.resolution_y = [int(x) for x in A.res.split('x')]
sc.render.image_settings.file_format = 'PNG'
sc.render.film_transparent = False
try:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
except Exception:
    sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = A.samples
# Millimetre-scale geometry: the default 1 mm shadow texel is a fifth of a macro frame, so shadow
# edges land as dashes. Give every light a fine shadow map.
for _l in bpy.data.lights:
    try:
        _l.shadow_maximum_resolution = 0.00005
    except AttributeError:
        pass
sc.render.filter_size = 2.4
# The dashed edge was one shadow ray and two GI rays per sample: a binary shadow test dithers into
# dashes along any shadow boundary. More rays per sample, and AO/GI distances in millimetres rather
# than the 200 mm default, which is meaningless on a 5 mm frame.
sc.eevee.shadow_ray_count = 4
sc.eevee.shadow_step_count = 12
sc.eevee.fast_gi_ray_count = 4
sc.eevee.fast_gi_quality = 1.0
sc.eevee.fast_gi_distance = 0.002
sc.eevee.gtao_distance = 0.002
try:
    sc.eevee.use_raytracing = False   # the dithered dashed edge was the ray-traced term at 12 samples
except AttributeError:
    pass        # wider reconstruction filter: the 0.05 mm bevel was aliasing into dashes
if A.proxy:
    try:
        sc.eevee.use_raytracing = False
    except Exception:
        pass
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'

print('GEOM pitch_mm=%.2f tooth_mm=%.2f hook_mm=%.2f cavity_mm=%.2f clearance_mm=%.2f hook_end_mm=%.3f cavity_end_mm=%.3f span_mm=%.1f shots=%d'
      % (P * 1000, TW * 1000, HK * 1000, CVX * 1000, CLR * 1000, (TW + HK) * 1000, (P / 2 + CVX) * 1000, NT * P * 1000, len(SHOTS)))
print('GEOM hook_lands_z=%.4f..%.4f cavity_lands_z=%.4f..%.4f lip_drop_mm=%.2f'
      % (-Z0 + TL - LD, -Z0 + TL + FL, Z0 - VC0 - FL - LD, Z0 - VC0, LD * 1000))
print('ANIM slider_x: f178=%.4f f264=%.4f f420=%.4f f528=%.4f' % (slider_x(178), slider_x(264), slider_x(420), slider_x(528)))
if A.build_only:
    print('BUILD OK objects=%d' % len(bpy.data.objects)); sys.exit(0)
if A.stills:
    for fr in [int(x) for x in A.stills.split(',')]:
        sc.frame_set(fr); sc.render.filepath = A.out + '%04d' % fr
        bpy.ops.render.render(write_still=True); print('STILL %d' % fr)
else:
    sc.frame_start, sc.frame_end = A.start, A.end
    sc.render.filepath = A.out + '####'
    print('RANGE %d-%d' % (sc.frame_start, sc.frame_end))
    bpy.ops.render.render(animation=True)
