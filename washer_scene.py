"""
washed.py - procedural front-loading washing machine cutaway, 10 s vertical proof clip.

Everything is generated from code with bpy: no hand-modelled geometry, no external
assets, no textures on disk. Re-run to rebuild the whole scene.

  blender -b -noaudio --python washer.py -- --res 1080x1920 --samples 12 \
          --start 1 --end 240 --out /tmp/frames/f_

Build sequence (24 fps):
  t 0.0  cabinet + door only
  t 1.0  drum, baffles and clothes scale in
  t 2.0  water pipe starts running, pool fills
  t 3.2  motor, pulley and belt scale in
  t 3.6  drive spins up, everything runs to the end
  t 0-10 camera pushes in and drops to the drive
"""
import bpy, bmesh, math, sys, os, argparse
from mathutils import Vector

# ---------------------------------------------------------------- args
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--res', default='1080x1920')
ap.add_argument('--samples', type=int, default=6)
ap.add_argument('--start', type=int, default=1)
ap.add_argument('--end', type=int, default=240)
ap.add_argument('--out', default='/tmp/frames/f_')
ap.add_argument('--frame', type=int, default=0, help='render only this frame as a still')
ap.add_argument('--stills', default='', help='comma separated frames to render as stills')
ap.add_argument('--mblur', type=int, default=1)
ap.add_argument('--shadow', type=int, default=2, help='0 none, 1 key light only, 2 all')
ap.add_argument('--raytrace', type=int, default=1)
ap.add_argument('--exposure', type=float, default=0.0)
ap.add_argument('--save-blend', default='')
ap.add_argument('--build-only', type=int, default=0, help='1 = build the scene and exit, no render')
ap.add_argument('--engine', default='eevee', help='eevee (default) or cycles, for the water comparison')
ap.add_argument('--denoise', type=int, default=0, help='1 = OIDN denoise the render through a compositor node (EEVEE Next has no denoise toggle)')
ap.add_argument('--cloth', type=int, default=0, help='0 = folded garments riding the drum (default), 1 = cloth sim if a cache exists, 2 = force the sim without a cache')
ap.add_argument('--bake-cloth', type=int, default=0, help='1 = bake the cloth sim to cloth_cache/ and exit, no render')
ap.add_argument('--bake-frames', type=int, default=0, help='limit the bake to N frames (0 = full clip)')
ap.add_argument('--probe-cloth', type=int, default=0, help='1 = step the cloth sim over the clip and print cost, no render')
ap.add_argument('--probe-water', type=int, default=0, help='1 = print water surface motion, no render')
ap.add_argument('--probe-shots', type=int, default=0, help='1 = print the active camera per frame, no render')
ap.add_argument('--probe-near', type=int, default=0, help='1 = list the objects nearest the active camera, no render')
ap.add_argument('--probe-frame', type=int, default=230, help='frame used by --probe-near')
A = ap.parse_args(argv)
RX, RY = (int(v) for v in A.res.lower().split('x'))
FPS = 24
F_END = 240

# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.unit_settings.system = 'METRIC'

# ---------------------------------------------------------------- helpers
def deselect():
    for o in bpy.context.selected_objects:
        o.select_set(False)

def activate(o):
    deselect()
    o.select_set(True)
    bpy.context.view_layer.objects.active = o

def finish(o, bev=0.004, segs=2, angle=35.0, smooth=True):
    if bev > 0:
        m = o.modifiers.new('bev', 'BEVEL')
        m.width = bev
        m.segments = segs
        m.limit_method = 'ANGLE'
        m.angle_limit = math.radians(30)
        m.harden_normals = True
    if smooth:
        activate(o)
        try:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
        except Exception:
            try:
                bpy.ops.object.shade_smooth()
            except Exception:
                pass
    return o

def mat(name, color, rough=0.4, metal=0.0, trans=0.0, ior=1.45, alpha=1.0,
        emit=None, emit_str=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for key, val in (('Transmission Weight', trans), ('IOR', ior), ('Coat Weight', coat)):
        if key in p.inputs:
            p.inputs[key].default_value = val
    if emit is not None:
        p.inputs['Emission Color'].default_value = (*emit, 1.0)
        p.inputs['Emission Strength'].default_value = emit_str
    if alpha < 1.0:
        p.inputs['Alpha'].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        m.use_transparent_shadow = True
    return m

def dot_bump(m, scale=90.0, strength=0.35, ramp=(0.25, 0.55)):
    """Voronoi dimples: reads as drum perforation and makes rotation visible."""
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    ramp_n = nt.nodes.new('ShaderNodeValToRGB')
    ramp_n.color_ramp.elements[0].position = ramp[0]
    ramp_n.color_ramp.elements[1].position = ramp[1]
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = 0.02
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], vor.inputs['Vector'])
    nt.links.new(vor.outputs['Distance'], ramp_n.inputs['Fac'])
    nt.links.new(ramp_n.outputs['Color'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m

def ripple_bump(m, scale=6.0, strength=0.25, t0=0.0):
    """Animated noise bump so the water surface is never dead flat."""
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale * 2.0)
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.55
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = 0.04
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    # slide the pattern so the surface moves
    loc = mp.inputs['Location']
    for f, v in ((1, 0.0), (F_END, 1.6)):
        loc.default_value = (v, v * 0.6, 0.0)
        loc.keyframe_insert('default_value', frame=f)
    return m

def box(name, center, size, material, bev=0.004):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return finish(o, bev)

def cyl(name, center, radius, depth, material, axis='Z', verts=48, bev=0.003, caps='NGON'):
    rot = {'Z': (0, 0, 0), 'Y': (math.pi / 2, 0, 0), 'X': (0, math.pi / 2, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        location=center, rotation=rot, end_fill_type=caps)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(material)
    return finish(o, bev)

def torus(name, center, major, minor, material, rot=(math.pi / 2, 0, 0), maj_seg=64, min_seg=14):
    bpy.ops.mesh.primitive_torus_add(location=center, rotation=rot, major_radius=major,
                                     minor_radius=minor, major_segments=maj_seg,
                                     minor_segments=min_seg)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(material)
    return finish(o, 0.0)

def cut(obj, cutter):
    m = obj.modifiers.new('cut', 'BOOLEAN')
    m.object = cutter
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return obj

def key_scale(o, frames_vals):
    for f, v in frames_vals:
        o.scale = (v, v, v)
        o.keyframe_insert('scale', frame=f)

# ---------------------------------------------------------------- materials
M_BODY = mat('body', (0.56, 0.58, 0.61), rough=0.30, coat=0.3)
# WHY wear: perfect flat paint is the tell of an untextured render. A low-amplitude
# noise into roughness and a slight colour break-up costs one texture lookup.
_bn = M_BODY.node_tree
_bp = _bn.nodes['Principled BSDF']
_tc = _bn.nodes.new('ShaderNodeTexCoord')
_no = _bn.nodes.new('ShaderNodeTexNoise')
_no.inputs['Scale'].default_value = 9.0
_no.inputs['Detail'].default_value = 6.0
_no.inputs['Roughness'].default_value = 0.6
_rr = _bn.nodes.new('ShaderNodeMapRange')
_rr.inputs['From Min'].default_value = 0.35
_rr.inputs['From Max'].default_value = 0.65
_rr.inputs['To Min'].default_value = 0.22
_rr.inputs['To Max'].default_value = 0.40
_cm = _bn.nodes.new('ShaderNodeMix')
_cm.data_type = 'RGBA'
_cm.blend_type = 'MULTIPLY'
_cm.inputs['Factor'].default_value = 0.18
_cm.inputs[6].default_value = (0.56, 0.58, 0.61, 1)
_cm.inputs[7].default_value = (0.82, 0.83, 0.85, 1)
_bn.links.new(_tc.outputs['Object'], _no.inputs['Vector'])
_bn.links.new(_no.outputs['Fac'], _rr.inputs['Value'])
_bn.links.new(_rr.outputs['Result'], _bp.inputs['Roughness'])
_bn.links.new(_cm.outputs[2], _bp.inputs['Base Color'])
M_BODY_IN = mat('body_in', (0.10, 0.11, 0.13), rough=0.5, metal=0.2)
M_ACCENT = mat('accent', (0.05, 0.42, 0.46), rough=0.28, coat=0.5)
def checker_bump(m, scale=48.0, strength=0.5):
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    ck = nt.nodes.new('ShaderNodeTexChecker')
    ck.inputs['Scale'].default_value = 1.0
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = 0.01
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nt.links.new(mp.outputs['Vector'], ck.inputs['Vector'])
    nt.links.new(ck.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return m

M_STEEL = mat('drum', (0.50, 0.54, 0.60), rough=0.52, metal=0.65)
M_STEEL2 = mat('steel2', (0.62, 0.64, 0.68), rough=0.24, metal=1.0)
M_RUBBER = mat('rubber', (0.045, 0.048, 0.055), rough=0.75)
M_GLASS = mat('glass', (0.80, 0.90, 0.95), rough=0.05, trans=0.0, alpha=0.10)
# WHY a coat layer: the water was reading as a matte blue solid because a Principled
# surface at this roughness only picks up a broad sheen from a point lamp. A clear-coat
# on top gives a tight specular streak that slides across the surface as it tilts, and
# that moving streak is what reads as liquid at phone size.
# WHY the coat came down and the roughness came up: at rough 0.02 with a 0.85 coat the surface
# was a mirror, and what it mirrored was the white drum back directly behind it, so the water
# rendered as the same grey as the drum and disappeared. A little roughness and a weaker coat let
# the water's own colour through, so it separates from the drum back and the waterline has an
# edge. The saturated base is what reads as water at phone size; the sheen is what reads as wet.
M_WATER = mat('water', (0.01, 0.13, 0.24), rough=0.03, trans=0.10, ior=1.33, coat=0.75)
M_STREAM = mat('stream', (0.55, 0.80, 0.95), rough=0.08, trans=0.0, alpha=0.62)
M_MOTOR = mat('motor', (0.16, 0.17, 0.19), rough=0.35, metal=0.85)
M_BELT = mat('belt', (0.07, 0.07, 0.08), rough=0.7)
M_FLOOR = mat('floor', (0.10, 0.105, 0.115), rough=0.32)
# WHY darker and more saturated than a real garment: the drum lights wash pale cloth
# out to white at phone size, and the point is that a viewer reads clothes at a glance.
CLOTH = [mat('c1', (0.80, 0.80, 0.78), rough=0.85),
         mat('c2', (0.16, 0.32, 0.50), rough=0.85),
         mat('c3', (0.44, 0.16, 0.15), rough=0.9),
         mat('c4', (0.55, 0.60, 0.45), rough=0.85),
         mat('c5', (0.85, 0.72, 0.35), rough=0.85)]

# ---------------------------------------------------------------- dimensions
W, D, H, T = 0.60, 0.60, 0.85, 0.018      # cabinet width/depth/height, panel thickness
HX, HY = W / 2, D / 2
DC = Vector((0.0, 0.02, 0.50))            # drum centre
DR, DY0, DY1 = 0.21, -0.15, 0.15          # drum radius, front lip, rear face
WATER_Z = DC.z - 0.075                    # pool surface height
BELT_Y = 0.190

# ---------------------------------------------------------------- cabinet
body_parts = []
# top
body_parts.append(box('top', (0, 0, H - T / 2), (W, D, T), M_BODY))
# bottom
body_parts.append(box('bottom', (0, 0, T / 2), (W, D, T), M_BODY))
# left wall
body_parts.append(box('left', (-HX + T / 2, 0, H / 2), (T, D, H), M_BODY))
# back wall
_back = box('back', (0, HY - T / 2, H / 2), (W, T, H), M_BODY, bev=0.0)
_bcut = box('bcut', (0.145, HY - T / 2, 0.38), (0.29, 0.12, 0.56), M_BODY, bev=0.0)
cut(_back, _bcut)
finish(_back, 0.004)
body_parts.append(_back)
# right wall: only the rear third, so the cutaway is deliberate
pass  # right wall removed: full side cutaway
# front panel with the door opening
front = box('front', (0, -HY + T / 2, H / 2), (W, T, H), M_BODY, bev=0.0)
cutter = cyl('cutcyl', (DC.x, -HY + T / 2, DC.z), 0.245, 0.12, M_BODY, axis='Y', verts=64)
cut(front, cutter)
finish(front, 0.004)
body_parts.append(front)

# accent trim: thin band along the cut edge of the right wall
pass  # side trim removed with the right wall
pass
# accent kick strip at the front bottom
body_parts.append(box('kick', (0, -HY - 0.002, 0.055), (W - 0.06, 0.006, 0.055), M_ACCENT, bev=0.002))

# dark liner just inside the left wall and the back, so the cutaway reads as machinery
body_parts.append(box('liner_l', (-HX + T + 0.004, 0, H / 2), (0.004, D - 0.03, H - 0.05), M_BODY_IN, bev=0.0))
body_parts.append(box('liner_b', (-0.175, HY - T - 0.004, H / 2), (0.25, 0.004, H - 0.05), M_BODY_IN, bev=0.0))
body_parts.append(box('liner_bot', (0, 0, T + 0.004), (W - 0.03, D - 0.03, 0.004), M_BODY_IN, bev=0.0))

# ---- control panel and branding ----------------------------------------
# WHY: a plain white box does not read as a machine. A dark fascia with a dial and
# buttons, plus a moulded brand line, gives the eye something to identify as a
# product without adding render cost.
M_FASCIA = mat('fascia', (0.055, 0.058, 0.065), rough=0.35, metal=0.4)
M_CHROME = mat('chrome', (0.75, 0.77, 0.80), rough=0.16, metal=1.0)
body_parts.append(box('control_panel', (0, -HY - 0.004, 0.792), (0.50, 0.010, 0.058),
                      M_FASCIA, bev=0.003))
body_parts.append(cyl('dial', (0.165, -HY - 0.014, 0.792), 0.024, 0.014, M_CHROME,
                      axis='Y', verts=32, bev=0.002))
body_parts.append(cyl('dial_mark', (0.165, -HY - 0.023, 0.792), 0.005, 0.004, M_ACCENT,
                      axis='Y', verts=12, bev=0.001))
for _i, _x in enumerate((-0.06, 0.02, 0.10)):
    body_parts.append(cyl('btn%d' % _i, (_x, -HY - 0.012, 0.792), 0.011, 0.012, M_CHROME,
                          axis='Y', verts=20, bev=0.002))
bpy.ops.object.text_add(location=(0, -HY - 0.007, 0.196), rotation=(math.pi / 2, 0, 0))
brand = bpy.context.object
brand.name = 'brand'
brand.data.body = 'AVANT'
brand.data.size = 0.040
brand.data.extrude = 0.0016
brand.data.align_x = 'CENTER'
brand.data.materials.append(M_FASCIA)
bpy.ops.object.text_add(location=(0, -HY - 0.007, 0.166), rotation=(math.pi / 2, 0, 0))
sub = bpy.context.object
sub.name = 'brand_sub'
sub.data.body = '1400  SPIN'
sub.data.size = 0.016
sub.data.extrude = 0.0008
sub.data.align_x = 'CENTER'
sub.data.materials.append(M_FASCIA)

# door: rubber bellows + chrome bezel + glass
bellows = cyl('bellows', (DC.x, -HY + 0.075, DC.z), 0.225, 0.16, M_RUBBER, axis='Y', verts=64,
              caps='NOTHING', bev=0.0)
# taper the bellows by scaling the front loop
bm = bmesh.new()
bm.from_mesh(bellows.data)
for v in bm.verts:
    if v.co.y < -0.02:            # front rim of the bellows
        v.co.x *= 1.06
        v.co.z = (v.co.z - DC.z) * 1.06 + DC.z
bm.to_mesh(bellows.data)
bm.free()
finish(bellows, 0.0, smooth=True)
bezel = torus('bezel', (DC.x, -HY + 0.004, DC.z), 0.252, 0.020, M_STEEL2)
glass = cyl('glass', (DC.x, -HY + 0.012, DC.z), 0.238, 0.008, M_GLASS, axis='Y', verts=64, bev=0.0)
# inner drum front lip
# WHY the drum lip is not M_STEEL2: a polished chrome torus sitting right on the mouth
# caught the interior lamp and drew a bright ring around the bore, which pulled the eye
# off the centre and flattened the water. Darker and rougher so it reads as an edge.
M_LIP = mat('lip', (0.26, 0.28, 0.31), rough=0.55, metal=0.75)
lip = torus('lip', (DC.x, DY0, DC.z), DR, 0.013, M_LIP, maj_seg=64, min_seg=12)

# ---------------------------------------------------------------- drum assembly
drum_root = bpy.data.objects.new('drum_root', None)
bpy.context.collection.objects.link(drum_root)
drum_root.location = DC

# WHY a lattice and not a bump: a bump disappears in a close shot and cannot be
# seen through. This builds the wall as a grid of frames with real square holes, so
# the laundry and water inside are visible through the drum from the open side.
def drum_shell_mesh(name, radius, y0, y1, nseg=56, nz=20, hole=0.40, mat=None):
    verts, idx, faces = [], {}, []
    def V(co):
        k = (round(co[0], 6), round(co[1], 6), round(co[2], 6))
        if k in idx:
            return idx[k]
        idx[k] = len(verts)
        verts.append(co)
        return idx[k]
    for i in range(nseg):
        a0 = 2 * math.pi * i / nseg
        a1 = 2 * math.pi * (i + 1) / nseg
        for j in range(nz):
            b0 = y0 + (y1 - y0) * j / nz
            b1 = y0 + (y1 - y0) * (j + 1) / nz
            def P(u, v):
                a = a0 + (a1 - a0) * u
                # WHY the DC offset: the lattice is built in world axes, so it has to be
                # built around the drum centre. Built at the origin it rides the drum's
                # parenting half a metre off axis and swings out of the cabinet.
                return (DC.x + radius * math.cos(a), b0 + (b1 - b0) * v,
                        DC.z + radius * math.sin(a))
            def Q(u, v):
                return P(hole + u * (1 - 2 * hole), hole + v * (1 - 2 * hole))
            p00, p10, p11, p01 = P(0, 0), P(1, 0), P(1, 1), P(0, 1)
            q00, q10, q11, q01 = Q(0, 0), Q(1, 0), Q(1, 1), Q(0, 1)
            faces.append([V(p00), V(p10), V(q10), V(q00)])
            faces.append([V(p10), V(p11), V(q11), V(q10)])
            faces.append([V(p11), V(p01), V(q01), V(q11)])
            faces.append([V(p01), V(p00), V(q00), V(q01)])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    # WHY flat shading: smooth shading averaged the lattice into vertical ribs and the
    # holes vanished. Flat faces give every hole a lit rim and a dark inside.
    return finish(ob, 0.0, smooth=False)

shell = drum_shell_mesh('drum_shell', DR, DY0, DY1, mat=M_STEEL)
back = cyl('drum_back', (DC.x, DY1, DC.z), DR, 0.012, M_STEEL, axis='Y', verts=96, bev=0.004)
boss = cyl('drum_boss', (DC.x, DY1 + 0.025, DC.z), 0.055, 0.05, M_STEEL2, axis='Y', verts=32)
baffles = []
for i, ang in enumerate((90.0, 210.0, 330.0)):
    a = math.radians(ang)
    r = DR - 0.026
    b = box('baffle%d' % i,
            (DC.x + r * math.cos(a), (DY0 + DY1) / 2, DC.z + r * math.sin(a)),
            (0.052, DY1 - DY0 - 0.02, 0.012), M_STEEL2, bev=0.002)
    b.rotation_euler = (0, -a + math.pi / 2, 0)
    baffles.append(b)

# ---- laundry ------------------------------------------------------------
# Cloth, not ellipsoids. Three garments are subdivided planes driven by a Cloth
# modifier that collides with the drum shell, so they fold, drape and get dragged
# by the rotating drum. The sim is baked once to cloth_cache/ and loaded from disk
# on every later run, so a render never pays for it.
# WHY the fallback: a missing or half-written cache must never break a render, so
# when the cache is absent the scene falls back to the soft ellipsoids below.
CLOTH_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cloth_cache')
CACHE_OK = os.path.isdir(CLOTH_CACHE) and any(
    f.endswith('.bphys') for f in os.listdir(CLOTH_CACHE)) if os.path.isdir(CLOTH_CACHE) else False
# WHY no cache gate: the sim measures at ~137 ms/frame on one CPU core (240 frames
# in about 33 s), which is nothing next to a 20-90 s frame render, so it is cheaper
# to simulate during the render than to ship and load a bake. This Blender build
# does not write .bphys disk-cache files in background mode (measured), so a disk
# bake is not relied on. --bake-cloth still exists for a .blend sidecar if wanted.
USE_CLOTH = A.cloth >= 1
if A.bake_cloth:
    os.makedirs(CLOTH_CACHE, exist_ok=True)

clothes = []
if USE_CLOTH:
    # Collision proxies. WHY separate objects with flipped normals: Blender's
    # cloth collision pushes the cloth along the face normal, so a cylinder whose
    # normals point outward (the visible drum) shoves laundry that is inside it
    # further in instead of catching it. These proxies face inward.
    _cw = cyl('drum_coll_wall', (DC.x, (DY0 + DY1) / 2, DC.z), DR - 0.006,
              DY1 - DY0 - 0.01, M_STEEL, axis='Y', verts=48, caps='NOTHING', bev=0.0)
    _cb = cyl('drum_coll_back', (DC.x, DY1 - 0.008, DC.z), DR - 0.006, 0.004,
              M_STEEL, axis='Y', verts=48, bev=0.0)
    for cob in (_cw, _cb):
        activate(cob)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.flip_normals()
        bpy.ops.object.mode_set(mode='OBJECT')
        cob.modifiers.new('coll', 'COLLISION')
        cs = cob.collision
        cs.thickness_outer = 0.006
        cs.cloth_friction = 8.0
        cs.damping = 0.5
        cob.hide_render = True
        cob.parent = drum_root
        cob.matrix_parent_inverse = drum_root.matrix_world.inverted()
    for i in range(3):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=14, y_subdivisions=14,
                                        size=0.20, location=(DC.x + 0.02 * (i - 1),
                                                             DC.y + 0.05 * (i - 1),
                                                             DC.z + 0.02 + 0.03 * i))
        o = bpy.context.object
        o.name = 'garment%d' % i
        o.rotation_euler = (math.radians(12 * i), math.radians(8 * (i - 1)), math.radians(20 * i))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        o.data.materials.append(CLOTH[i + 1])
        cl = o.modifiers.new('cloth', 'CLOTH')
        cl.settings.quality = 6
        cl.settings.mass = 0.25
        cl.settings.air_damping = 1.2
        cl.settings.tension_stiffness = 12.0
        cl.settings.compression_stiffness = 12.0
        cl.settings.bending_stiffness = 0.35
        cl.collision_settings.collision_quality = 3
        cl.collision_settings.distance_min = 0.004
        pc = cl.point_cache
        pc.use_disk_cache = True
        pc.filepath = CLOTH_CACHE + os.sep
        clothes.append(o)
    if A.bake_cloth:
        sc.frame_start = 1
        sc.frame_end = A.bake_frames or F_END
        sc.frame_set(1)
        res = bpy.ops.ptcache.bake_all(bake=True)
        # flush the disk cache: this build only writes .bphys files on save
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(CLOTH_CACHE, 'bake_state.blend'))
        for g in clothes:
            pc = g.modifiers['cloth'].point_cache
            print('CACHE %s baked=%s frames=%s-%s path=%s' % (
                g.name, pc.is_baked, pc.frame_start, pc.frame_end, pc.filepath))
        print('BAKE RESULT %s -> %s' % (res, CLOTH_CACHE))
        sys.exit(0)

if not USE_CLOTH:
  # WHY folded blocks riding the drum instead of a cloth sim: measured, the sim flings
  # the garments about 30 m from the camera by frame 230, so the drum renders empty.
  # A ten-second phone clip needs a shape that reads as clothes turning over, not a
  # correct drape. These are folded garments parented to the drum, each with its own
  # small wobble on its own phase so they do not move as one welded block.
  GARMENTS = (
      # radius, angle deg, y, (w, d, h), cloth material index
      # WHY near the mouth and off the wall: at r = 0.13 the front lip of the drum
      # occluded every garment from the shot cameras (measured at frame 70: the sight
      # line to the garment passed within 1 mm of the drum rim). Near the mouth and
      # inside r = 0.10 they sit clear in the opening.
      (0.098, 20.0, -0.100, (0.170, 0.120, 0.055), 1),
      (0.104, 150.0, -0.055, (0.130, 0.100, 0.048), 2),
      (0.092, 265.0, -0.112, (0.180, 0.130, 0.060), 0),
  )
  for i, (r, ang, y, size, ci) in enumerate(GARMENTS):
      a = math.radians(ang)
      c = Vector((DC.x + r * math.cos(a), DC.y + y, DC.z + r * math.sin(a)))
      bpy.ops.mesh.primitive_cube_add(size=1.0, location=c)
      o = bpy.context.object
      o.name = 'garment%d' % i
      # WHY not size * 0.5: a size=1 cube already has an edge of 1, so halving it
      # again rendered every garment at half the intended size.
      o.scale = (size[0], size[1], size[2])
      bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
      bev = o.modifiers.new('bev', 'BEVEL')
      bev.width = 0.014
      bev.segments = 3
      sub = o.modifiers.new('sub', 'SUBSURF')
      sub.levels = 2
      sub.render_levels = 3
      # WHY a displace after the subsurf: a beveled box has a dead-straight silhouette
      # and a flat face, which is exactly why the garments read as slabs. A low-frequency
      # lump gives the outline a wobble and the face a soft break, so it reads as a folded
      # bundle of cloth rather than a block, without a cloth sim.
      _ct = bpy.data.textures.new('garment_lump%d' % i, 'CLOUDS')
      _ct.noise_scale = 0.055 + 0.012 * i
      _ct.noise_depth = 2
      _gd = o.modifiers.new('lump', 'DISPLACE')
      _gd.texture = _ct
      _gd.strength = 0.016
      _gd.mid_level = 0.5
      o.data.materials.append(CLOTH[ci])
      finish(o, 0.0)
      # lay the flat face against the drum wall: local X along the tangent
      base = (0.0, math.radians(-(90.0 + ang)), 0.0)
      ph = 1.1 * i
      for f in range(1, F_END + 1, 6):
          u = f / float(F_END)
          w = 2 * math.pi * (1.7 + 0.35 * i) * u + ph
          o.rotation_euler = (base[0] + 0.10 * math.sin(w * 1.3),
                              base[1],
                              base[2] + 0.12 * math.cos(w))
          o.keyframe_insert('rotation_euler', frame=f)
          o.location = c + Vector((0.006 * math.cos(w * 1.1), 0.004 * math.sin(w * 0.8),
                                   0.006 * math.sin(w)))
          o.keyframe_insert('location', frame=f)
      clothes.append(o)

  # drum pulley sits on the rear face, turns with the drum
pulley = cyl('drum_pulley', (DC.x, BELT_Y, DC.z), 0.145, 0.026, M_STEEL2, axis='Y', verts=64)
pulley_rim = torus('drum_pulley_rim', (DC.x, BELT_Y, DC.z), 0.145, 0.008, M_STEEL2)

for o in [shell, back, boss, lip, pulley, pulley_rim] + baffles + ([] if USE_CLOTH else clothes):
    o.parent = drum_root
    o.matrix_parent_inverse = drum_root.matrix_world.inverted()

# ---------------------------------------------------------------- water
# WHY a volume and not a sheet: the first version of this water was a single zero-thickness
# arc surface sitting on the drum wall, plus a flat grid 2 mm above the cabinet floor.
# Neither has a silhouette, so neither reads as a liquid at any sample count in any engine.
# Water in a front-loader is a mass with a free surface: it fills the bottom of the drum and
# the surface is the part you see move. So the cross-section here is the region between the
# drum wall and a free surface, extruded along the drum axis and capped at both ends.
#
# WHY the free surface is an arc and not a chord: a chord is a flat plane, and a flat plane
# reads as a sheet of glass however much noise sits on it - the silhouette stays a straight
# line and the waterline against the wall stays one clean curve. A real free surface in a
# spinning drum is a shallow bowl: it climbs the wall at both ends and dips in the middle, so
# the water is a crescent whose thickness goes to zero exactly where it meets the wall. That
# tapered tip is the part the eye reads as liquid, and it is the part noise cannot fake.
#
# WHY rotating this about the drum axis is safe: every wall-contact vertex is built at
# exactly the drum radius, so rotating the volume about the same axis slides those
# vertices along the wall instead of pushing them through it. That is what lets the
# free surface tilt and ride up one wall without the water escaping the machine, which
# is the failure the old tilt-and-bob version was working around.
WATER_R = 0.205
WATER_DEPTH = 0.075                 # waterline sits this far below the drum centre
WATER_SAG = 0.022                   # the free surface dips this far below that chord
def build_water():
    R = WATER_R
    t0 = math.acos(WATER_DEPTH / R)
    NA = 44                          # segments along the wall arc
    NC = 30                          # segments across the free surface
    ys = (-0.148, 0.148)             # front (mouth) and rear faces of the volume
    arc = [(R * math.sin(-t0 + 2 * t0 * i / NA), -R * math.cos(-t0 + 2 * t0 * i / NA))
           for i in range(NA + 1)]
    ax, az = arc[-1]
    bx, bz = arc[0]
    sag = WATER_SAG
    x0 = ax
    _a = (x0 * x0 - sag * sag) / (2.0 * sag)
    zc = az + _a                     # centre of the free-surface arc, above the water
    R2 = _a + sag
    def surf_z(x):
        return zc - math.sqrt(max(R2 * R2 - x * x, 0.0))
    surf = []
    for j in range(1, NC):
        x = ax + (bx - ax) * (j / float(NC))
        surf.append((x, surf_z(x)))
    loop = arc + surf                # closed crescent: wall arc, then the bowl back
    n = len(loop)
    verts, faces = [], []
    for y in ys:
        for (x, z) in loop:
            verts.append((x, y, z))
    for i in range(n):
        a, b = i, (i + 1) % n
        faces.append((a, b, b + n, a + n))
    faces.append(tuple(range(n))[::-1])
    faces.append(tuple(range(n, 2 * n)))
    me = bpy.data.meshes.new('water')
    me.from_pydata(verts, [], faces)
    me.validate()
    ob = bpy.data.objects.new('water_surface', me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(M_WATER)
    ob.location = (DC.x, DC.y, DC.z)
    # the free-surface vertices get their own group so the ripple only moves the water
    # you can see and leaves the wall contact exactly on the wall
    vg = ob.vertex_groups.new(name='surf')
    surf_idx = [k * n + i for k in (0, 1) for i in range(NA + 1, n)]
    vg.add(surf_idx, 1.0, 'REPLACE')
    # the front rim of the free surface is the waterline at the drum mouth: the one place
    # the water ends in open air rather than against the wall
    vg_m = ob.vertex_groups.new(name='mouth')
    vg_m.add([i for i in range(NA + 1, n)], 1.0, 'REPLACE')
    _rt = bpy.data.textures.new('ripple', 'CLOUDS')
    _rt.noise_scale = 0.052
    _rt.noise_depth = 2
    _dm = ob.modifiers.new('disp', 'DISPLACE')
    _dm.texture = _rt
    _dm.texture_coords = 'OBJECT'
    _dm.strength = 0.048
    _dm.mid_level = 0.5
    _dm.vertex_group = 'surf'
    ripple_null = bpy.data.objects.new('ripple_null', None)
    bpy.context.collection.objects.link(ripple_null)
    ripple_null.location = (DC.x, DC.y, DC.z)
    _dm.texture_coords_object = ripple_null
    # WHY the travel is a whole number of noise periods: 24 x 0.052 m is exactly 24 periods of
    # the ripple texture, so frame 240 lands on frame 1 and the clip loops. It is also 5.2 mm of
    # surface travel per frame, which at 24 fps is the difference between a surface that visibly
    # moves between consecutive frames and one that is frozen while the drum spins 18.75 degrees
    # around it. The old 0.175 m over the clip was 0.7 mm per frame: invisible.
    for f, v in ((1, 0.0), (F_END, 24.0)):
        ripple_null.location = (DC.x + v * 0.052, DC.y, DC.z + v * 0.036)
        ripple_null.keyframe_insert('location', frame=f)
    # WHY a second, much coarser displacement: the fine ripple breaks up the surface
    # but leaves the waterline against the drum wall a clean curve, which is what reads
    # as a solid. A broad swell moves the whole surface up and down and drags the
    # contact line with it, so the silhouette itself changes shape over the clip.
    _st = bpy.data.textures.new('swell', 'CLOUDS')
    _st.noise_scale = 0.24
    _st.noise_depth = 1
    _sm = ob.modifiers.new('swell', 'DISPLACE')
    _sm.texture = _st
    _sm.texture_coords = 'OBJECT'
    _sm.strength = 0.038
    _sm.mid_level = 0.45
    _sm.vertex_group = 'surf'
    swell_null = bpy.data.objects.new('swell_null', None)
    bpy.context.collection.objects.link(swell_null)
    swell_null.location = (DC.x, DC.y, DC.z)
    _sm.texture_coords_object = swell_null
    # 5 whole periods of the swell texture (0.24 m) over the clip: 5 mm per frame, and it loops.
    for f, v in ((1, 0.0), (F_END, 5.0)):
        swell_null.location = (DC.x + 0.12 * v, DC.y - 0.18 * v, DC.z + 0.04 * v)
        swell_null.keyframe_insert('location', frame=f)
    # WHY a third, finer displacement on the front rim only: a clean arc where the surface
    # ends in open air reads as a cut edge, not as water. This breaks the mouth rim into
    # beads and notches while the wall contact at the sides is untouched, so the water
    # still ends exactly on the wall.
    _mt = bpy.data.textures.new('mouthbreak', 'CLOUDS')
    _mt.noise_scale = 0.021
    _mt.noise_depth = 2
    _mm = ob.modifiers.new('mouthbreak', 'DISPLACE')
    _mm.texture = _mt
    _mm.texture_coords = 'OBJECT'
    _mm.strength = 0.018
    _mm.mid_level = 0.42
    _mm.vertex_group = 'mouth'
    mouth_null = bpy.data.objects.new('mouth_null', None)
    bpy.context.collection.objects.link(mouth_null)
    mouth_null.location = (DC.x, DC.y - 0.148, DC.z)
    _mm.texture_coords_object = mouth_null
    for f, v in ((1, 0.0), (F_END, 3.4)):
        mouth_null.location = (DC.x + v * 0.026, DC.y - 0.148, DC.z + v * 0.011)
        mouth_null.keyframe_insert('location', frame=f)
    return finish(ob, 0.0, smooth=True)

water = build_water()

# WHY beads on the mouth lip: a breaking waterline is not only a shape in the surface, it is
# water letting go of the lip. Five beads on a staggered cycle sit on the front rim and drop
# away, which is what makes the mouth read as wet rather than as a window onto a shape.
for i in range(5):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0042 + 0.0011 * (i % 3), segments=10,
                                        ring_count=6,
                                        location=(DC.x - 0.12 + 0.06 * i, -0.150, WATER_Z))
    b = bpy.context.object
    b.name = 'lipbead%d' % i
    b.data.materials.append(M_STREAM)
    _period, _phase = 12.0, i * 12.0 / 5.0
    _k = 0
    while True:
        f0 = 92 + _phase + _k * _period
        if f0 > F_END:
            break
        for f, t in ((f0, 0.0), (f0 + 5, 0.55), (f0 + 9, 1.0)):
            if f > F_END:
                continue
            b.location = (DC.x - 0.12 + 0.06 * i, -0.150 - 0.030 * t, WATER_Z - 0.055 * t * t)
            b.keyframe_insert('location', frame=f)
            _sc = 1.0 if 0 < t < 1.0 else 0.001
            b.scale = (_sc, _sc, _sc)
            b.keyframe_insert('scale', frame=f)
        _k += 1

# ---- water motion -------------------------------------------------------
# WHY the tilt has a constant part as well as an oscillating part: the drum drags the water
# up the wall it is lifting, so the crescent leans on that side for the whole clip, and the
# two sines are the slosh around that lean. Before this the tilt averaged zero, so the water
# rocked about the bottom of the drum and never climbed anything - the waterline stayed a
# clean horizontal curve, which is exactly what made it read as a sheet rather than a mass.
# The drum turns 8 times over the clip in -Y, which lifts the +X wall, and rotation about +Y
# lowers +X for a positive angle, so the lean is negative in index 1.
# Periods are whole numbers of cycles over the clip so frame 240 lands back on frame 1.
for f in range(1, F_END + 1, 4):
    u = (f - 1) / float(F_END - 1)
    # WHY an 8-cycle term: the drum turns 8 times over the clip, so the slosh the drum drives has
    # 8 cycles too. At 24 fps that is a visible lean change every frame, where the 3- and 7-cycle
    # terms moved the surface by a fraction of a degree per frame.
    tilt = -math.radians(11.0) \
         + math.radians(4.0) * math.sin(2 * math.pi * (8.0 * u)) \
         + math.radians(6.0) * math.sin(2 * math.pi * (3.0 * u)) \
         + math.radians(2.2) * math.sin(2 * math.pi * (7.0 * u) + 0.7)
    water.rotation_euler = (0.0, tilt, 0.0)
    water.keyframe_insert('rotation_euler', index=1, frame=f)
    water.location = (DC.x, DC.y, DC.z + 0.0018 * math.sin(2 * math.pi * (5.0 * u)))
    water.keyframe_insert('location', frame=f)

# WHY droplets as well as the jet: a bevel curve alone reads as a rod. Eight drops
# on a staggered 9-frame cycle break the jet up and read as falling water.
DZ0, DZ1 = 0.700, WATER_Z + 0.012
for i in range(8):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0055 + 0.0015 * (i % 3), segments=10,
                                        ring_count=6, location=(0.01, -0.08, DZ0))
    d = bpy.context.object
    d.name = 'drop%d' % i
    d.data.materials.append(M_STREAM)
    period, phase = 9.0, i * 9.0 / 8.0
    k = 0
    while True:
        f0 = 46 + phase + k * period
        if f0 > F_END:
            break
        for f, t in ((f0, 0.0), (f0 + 4, 0.62), (f0 + 6, 1.0)):
            if f > F_END:
                continue
            d.location = (0.012 - 0.004 * t, -0.082 + 0.006 * t, DZ0 + (DZ1 - DZ0) * (t * t))
            d.keyframe_insert('location', frame=f)
            sc_ = 1.0 if 0 < t < 1.0 else 0.001
            d.scale = (sc_, sc_, sc_)
            d.keyframe_insert('scale', frame=f)
        k += 1

# splash ring at the impact point, pulsing on the same 9-frame cycle
bpy.ops.mesh.primitive_torus_add(location=(0.008, -0.076, WATER_Z + 0.004),
                                 major_radius=0.012, minor_radius=0.0022,
                                 major_segments=24, minor_segments=6)
splash = bpy.context.object
splash.name = 'splash'
splash.data.materials.append(M_STREAM)
for k in range(0, 22):
    f0 = 46 + k * 9
    if f0 > F_END:
        break
    for f, v in ((f0, 0.15), (f0 + 4, 1.0), (f0 + 8, 0.2)):
        if f > F_END:
            continue
        splash.scale = (v, v, 1.0)
        splash.keyframe_insert('scale', frame=f)


# ---------------------------------------------------------------- motor + belt
motor_root = bpy.data.objects.new('motor_root', None)
bpy.context.collection.objects.link(motor_root)
MC = Vector((0.185, BELT_Y, 0.160))
motor_root.location = MC
m_body = cyl('motor_body', MC, 0.052, 0.13, M_MOTOR, axis='Y', verts=40)
m_fins = []
for i in range(5):
    m_fins.append(cyl('fin%d' % i, (MC.x, MC.y - 0.05 + i * 0.026, MC.z), 0.062, 0.006, M_MOTOR,
                      axis='Y', verts=40, bev=0.001))
m_pul = cyl('motor_pulley', (MC.x, BELT_Y, MC.z), 0.034, 0.024, M_STEEL2, axis='Y', verts=40)
m_pul2 = torus('motor_pulley_rim', (MC.x, BELT_Y, MC.z), 0.034, 0.006, M_STEEL2)
for o in [m_body, m_pul, m_pul2] + m_fins:
    o.parent = motor_root
    o.matrix_parent_inverse = motor_root.matrix_world.inverted()

# belt: convex hull of the two pulleys in the XZ plane at y=0.225
def belt_mesh():
    pts = []
    for c, r in ((Vector((DC.x, DC.z)), 0.145), (Vector((MC.x, MC.z)), 0.034)):
        for i in range(64):
            a = 2 * math.pi * i / 64
            pts.append((c.x + r * math.cos(a), c.y + r * math.sin(a)))
    pts = sorted(set(pts))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    y0, y1 = BELT_Y - 0.013, BELT_Y + 0.013
    verts, faces = [], []
    n = len(hull)
    for (x, z) in hull:
        verts.append((x, y0, z))
    for (x, z) in hull:
        verts.append((x, y1, z))
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    me = bpy.data.meshes.new('belt')
    me.from_pydata(verts, [], faces)
    me.validate()
    ob = bpy.data.objects.new('belt', me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(M_BELT)
    sol = ob.modifiers.new('sol', 'SOLIDIFY')
    sol.thickness = 0.007
    sol.offset = 0.0
    return finish(ob, 0.0, smooth=True)

belt = belt_mesh()

# ---------------------------------------------------------------- water pipe + stream
# WHY the inlet is off-centre and thin: at 15 mm radius running down the axis of the
# bore, the jet read as a pale stick with a hard vertical edge through the middle of the
# frame, competing with the water. Thin it and move it left so the centre stays clear.
pipe = cyl('nozzle', (-0.062, -0.10, 0.700), 0.009, 0.07, M_STEEL2, axis='Z', verts=20)
cu = bpy.data.curves.new('stream', 'CURVE')
cu.dimensions = '3D'
cu.resolution_u = 12
cu.bevel_depth = 0.006
cu.bevel_resolution = 3
cu.use_fill_caps = True
cu.bevel_factor_mapping_end = 'SPLINE'
sp = cu.splines.new('BEZIER')
sp.bezier_points.add(2)
for bp, co in zip(sp.bezier_points, [(-0.062, -0.10, 0.665),
                                     (-0.070, -0.082, 0.53),
                                     (-0.055, -0.062, WATER_Z + 0.02)]):
    bp.co = co
    bp.handle_left_type = 'AUTO'
    bp.handle_right_type = 'AUTO'
stream = bpy.data.objects.new('stream', cu)
bpy.context.collection.objects.link(stream)
cu.materials.append(M_STREAM)

# interior lamp so the drum cavity reads through the glass
bpy.ops.object.light_add(type='POINT', location=(DC.x, DC.y - 0.02, DC.z + 0.05))
pl = bpy.context.object
pl.name = 'drum_light'
pl.data.energy = 5.0
pl.data.shadow_soft_size = 0.06
pl.data.use_shadow = False
bpy.ops.object.light_add(type='POINT', location=(DC.x, DC.y + 0.07, DC.z - 0.05))
pf = bpy.context.object
pf.name = 'drum_fill'
pf.data.energy = 2.5
pf.data.shadow_soft_size = 0.10
pf.data.use_shadow = False
# WHY a third interior light: the specular streak on the water has to survive the whole
# clip, not just the frame I happened to look at, and a small dedicated lamp above the
# waterline keeps a highlight on the surface from every camera in the shot list.
bpy.ops.object.light_add(type='POINT', location=(DC.x - 0.04, DC.y - 0.06, DC.z + 0.165))
pg = bpy.context.object
pg.name = 'water_glint'
pg.data.energy = 7.0
pg.data.shadow_soft_size = 0.11
pg.data.use_shadow = False

# ---------------------------------------------------------------- floor
bpy.ops.mesh.primitive_plane_add(size=24, location=(0, 0, 0))
floor = bpy.context.object
floor.name = 'floor'
fnt = M_FLOOR.node_tree
fp = fnt.nodes['Principled BSDF']
ftc = fnt.nodes.new('ShaderNodeTexCoord')
fmp = fnt.nodes.new('ShaderNodeMapping')
fmp.inputs['Scale'].default_value = (0.85, 0.85, 1.0)
fgr = fnt.nodes.new('ShaderNodeTexGradient')
fgr.gradient_type = 'RADIAL'
frmp = fnt.nodes.new('ShaderNodeValToRGB')
frmp.color_ramp.elements[0].position = 0.10
frmp.color_ramp.elements[0].color = (0.035, 0.035, 0.042, 1)
frmp.color_ramp.elements[1].position = 0.85
frmp.color_ramp.elements[1].color = (0.20, 0.21, 0.24, 1)
fnt.links.new(ftc.outputs['Object'], fmp.inputs['Vector'])
fnt.links.new(fmp.outputs['Vector'], fgr.inputs['Vector'])
fnt.links.new(fgr.outputs['Fac'], frmp.inputs['Fac'])
fnt.links.new(frmp.outputs['Color'], fp.inputs['Base Color'])
floor.data.materials.append(M_FLOOR)

# fake soft contact shadow disabled
if False:
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0.02, 0.0015))
    csh = bpy.context.object
    csh.name = 'contact_shadow'

# ---------------------------------------------------------------- lights
def area(name, loc, size, energy, target=(0, 0, 0.45), color=(1, 1, 1), sres=0.004, soft=None):
    # sres: shadow_maximum_resolution in metres per shadow texel. Smaller = sharper.
    # A crisp key shadow is what reads as a cast shadow; soft fills stay coarse.
    bpy.ops.object.light_add(type='AREA', location=loc)
    L = bpy.context.object
    L.name = name
    L.data.size = size
    L.data.energy = energy
    L.data.color = color
    try:
        L.data.shadow_maximum_resolution = sres
        if soft is not None:
            L.data.shadow_softness_factor = soft
    except Exception:
        pass
    d = Vector(target) - Vector(loc)
    L.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return L

area('key', (1.5, -1.8, 2.1), 1.1, 150, color=(1.0, 0.96, 0.90), sres=0.003)
area('rim', (-0.7, 1.7, 1.5), 1.4, 320, color=(0.78, 0.88, 1.0), sres=0.02)
area('fill', (-1.9, -1.6, 0.9), 3.0, 45, sres=0.02)
area('rear', (1.5, 1.5, 1.2), 1.6, 150, target=(0, 0.15, 0.30), sres=0.006)

# world: screen-space vertical gradient
wd = bpy.data.worlds.new('W')
sc.world = wd
wd.use_nodes = True
nt = wd.node_tree
bg = nt.nodes['Background']
tc = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
ramp = nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.15
ramp.color_ramp.elements[0].color = (0.035, 0.040, 0.050, 1)
ramp.color_ramp.elements[1].position = 0.95
ramp.color_ramp.elements[1].color = (0.075, 0.085, 0.110, 1)
nt.links.new(tc.outputs['Window'], sep.inputs['Vector'])
nt.links.new(sep.outputs['Y'], ramp.inputs['Fac'])
nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 0.75

# ---------------------------------------------------------------- camera
# ---- shot list ----------------------------------------------------------
# WHY five cameras with a marker per shot: the reference re-frames for every part
# it explains, so the camera is a function of which component is being introduced,
# not one move over the whole clip. Each shot pushes slowly and drifts, and the
# last shot ends on exactly the first shot's camera and target so the clip loops
# on its own opening frame.
LOOP_CAM = (1.12, -1.52, 0.84)
LOOP_TGT = (0.0, 0.02, 0.46)
SHOTS = [
    dict(name='S1_shell', f0=1, f1=40,
         cam0=LOOP_CAM, cam1=(1.24, -1.02, 0.66),
         tgt0=LOOP_TGT, tgt1=(0.0, 0.02, 0.44)),
    dict(name='S2_drum', f0=41, f1=96,
         cam0=(0.92, -1.18, 0.60), cam1=(1.10, -1.02, 0.58),
         tgt0=(0.0, 0.00, 0.48), tgt1=(0.02, 0.02, 0.47)),
    # WHY this shot now sits almost on the drum axis: the first proof framed every
    # shot from the front-left at 40 to 50 degrees off the bore, so the drum mouth was
    # a sliver and the water inside it could not be seen at all. Looking down the bore
    # is the only framing where the water and the garments are the subject.
    # WHY this shot moved in to the door: at 1.05 m the water filled a quarter of the bore and
    # its ripples were about 10 px at phone size, which is below what an eye can read as motion.
    # The camera now sits 0.12 m in front of the glass and just above the water plane, so the
    # surface fills most of the frame and the same ripple is three to four times the size.
    dict(name='S3_water', f0=97, f1=144,
         cam0=(0.06, -0.62, 0.60), cam1=(0.04, -0.60, 0.585),
         tgt0=(0.00, 0.02, 0.425), tgt1=(0.00, 0.02, 0.420)),
    dict(name='S4_drive', f0=145, f1=186,
         cam0=(0.52, 1.85, 0.60), cam1=(0.47, 1.70, 0.52),
         tgt0=(0.06, 0.19, 0.34), tgt1=(0.06, 0.19, 0.30)),
    dict(name='S5_running', f0=187, f1=240,
         cam0=(1.02, -1.40, 0.72), cam1=LOOP_CAM,
         tgt0=(0.0, 0.02, 0.44), tgt1=LOOP_TGT),
]

def make_cam(name, loc, target, lens=38):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.dof.use_dof = True
    cd.dof.focus_distance = 2.0
    cd.dof.aperture_fstop = 4.0
    ob = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    tg = bpy.data.objects.new(name + '_target', None)
    bpy.context.collection.objects.link(tg)
    tg.location = target
    con = ob.constraints.new('TRACK_TO')
    con.target = tg
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    return ob, tg

SHOT_CAMS = []
for sh in SHOTS:
    c, t = make_cam(sh['name'], sh['cam0'], sh['tgt0'])
    c.location = sh['cam0']
    c.keyframe_insert('location', frame=sh['f0'])
    t.location = sh['tgt0']
    t.keyframe_insert('location', frame=sh['f0'])
    c.location = sh['cam1']
    c.keyframe_insert('location', frame=sh['f1'])
    t.location = sh['tgt1']
    t.keyframe_insert('location', frame=sh['f1'])
    SHOT_CAMS.append(c)

sc.camera = SHOT_CAMS[0]
for sh, c in zip(SHOTS, SHOT_CAMS):
    mk = sc.timeline_markers.new(sh['name'], frame=sh['f0'])
    mk.camera = c

# ---------------------------------------------------------------- build sequence
# WHY no scale-in on the drum: it used to grow from 0.001 over frames 24-32, which
# left S1 (frames 1-40) with an empty cavity and made the unparented water look like
# a sheet hanging in the cabinet. It also broke the loop, since frame 1 and frame 240
# have to match. The drum is full size from frame 1.
drum_root.scale = (1.0, 1.0, 1.0)
key_scale(motor_root, [(1, 0.001), (77, 0.001), (85, 1.0)])
for f, v in ((1, 0.0005), (52, 0.0005), (68, 1.0)):
    water.scale = (v, v, v)
    water.keyframe_insert('scale', frame=f)
key_scale(belt, [(1, 0.001), (77, 0.001), (85, 1.0)])
key_scale(pipe, [(1, 0.001), (44, 0.001), (50, 1.0)])
for f, v in ((1, 0.0), (44, 0.0), (52, 1.0)):
    cu.bevel_factor_end = v
    cu.keyframe_insert('bevel_factor_end', frame=f)

# spin: drum ~0.85 rev/s, constant from frame 1
# WHY from frame 1 and not from 88: the static proof held the drum still for the
# first 3.7 s, which is most of a short clip, and a still drum is the single biggest
# reason the clip read as a photograph of a machine rather than a working one.
# WHY an integer number of turns: the clip is meant to loop, so the drum must come
# back to the same angle at frame 240 as at frame 1. 8 turns over the whole clip
# is about 75 rpm, a plausible wash speed, and lands exactly on 2*pi*8.
d0, d1 = 1, F_END
TURNS_DRUM = 8.0
v_drum = 2 * math.pi * TURNS_DRUM / (d1 - d0)
BELT_RATIO = 0.145 / 0.034
for f, rot in ((d0, 0.0), (d1, -v_drum * (d1 - d0))):
    drum_root.rotation_euler = (0, rot, 0)
    drum_root.keyframe_insert('rotation_euler', index=1, frame=f)
for f, rot in ((d0, 0.0), (d1, -v_drum * BELT_RATIO * (d1 - d0))):
    motor_root.rotation_euler = (0, rot, 0)
    motor_root.keyframe_insert('rotation_euler', index=1, frame=f)
# belt has no ribs to animate; it is carried by the pulleys

# linear interpolation on the spin so speed is constant
for ob in (drum_root, motor_root):
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'

# ---------------------------------------------------------------- render settings
sc.render.resolution_x = RX
sc.render.resolution_y = RY
sc.render.resolution_percentage = 100
if A.engine == 'cycles':
    # WHY cycles exists here at all: only to price the water question. EEVEE cannot
    # refract through the glass door and the water surface at once, so if water has to
    # look right, this is the engine that would do it, and the cost decides the plan.
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = A.samples
    try:
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    try:
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.adaptive_threshold = 0.05
    except Exception:
        pass
else:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
ee = sc.eevee
ee.taa_render_samples = A.samples
try:
    ee.use_raytracing = bool(A.raytrace)
except Exception:
    pass
try:
    ee.use_shadows = (A.shadow > 0)
    # 2 rays / 8 steps: softer, less banded soft shadows. Costs render time and
    # shadow-map memory, which is why the sandbox needed --shadow 0 (UNTESTED on
    # this box: with shadows on it OOMs on frame 2 at 2 GB).
    ee.shadow_ray_count = 2
    ee.shadow_step_count = 8
except Exception:
    pass
if A.shadow < 2:
    for L in bpy.data.lights:
        L.use_shadow = (A.shadow == 1 and L.name == 'key')
for L in bpy.data.lights:
    try:
        L.data.shadow_maximum_resolution = 0.02
    except Exception:
        pass
sc.render.use_motion_blur = bool(A.mblur)
try:
    ee.motion_blur_steps = 1
except Exception:
    pass
sc.view_settings.view_transform = 'AgX'
try:
    sc.view_settings.look = 'AgX - Punchy'
except Exception:
    pass
sc.view_settings.exposure = A.exposure - 0.35
sc.render.film_transparent = False
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 40
sc.frame_start = A.start
sc.frame_end = A.end
sc.render.filepath = A.out

# WHY a compositor node and not a render setting: EEVEE Next in 4.2 exposes no
# denoise toggle at all (checked against the build: the eevee RNA has taa_samples,
# sss_samples, volumetric samples and bokeh_denoise_fac, and nothing else). The only
# denoiser reachable from EEVEE is OpenImageDenoise as a compositor node, which
# denoises the finished frame as an image. It has no normals or albedo to work from
# unless they are passed in, so it is a weaker denoise than Cycles' own OIDN pass.
if A.denoise:
    sc.use_nodes = True
    nt = sc.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    _rl = nt.nodes.new('CompositorNodeRLayers')
    _dn = nt.nodes.new('CompositorNodeDenoise')
    _cp = nt.nodes.new('CompositorNodeComposite')
    for attr, val in (('prefilter', 'ACCURATE'), ('use_denoising_prefilter', True)):
        try:
            setattr(_dn, attr, val)
        except Exception:
            pass
    nt.links.new(_rl.outputs['Image'], _dn.inputs['Image'])
    nt.links.new(_dn.outputs['Image'], _cp.inputs['Image'])
    print('DENOISE on, node=%s' % _dn.bl_idname)

if A.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=A.save_blend)

if A.probe_shots:
    for f in (1, 40, 41, 96, 97, 144, 145, 186, 187, 240):
        sc.frame_set(f)
        c = sc.camera
        print('SHOT f%03d cam=%s loc=(%.2f,%.2f,%.2f)' % (f, c.name, c.location.x,
              c.location.y, c.location.z))
    sys.exit(0)

if A.probe_near == 1:
    from mathutils import Vector
    sc.frame_set(A.probe_frame)
    cam = sc.camera
    M = cam.matrix_world.copy()
    inv = M.inverted()
    rows = []
    for o in bpy.data.objects:
        if o.type in ('CAMERA', 'EMPTY', 'LIGHT'):
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        ctr = sum(bb, Vector()) / 8.0
        d = (ctr - M.translation).length
        l = inv @ ctr
        rows.append((d, o.name, tuple(round(v, 2) for v in o.dimensions),
                     round(-l.z, 2), round(l.x, 2), round(l.y, 2)))
    rows.sort()
    print('NEAR frame %d cam=%s' % (A.probe_frame, cam.name))
    for r in rows[:12]:
        print('NEAR d=%.2f %-20s dims=%s depth=%.2f x=%.2f y=%.2f' % r)
    print('FAR top:')
    for r in rows[-8:]:
        print('FAR d=%.2f %-20s dims=%s depth=%.2f x=%.2f y=%.2f' % r)
    print('BIG:')
    for o in bpy.data.objects:
        if o.type in ('CAMERA', 'EMPTY', 'LIGHT'):
            continue
        if max(o.dimensions) > 0.9:
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            ctr = sum(bb, Vector()) / 8.0
            print('BIG %-20s dims=%s centre=(%.2f,%.2f,%.2f)' % (
                o.name, tuple(round(v, 2) for v in o.dimensions), ctr.x, ctr.y, ctr.z))
    sys.exit(0)

if A.probe_near == 2:
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view as w2c
    sc.frame_set(A.probe_frame)
    cam = sc.camera
    print('PROJ frame %d cam=%s' % (A.probe_frame, cam.name))
    _rows = []
    for o in bpy.data.objects:
        if o.type in ('CAMERA', 'EMPTY', 'LIGHT'):
            continue
        pts = []
        for c in o.bound_box:
            p = w2c(sc, cam, o.matrix_world @ Vector(c))
            pts.append(p)
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        front = any(p.z > 0 for p in pts)
        if not front:
            continue
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        # top-centre band of the frame, normalized 0..1 with y up
        _rows.append((y1, o.name, x0, x1, y0, min(p.z for p in pts), max(p.z for p in pts),
                      tuple(round(v, 2) for v in o.dimensions)))
    _rows.sort(reverse=True)
    for y1, nm, x0, x1, y0, z0, z1, dm in _rows[:14]:
        print('PROJ %-20s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f dims=%s' % (nm, x0, x1, y0, y1, z0, z1, dm))
    sys.exit(0)

if A.probe_near == 3:
    sc.frame_set(A.probe_frame)
    names = ('drum_root', 'drum_shell', 'drum_back', 'drum_boss', 'lip', 'bezel',
             'baffle1', 'drum_pulley', 'drum_coll_wall', 'drum_coll_back',
             'garment0', 'garment1', 'garment2', 'pool', 'splash', 'motor_root')
    print('XFORM frame %d' % A.probe_frame)
    for nm in names:
        o = bpy.data.objects.get(nm)
        if o is None:
            print('XFORM %-16s MISSING' % nm)
            continue
        L = o.matrix_world.translation
        print('XFORM %-16s parent=%-14s world=(%.3f, %.3f, %.3f) scale=%s' % (
            nm, (o.parent.name if o.parent else '-'), L.x, L.y, L.z,
            tuple(round(v, 3) for v in o.matrix_world.to_scale())))
    sys.exit(0)

if A.probe_near == 4:
    from mathutils import Vector
    sc.frame_set(A.probe_frame)
    for nm in ('water', 'water_surface', 'drum_shell', 'splash'):
        o = bpy.data.objects.get(nm)
        if not o:
            print('BOX %s MISSING' % nm); continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        print('BOX %-14s x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f' % (
            nm, min(v.x for v in bb), max(v.x for v in bb),
            min(v.y for v in bb), max(v.y for v in bb),
            min(v.z for v in bb), max(v.z for v in bb)))
    print('BOX WATER_Z=%.3f DC=(%.3f,%.3f,%.3f) DR=%.3f' % (WATER_Z, DC.x, DC.y, DC.z, DR))
    sys.exit(0)

if A.probe_near == 5:
    from mathutils import Vector
    for f in (1, 20, 70, 230):
        sc.frame_set(f)
        for i in range(3):
            o = bpy.data.objects.get('garment%d' % i)
            if not o:
                print('GAR f%03d %d MISSING' % (f, i)); continue
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            ctr = sum(bb, Vector()) / 8.0
            print('GAR f%03d garment%d c=(%.3f,%.3f,%.3f) hide=%s r=%.3f' % (
                f, i, ctr.x, ctr.y, ctr.z, o.hide_render,
                math.hypot(ctr.x - DC.x, ctr.z - DC.z)))
    sys.exit(0)

if A.probe_near == 6:
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view as w2c
    for f in (20, 70, 230):
        sc.frame_set(f)
        cam = sc.camera
        print('PRJ frame %d cam=%s' % (f, cam.name))
        for nm in ('garment0', 'garment1', 'garment2', 'water_surface', 'drum_back'):
            o = bpy.data.objects.get(nm)
            if not o:
                print('PRJ %s MISSING' % nm); continue
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            ctr = sum(bb, Vector()) / 8.0
            pr = w2c(sc, cam, ctr)
            print('PRJ %-14s ndc x=%.2f y=%.2f depth=%.2f dims=%s' % (
                nm, pr.x, pr.y, pr.z, tuple(round(v, 3) for v in o.dimensions)))
    sys.exit(0)

if A.probe_near == 7:
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view as w2c
    sc.frame_set(A.probe_frame)
    cam = sc.camera
    names = ('motor', 'motor_pulley', 'motor_pulley_rim', 'belt', 'drum_pulley',
             'drum_pulley_rim', 'drum_coll_wall', 'drum_coll_back', 'motor_root')
    print('DRIVE frame %d cam=%s' % (A.probe_frame, cam.name))
    for nm in names:
        o = bpy.data.objects.get(nm)
        if not o:
            print('DRIVE %-18s MISSING' % nm); continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        ctr = sum(bb, Vector()) / 8.0
        pr = w2c(sc, cam, ctr)
        print('DRIVE %-18s ndc x=%.2f y=%.2f depth=%.2f dims=%s hide=%s mat=%s' % (
            nm, pr.x, pr.y, pr.z, tuple(round(v, 3) for v in o.dimensions),
            o.hide_render, (o.data.materials[0].name if o.type == 'MESH' and o.data.materials else '-')))
    sys.exit(0)

if A.probe_water:
    for f in (100, 112, 124, 136):
        sc.frame_set(f)
        ev = water.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        zs = [v.co.z for v in me.vertices]
        print('WATER f%03d surf z %.4f..%.4f spread %.4f splash %.2f' % (
            f, min(zs), max(zs), max(zs) - min(zs), splash.scale.x))
        ev.to_mesh_clear()
    sys.exit(0)

if A.probe_cloth:
    import time
    sc.frame_set(1)
    t0 = time.time()
    prev = None
    for f in range(1, (A.bake_frames or F_END) + 1):
        sc.frame_set(f)
        if f in (1, 30, 60, 120, 240):
            g = clothes[0]
            ev = g.evaluated_get(bpy.context.evaluated_depsgraph_get())
            me = ev.to_mesh()
            zs = [v.co.z for v in me.vertices]
            print('PROBE f%03d garment0 z %.4f..%.4f nverts %d' % (f, min(zs), max(zs), len(zs)))
            prev = sum(zs) / len(zs)
            ev.to_mesh_clear()
    print('PROBE sim %d frames in %.1f s' % (F_END, time.time() - t0))
    sys.exit(0)

if A.build_only:
    print('BUILD OK objects=%d' % len(bpy.data.objects))
    sys.exit(0)
elif A.stills:
    # WHY step one frame at a time: there is no cloth bake, so jumping straight to
    # a late frame renders unsimulated laundry. Stepping costs 82 ms per frame.
    _cur = 1
    sc.frame_set(1)
    for fr in [int(v) for v in A.stills.split(',')]:
        while _cur < fr:
            _cur += 1
            sc.frame_set(_cur)
        sc.frame_set(fr)
        sc.render.filepath = A.out + '%04d' % fr
        bpy.ops.render.render(write_still=True)
        print('STILL %d -> %s' % (fr, sc.render.filepath))
elif A.frame:
    sc.frame_set(A.frame)
    sc.render.filepath = A.out + '%04d' % A.frame
    bpy.ops.render.render(write_still=True)
    print('STILL %d -> %s' % (A.frame, sc.render.filepath))
else:
    bpy.ops.render.render(animation=True)
    print('DONE frames %d-%d' % (A.start, A.end))
