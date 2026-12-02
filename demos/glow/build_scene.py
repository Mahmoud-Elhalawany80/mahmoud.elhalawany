# GLOW - a 20 second short, built entirely from code in Blender 4.5 (Cycles).
# Everything here is procedural: meshes, materials, rigs, animation, lights, cameras.
# Run:  blender -b -P build_scene.py -- out.blend
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Quaternion, Euler, noise

D = bpy.data
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
FPS, NF = 24, 480
sc.render.fps = FPS
sc.frame_start, sc.frame_end = 1, NF
FRAMES = list(range(1, NF + 1))
rng = random.Random(11)

# ---------------------------------------------------------------- utilities
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def smooth(t): t = clamp(t); return t * t * (3 - 2 * t)
def V(*a): return Vector(a[0]) if len(a) == 1 else Vector(a)
def rad(d): return math.radians(d)

def pchip(keys):
    """Monotone cubic through (frame, value) keys: natural eases, no overshoot."""
    keys = sorted(keys)
    xs = [k[0] for k in keys]; ys = [k[1] for k in keys]; n = len(xs)
    if n == 1: return lambda f: ys[0]
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        lo, hi = 0, n - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] <= x: lo = mid
            else: hi = mid
        i = lo; t = (x - xs[i]) / h[i]; t2 = t * t; t3 = t2 * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
                + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1])
    return f

def n1(x, seed=0.0):
    return noise.noise(V(x, seed * 7.31 + 0.5, seed * 3.17 + 0.25))

def fbm(p, octaves=4):
    s, a, f = 0.0, 1.0, 1.0
    for _ in range(octaves):
        s += a * noise.noise(p * f); a *= 0.5; f *= 2.0
    return s

def link(ob, coll=None):
    (coll or sc.collection).objects.link(ob); return ob

def new_coll(name, parent=None):
    c = D.collections.new(name); (parent or sc.collection).children.link(c); return c

def mesh_obj(name, verts, faces, coll=None, smooth_shade=True):
    me = D.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if smooth_shade: me.shade_smooth()
    return link(D.objects.new(name, me), coll)

def bm_obj(name, bm, coll=None, smooth_shade=True):
    me = D.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth_shade: me.shade_smooth()
    return link(D.objects.new(name, me), coll)

def subsurf(ob, lv=2, rlv=None):
    m = ob.modifiers.new('Subd', 'SUBSURF'); m.levels = min(lv, 1); m.render_levels = rlv if rlv is not None else lv
    return m

def quad_sphere_bm(cuts=8):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    for v in bm.verts:
        c = v.co
        v.co = V(math.tan(c.x * math.pi / 4), math.tan(c.y * math.pi / 4), math.tan(c.z * math.pi / 4)).normalized()
    return bm

def ellipsoid(name, center, radii, rot=None, coll=None, cuts=6, sub=2):
    bm = quad_sphere_bm(cuts)
    R = rot or Matrix.Identity(3)
    for v in bm.verts:
        v.co = R @ V(v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2])
    ob = bm_obj(name, bm, coll); ob.location = center
    if sub: subsurf(ob, sub)
    return ob

def tube_geo(pts, radii, sides=10):
    verts, faces = [], []
    n = len(pts)
    T = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
    a = V(0, 0, 1) if abs(T[0].z) < 0.9 else V(1, 0, 0)
    Nn = T[0].cross(a).normalized()
    for i in range(n):
        if i > 0:
            b = T[i - 1].cross(T[i])
            if b.length > 1e-9:
                Nn = Matrix.Rotation(T[i - 1].angle(T[i]), 3, b.normalized()) @ Nn
        B = T[i].cross(Nn)
        for k in range(sides):
            ph = 2 * math.pi * k / sides
            verts.append(pts[i] + radii[i] * (math.cos(ph) * Nn + math.sin(ph) * B))
    for i in range(n - 1):
        for k in range(sides):
            a0 = i * sides + k; b0 = i * sides + (k + 1) % sides
            faces.append((a0, b0, b0 + sides, a0 + sides))
    c0 = len(verts); verts.append(pts[0]); c1 = len(verts); verts.append(pts[-1])
    for k in range(sides):
        faces.append((c0, (k + 1) % sides, k))
        faces.append((c1, (n - 1) * sides + k, (n - 1) * sides + (k + 1) % sides))
    return verts, faces

def recalc_normals(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(ob.data); bm.free()

# ---- keyframe baking (one key per frame, linear) ----
def get_fc(idb, path, index):
    ad = idb.animation_data; act = ad.action
    try:
        fc = act.fcurves.find(path, index=index)
        if fc: return fc
    except Exception:
        pass
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
    return cb.fcurves.find(path, index=index)

def bake(idb, path, vals, index=0, frames=None):
    frames = frames or FRAMES
    try:
        idb.keyframe_insert(data_path=path, index=index, frame=frames[0])
    except TypeError:
        idb.keyframe_insert(data_path=path, frame=frames[0])
    fc = get_fc(idb, path, index)
    kp = fc.keyframe_points
    while len(kp) > 1: kp.remove(kp[-1])
    kp.add(len(vals) - 1)
    co = []
    for f, v in zip(frames, vals): co += [f, v]
    kp.foreach_set('co', co)
    for k in kp: k.interpolation = 'LINEAR'
    fc.update()

def bake_fn(idb, path, fn, index=0):
    bake(idb, path, [fn(f) for f in FRAMES], index)

# ---- shader node helpers ----
def new_mat(name):
    m = D.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out

def node(nt, typ, inputs=None, name=None, **props):
    n = nt.nodes.new(typ)
    if name: n.name = name; n.label = name
    for k, v in props.items(): setattr(n, k, v)
    for k, v in (inputs or {}).items():
        n.inputs[k].default_value = v
    return n

def L(nt, a, b): nt.links.new(a, b)

def _suf(n): return {'RGBA': 'Color', 'FLOAT': 'Float', 'VECTOR': 'Vector'}[n.data_type]
def mi(n, k):
    ident = 'Factor_Float' if k == 'Factor' else '%s_%s' % (k, _suf(n))
    for s_ in n.inputs:
        if s_.identifier == ident: return s_
    raise KeyError(ident)
def mo(n):
    for s_ in n.outputs:
        if s_.identifier == 'Result_' + _suf(n): return s_

def principled(nt, **kw):
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    for k, v in kw.items():
        p.inputs[k.replace('_', ' ')].default_value = v
    return p

def ramp(nt, stops, interp='LINEAR'):
    r = nt.nodes.new('ShaderNodeValToRGB'); cr = r.color_ramp; cr.interpolation = interp
    while len(cr.elements) > 1: cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]; cr.elements[0].color = stops[0][1]
    for pos, col in stops[1:]:
        e = cr.elements.new(pos); e.color = col
    return r

def col4(c, a=1.0): return (c[0], c[1], c[2], a)

def math_node(nt, op, a, b=None, clamp_=False):
    m = nt.nodes.new('ShaderNodeMath'); m.operation = op; m.use_clamp = clamp_
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): m.inputs[i].default_value = x
        else: nt.links.new(x, m.inputs[i])
    return m.outputs[0]

# =================================================================== MATERIALS
def skin_material(name, base, belly, glow, sss_rad):
    m, nt, out = new_mat(name)
    tc = node(nt, 'ShaderNodeTexCoord')
    nrm = node(nt, 'ShaderNodeVectorMath', operation='NORMALIZE'); L(nt, tc.outputs['Object'], nrm.inputs[0])
    dot = node(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); L(nt, nrm.outputs[0], dot.inputs[0])
    dot.inputs[1].default_value = V(0, -0.5, -0.866)
    mask = node(nt, 'ShaderNodeMapRange', {'From Min': 0.5, 'From Max': 0.97}, interpolation_type='SMOOTHSTEP')
    L(nt, dot.outputs['Value'], mask.inputs['Value'])
    # subtle mottling + fine felt bump
    nz = node(nt, 'ShaderNodeTexNoise', {'Scale': 30.0, 'Detail': 4.0, 'Roughness': 0.55})
    L(nt, tc.outputs['Object'], nz.inputs['Vector'])
    mott = node(nt, 'ShaderNodeMapRange', {'From Min': 0.3, 'From Max': 0.7, 'To Min': 0.9, 'To Max': 1.08})
    L(nt, nz.outputs['Fac'], mott.inputs['Value'])
    mix = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(nt, mask.outputs[0], mi(mix, 'Factor'))
    mi(mix, 'A').default_value = col4(base); mi(mix, 'B').default_value = col4(belly)
    mul = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mi(mul, 'Factor').default_value = 1.0
    L(nt, mo(mix), mi(mul, 'A'))
    cm = node(nt, 'ShaderNodeCombineColor'); L(nt, mott.outputs[0], cm.inputs[0]); L(nt, mott.outputs[0], cm.inputs[1]); L(nt, mott.outputs[0], cm.inputs[2])
    L(nt, cm.outputs[0], mi(mul, 'B'))
    fz = node(nt, 'ShaderNodeTexNoise', {'Scale': 900.0, 'Detail': 2.0}); L(nt, tc.outputs['Object'], fz.inputs['Vector'])
    bump = node(nt, 'ShaderNodeBump', {'Strength': 0.12, 'Distance': 0.0004}); L(nt, fz.outputs['Fac'], bump.inputs['Height'])
    # rosy cheeks (two soft spots under the eyes)
    blush = None
    for sx in (1, -1):
        dc = node(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); L(nt, nrm.outputs[0], dc.inputs[0])
        dc.inputs[1].default_value = V(sx * 0.62, -0.75, -0.22).normalized()
        mr_ = node(nt, 'ShaderNodeMapRange', {'From Min': 0.93, 'From Max': 0.99}, interpolation_type='SMOOTHSTEP')
        L(nt, dc.outputs['Value'], mr_.inputs['Value'])
        blush = mr_.outputs[0] if blush is None else math_node(nt, 'MAXIMUM', blush, mr_.outputs[0])
    bl = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(nt, math_node(nt, 'MULTIPLY', blush, 0.32), mi(bl, 'Factor'))
    L(nt, mo(mul), mi(bl, 'A')); mi(bl, 'B').default_value = (1.0, 0.45, 0.42, 1)
    mul = bl
    gval = node(nt, 'ShaderNodeValue', name='GlowStrength'); gval.outputs[0].default_value = 1.0
    gcol = node(nt, 'ShaderNodeRGB', name='GlowColor'); gcol.outputs[0].default_value = col4(glow)
    gm = math_node(nt, 'MULTIPLY', mask.outputs[0], gval.outputs[0])
    p = principled(nt, Roughness=0.48, Subsurface_Weight=0.45, Subsurface_Scale=0.006,
                   Sheen_Weight=0.6, Sheen_Roughness=0.3, Specular_IOR_Level=0.45)
    p.inputs['Subsurface Radius'].default_value = sss_rad
    L(nt, mo(mul), p.inputs['Base Color'])
    L(nt, bump.outputs[0], p.inputs['Normal'])
    L(nt, gcol.outputs[0], p.inputs['Emission Color']); L(nt, gm, p.inputs['Emission Strength'])
    L(nt, p.outputs[0], out.inputs[0])
    return m

def simple_skin(name, base, rough=0.5, sss=0.3):
    m, nt, out = new_mat(name)
    p = principled(nt, Roughness=rough, Subsurface_Weight=sss, Subsurface_Scale=0.004, Sheen_Weight=0.3)
    p.inputs['Base Color'].default_value = col4(base)
    L(nt, p.outputs[0], out.inputs[0]); return m

def bulb_material(name, glow_mat):
    # antenna bulbs share the glow value of the body (driven by copying keys later)
    m, nt, out = new_mat(name)
    gval = node(nt, 'ShaderNodeValue', name='GlowStrength'); gval.outputs[0].default_value = 1.0
    gcol = node(nt, 'ShaderNodeRGB', name='GlowColor')
    gcol.outputs[0].default_value = glow_mat.node_tree.nodes['GlowColor'].outputs[0].default_value[:]
    s = math_node(nt, 'MULTIPLY', gval.outputs[0], 1.6)
    p = principled(nt, Roughness=0.25, Subsurface_Weight=0.6, Subsurface_Scale=0.004, Coat_Weight=0.6, Coat_Roughness=0.1)
    p.inputs['Base Color'].default_value = (1.0, 0.95, 0.8, 1)
    L(nt, gcol.outputs[0], p.inputs['Emission Color']); L(nt, s, p.inputs['Emission Strength'])
    L(nt, p.outputs[0], out.inputs[0]); return m

def eye_material(name, iris):
    m, nt, out = new_mat(name)
    tc = node(nt, 'ShaderNodeTexCoord')
    nrm = node(nt, 'ShaderNodeVectorMath', operation='NORMALIZE'); L(nt, tc.outputs['Object'], nrm.inputs[0])
    dot = node(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); L(nt, nrm.outputs[0], dot.inputs[0])
    dot.inputs[1].default_value = V(0, -1, 0)
    ir = iris; dk = tuple(c * 0.25 for c in ir); lt = tuple(min(1, c * 1.9 + 0.08) for c in ir)
    r = ramp(nt, [(0.0, (0.80, 0.78, 0.76, 1)), (0.60, (0.86, 0.85, 0.83, 1)), (0.738, (0.84, 0.83, 0.82, 1)),
                  (0.752, col4(dk)), (0.768, col4(ir)), (0.875, col4(lt)), (0.91, col4(ir)),
                  (0.918, (0.01, 0.01, 0.012, 1)), (1.0, (0.005, 0.005, 0.006, 1))])
    L(nt, dot.outputs['Value'], r.inputs[0])
    # iris striations
    nz = node(nt, 'ShaderNodeTexNoise', {'Scale': 140.0, 'Detail': 3.0}); L(nt, tc.outputs['Object'], nz.inputs['Vector'])
    im = node(nt, 'ShaderNodeMapRange', {'From Min': 0.75, 'From Max': 0.765}); L(nt, dot.outputs['Value'], im.inputs['Value'])
    stria = node(nt, 'ShaderNodeMapRange', {'From Min': 0.35, 'From Max': 0.65, 'To Min': 0.75, 'To Max': 1.25})
    L(nt, nz.outputs['Fac'], stria.inputs['Value'])
    sm = math_node(nt, 'MULTIPLY_ADD', stria.outputs[0], im.outputs[0])  # placeholder replaced below
    fac = node(nt, 'ShaderNodeMix', data_type='FLOAT'); L(nt, im.outputs[0], mi(fac, 'Factor'))
    mi(fac, 'A').default_value = 1.0; L(nt, stria.outputs[0], mi(fac, 'B'))
    mul = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mi(mul, 'Factor').default_value = 1.0
    L(nt, r.outputs['Color'], mi(mul, 'A'))
    cc = node(nt, 'ShaderNodeCombineColor')
    for i in range(3): L(nt, mo(fac), cc.inputs[i])
    L(nt, cc.outputs[0], mi(mul, 'B'))
    p = principled(nt, Roughness=0.3, Subsurface_Weight=0.15, Subsurface_Scale=0.002, Coat_Weight=1.0,
                   Coat_Roughness=0.015, Coat_IOR=1.376)
    L(nt, mo(mul), p.inputs['Base Color'])
    L(nt, p.outputs[0], out.inputs[0]); return m

def flat_material(name, color, rough=0.4, emit=None, es=0.0):
    m, nt, out = new_mat(name)
    p = principled(nt, Roughness=rough)
    p.inputs['Base Color'].default_value = col4(color)
    if emit:
        p.inputs['Emission Color'].default_value = col4(emit); p.inputs['Emission Strength'].default_value = es
    L(nt, p.outputs[0], out.inputs[0]); return m

def wing_material(name, tint):
    m, nt, out = new_mat(name)
    tc = node(nt, 'ShaderNodeTexCoord')
    vor = node(nt, 'ShaderNodeTexVoronoi', {'Scale': 520.0}, feature='DISTANCE_TO_EDGE')
    L(nt, tc.outputs['Object'], vor.inputs['Vector'])
    vein = node(nt, 'ShaderNodeMapRange', {'From Min': 0.0, 'From Max': 0.06, 'To Min': 1.0, 'To Max': 0.0})
    L(nt, vor.outputs['Distance'], vein.inputs['Value'])
    p = principled(nt, Roughness=0.12, Transmission_Weight=1.0, IOR=1.3, Thin_Film_Thickness=380.0, Thin_Film_IOR=1.4)
    p.inputs['Base Color'].default_value = col4(tint)
    alpha = math_node(nt, 'MULTIPLY_ADD', vein.outputs[0], 0.5)
    alpha.node.inputs[2].default_value = 0.35
    L(nt, alpha, p.inputs['Alpha'])
    L(nt, p.outputs[0], out.inputs[0]); return m

# =================================================================== CHARACTER
def egg_point(u, C):
    R = C['R']; x, y, z = u
    zz = z * C['zs']
    if zz < -C['flat']:
        d = -zz - C['flat']; zz = -(C['flat'] + 0.2 * math.tanh(d / 0.2))
    s = 1 + C['wb'] * (-z)
    return V(x * s * R, y * s * C['ys'] * R, zz * R)

def sdir(az, el, s=1):
    az, el = rad(az), rad(el)
    return V(s * math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))

def build_character(C, coll):
    nm = C['name']; R = C['R']
    bottom = egg_point(V(0, 0, -1), C).z
    zc = 0.2 * R - bottom
    ctr = V(0, 0, zc); C['ctr'] = ctr
    mats = {}
    mats['skin'] = skin_material(nm + '_skin', C['base'], C['belly'], C['glow'], C['sss'])
    mats['bulb'] = bulb_material(nm + '_bulb', mats['skin'])
    mats['eye'] = eye_material(nm + '_eye', C['iris'])
    mats['brow'] = simple_skin(nm + '_brow', tuple(c * 0.55 for c in C['base']), 0.55, 0.2)
    mats['mouth'] = flat_material(nm + '_mouth', (0.06, 0.012, 0.016), 0.35)
    mats['wing'] = wing_material(nm + '_wing', C['wingtint'])
    mats['stalk'] = simple_skin(nm + '_stalk', tuple(c * 0.75 for c in C['base']), 0.45, 0.3)
    C['mats'] = mats
    parts = {}

    # --- body
    bm = quad_sphere_bm(10)
    for v in bm.verts: v.co = egg_point(v.co.copy(), C)
    body = bm_obj(nm + '_body', bm, coll); body.location = ctr; subsurf(body, 2)
    body.data.materials.append(mats['skin']); parts['body'] = body

    # --- feet
    feet = []
    for s in (1, -1):
        f = ellipsoid(nm + '_foot' + ('L' if s > 0 else 'R'), V(s * 0.42 * R, -0.12 * R, 0.16 * R),
                      (0.30 * R, 0.40 * R, 0.17 * R), coll=coll)
        f.data.materials.append(mats['skin']); feet.append(f)

    # --- eyes + lids
    re = C['eye_r'] * R
    eyes = {}
    for s in (1, -1):
        d = sdir(C['eye_az'], C['eye_el'], s)
        E = ctr + egg_point(d, C) - d * 0.5 * re
        bm = quad_sphere_bm(10)
        for v in bm.verts: v.co = v.co * re
        e = bm_obj(nm + '_eye' + ('L' if s > 0 else 'R'), bm, coll); e.location = E; subsurf(e, 2)
        e.data.materials.append(mats['eye'])
        lids = []
        for up in (True, False):
            rl = re * (1.035 if up else 1.025)
            verts, faces = [], []
            nu, nv, thmax = 48, 18, rad(108 if up else 104)
            sg = 1 if up else -1
            verts.append(V(0, 0, sg * rl))
            for j in range(1, nv + 1):
                th = thmax * j / nv
                for i in range(nu):
                    ph = 2 * math.pi * i / nu
                    verts.append(V(rl * math.sin(th) * math.cos(ph), rl * math.sin(th) * math.sin(ph), sg * rl * math.cos(th)))
            for i in range(nu): faces.append((0, 1 + i, 1 + (i + 1) % nu))
            for j in range(nv - 1):
                for i in range(nu):
                    a0 = 1 + j * nu + i; b0 = 1 + j * nu + (i + 1) % nu
                    faces.append((a0, b0, b0 + nu, a0 + nu))
            lid = mesh_obj(nm + ('_lidUp' if up else '_lidLo') + ('L' if s > 0 else 'R'), verts, faces, coll)
            recalc_normals(lid)
            so = lid.modifiers.new('Thick', 'SOLIDIFY'); so.thickness = 0.04 * re; so.offset = 1.0; so.use_even_offset = True
            subsurf(lid, 1, 2)
            lid.location = E; lid.data.materials.append(mats['skin'])
            lids.append(lid)
        eyes[s] = dict(E=E, eye=e, up=lids[0], lo=lids[1], d=d)
    C['eyes'] = eyes

    # --- brows (tubes lying on the surface)
    brows = {}
    for s in (1, -1):
        bdir = sdir(C['eye_az'] - 1, C['eye_el'] + 27, s)
        th = V(1, 0, 0); th = (th - bdir * th.dot(bdir)).normalized()
        tv = bdir.cross(th).normalized()
        if tv.z < 0: tv = -tv
        pts, rads = [], []
        n = 15; W = 0.21
        for i in range(n):
            u = -1 + 2 * i / (n - 1)
            dd = (bdir + th * (W * u) + tv * (0.045 * (1 - u * u))).normalized()
            p = egg_point(dd, C); p = p + p.normalized() * 0.0024
            pts.append(ctr + p)
            e = max(0.0, 1 - u * u)
            rads.append(0.075 * R * (0.25 + 0.75 * e ** 0.5) * (1.0 + 0.15 * s * u))
        verts, faces = tube_geo(pts, rads, 10)
        b = mesh_obj(nm + '_brow' + ('L' if s > 0 else 'R'), verts, faces, coll); subsurf(b, 1, 2)
        b.data.materials.append(mats['brow'])
        brows[s] = dict(obj=b, dir=bdir, th=th)
    C['brows'] = brows

    # --- mouth decal with shape keys
    mdir = sdir(0, C['mouth_el']); th = V(1, 0, 0); tv = mdir.cross(th).normalized()
    if tv.z < 0: tv = -tv
    nu, nv = 40, 8
    W = 0.27
    def mouth_pts(kind):
        P = []
        for j in range(nv + 1):
            v = j / nv
            for i in range(nu + 1):
                u = -1 + 2 * i / nu
                e = math.sqrt(max(0.0, 1 - u * u))
                if kind == 'neutral':
                    Wk = W; c = 0.12 * W * u * u - 0.03 * W; hh = 0.075 * W * e ** 0.6; yu, yl = c + hh, c - hh
                elif kind == 'smile':
                    Wk = W * 1.12; c = 0.34 * W * u * u - 0.12 * W; hh = 0.08 * W * e ** 0.6; yu, yl = c + hh, c - hh
                elif kind == 'frown':
                    Wk = W * 0.82; c = -0.30 * W * u * u + 0.07 * W; hh = 0.075 * W * e ** 0.6; yu, yl = c + hh, c - hh
                elif kind == 'open':
                    Wk = W * 0.42; yu = 0.42 * W * e - 0.02 * W; yl = -0.48 * W * e - 0.02 * W
                elif kind == 'bigsmile':
                    Wk = W * 1.08; yu = 0.34 * W * u * u - 0.05 * W + 0.04 * W * e; yl = yu - 0.55 * W * e ** 1.1 - 0.02 * W * e
                a = Wk * u; b = lerp(yl, yu, v)
                dd = (mdir + th * a + tv * b).normalized()
                p = egg_point(dd, C); p = p + p.normalized() * 0.0007
                P.append(ctr + p)
        return P
    faces = []
    for j in range(nv):
        for i in range(nu):
            a0 = j * (nu + 1) + i
            faces.append((a0, a0 + 1, a0 + nu + 2, a0 + nu + 1))
    mouth = mesh_obj(nm + '_mouth', mouth_pts('neutral'), faces, coll)
    mouth.data.materials.append(mats['mouth'])
    mouth.shape_key_add(name='Basis')
    for k in ('smile', 'frown', 'open', 'bigsmile'):
        kb = mouth.shape_key_add(name=k, from_mix=False)
        for i, p in enumerate(mouth_pts(k)): kb.data[i].co = p
    recalc_normals(mouth)
    parts['mouth'] = mouth

    # --- antennae (skinned 2-bone chains) + glowing bulbs
    ants = {}
    for s in (1, -1):
        bd = sdir(30, 68, s)
        base = ctr + egg_point(bd, C) * 0.9
        d0 = V(s * 0.42, 0.06, 1.0).normalized()
        La = C['ant_len'] * R
        n = 14; pts, rads = [], []
        for i in range(n):
            t = i / (n - 1)
            pts.append(base + d0 * (La * t))
            rads.append(R * (0.075 - 0.03 * t))
        verts, faces = tube_geo(pts, rads, 10)
        st = mesh_obj(nm + '_stalk' + ('L' if s > 0 else 'R'), verts, faces, coll); subsurf(st, 1, 2)
        st.data.materials.append(mats['stalk'])
        tip = base + d0 * La
        bulb = ellipsoid(nm + '_bulb' + ('L' if s > 0 else 'R'), tip, (C['bulb'] * R,) * 3, coll=coll)
        bulb.data.materials.append(mats['bulb'])
        ants[s] = dict(base=base, d0=d0, L=La, stalk=st, bulb=bulb, tip=tip)
    C['ants'] = ants

    # --- arms
    arms = {}
    for s in (1, -1):
        sh = ctr + V(s * 0.80 * R, -0.12 * R, -0.10 * R)
        da = V(s * 0.62, -0.2, -0.76).normalized()
        z = da; x = V(0, 1, 0).cross(z).normalized(); y = z.cross(x)
        Rm = Matrix((x, y, z)).transposed()
        a = ellipsoid(nm + '_arm' + ('L' if s > 0 else 'R'), sh + da * 0.27 * R, (0.13 * R, 0.13 * R, 0.28 * R), rot=Rm, coll=coll)
        a.data.materials.append(mats['skin'])
        arms[s] = dict(sh=sh, d=da, obj=a)
    C['arms'] = arms

    # --- wings
    wings = {}
    for s in (1, -1):
        root = ctr + V(s * 0.30 * R, 0.78 * R, 0.38 * R)
        dw = V(s * 0.75, 0.45, 0.48).normalized()
        e2 = V(0, 1, -0.4); e2 = (e2 - dw * e2.dot(dw)).normalized()
        Lw = C['wing'] * R
        nu_, nv_ = 18, 6; verts = []; faces = []
        for i in range(nu_ + 1):
            x = i / nu_
            wf = 0.42 * Lw * (math.sin(math.pi * min(1.0, x * 1.02 + 0.0)) ** 0.7) * (1 - 0.2 * x) + 0.0005
            for j in range(nv_ + 1):
                v = j / nv_
                w = lerp(-0.35 * wf, wf, v)
                verts.append(root + dw * (x * Lw) + e2 * w + dw.cross(e2) * (0.04 * Lw * math.sin(math.pi * x) * (v - 0.4)))
        for i in range(nu_):
            for j in range(nv_):
                a0 = i * (nv_ + 1) + j
                faces.append((a0, a0 + 1, a0 + nv_ + 2, a0 + nv_ + 1))
        w = mesh_obj(nm + '_wing' + ('L' if s > 0 else 'R'), verts, faces, coll)
        w.data.materials.append(mats['wing'])
        wings[s] = dict(root=root, d=dw, L=Lw, obj=w)
    C['wings'] = wings

    # --------------------------------------------------- armature
    ad = D.armatures.new(nm + '_rigdata'); arm = D.objects.new(nm + '_rig', ad); link(arm, coll)
    ad.display_type = 'STICK'
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = ad.edit_bones
    def bone(n, h, t, parent=None):
        b = eb.new(n); b.head = h; b.tail = t; b.roll = 0.0
        if parent: b.parent = eb[parent]; b.use_connect = False
        return b
    bh = V(0, 0, 0.2 * R)
    bone('body', bh, bh + V(0, 0, 1.9 * R))
    for s in (1, -1):
        sfx = 'L' if s > 0 else 'R'
        E = eyes[s]['E']
        bone('eye' + sfx, E, E + V(0, -re, 0), 'body')
        bone('lidUp' + sfx, E, E + V(0, -re, 0.0001), 'body')
        bone('lidLo' + sfx, E, E + V(0, -re, -0.0001), 'body')
        bdd = brows[s]['dir']
        bone('brow' + sfx, ctr, ctr + bdd * R, 'body')
        A = ants[s]
        mid = A['base'] + A['d0'] * (A['L'] * 0.5)
        bone('ant' + sfx + '1', A['base'], mid, 'body')
        b2 = bone('ant' + sfx + '2', mid, A['tip'], 'ant' + sfx + '1'); b2.use_connect = True
        bone('arm' + sfx, arms[s]['sh'], arms[s]['sh'] + arms[s]['d'] * 0.5 * R, 'body')
        bone('wing' + sfx, wings[s]['root'], wings[s]['root'] + wings[s]['d'] * wings[s]['L'], 'body')
    bpy.ops.object.mode_set(mode='OBJECT')
    C['arm'] = arm; C['bodyhead'] = bh

    def parent_bone(ob, bname):
        ob.parent = arm; ob.parent_type = 'BONE'; ob.parent_bone = bname
        b = ad.bones[bname]
        M = arm.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))
        ob.matrix_parent_inverse = M.inverted()
    def parent_obj(ob):
        ob.parent = arm; ob.matrix_parent_inverse = arm.matrix_world.inverted()

    parent_bone(body, 'body'); parent_bone(mouth, 'body')
    for f in feet: parent_obj(f)
    for s in (1, -1):
        sfx = 'L' if s > 0 else 'R'
        parent_bone(eyes[s]['eye'], 'eye' + sfx)
        parent_bone(eyes[s]['up'], 'lidUp' + sfx)
        parent_bone(eyes[s]['lo'], 'lidLo' + sfx)
        parent_bone(brows[s]['obj'], 'brow' + sfx)
        parent_bone(ants[s]['bulb'], 'ant' + sfx + '2')
        parent_bone(arms[s]['obj'], 'arm' + sfx)
        parent_bone(wings[s]['obj'], 'wing' + sfx)
        st = ants[s]['stalk']; parent_obj(st)
        g1 = st.vertex_groups.new(name='ant' + sfx + '1'); g2 = st.vertex_groups.new(name='ant' + sfx + '2')
        base = ants[s]['base']; d0 = ants[s]['d0']; La = ants[s]['L']
        for v in st.data.vertices:
            t = clamp((v.co - base).dot(d0) / La)
            w2 = smooth((t - 0.3) / 0.4)
            g1.add([v.index], 1 - w2, 'REPLACE'); g2.add([v.index], w2, 'REPLACE')
        mod = st.modifiers.new('Rig', 'ARMATURE'); mod.object = arm
        st.modifiers.move(len(st.modifiers) - 1, 0)
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    return C

# =================================================================== ENVIRONMENT
env = new_coll('Environment')
src = new_coll('ScatterSources')

def ground_height(x, y):
    p = V(x, y, 0)
    h = 0.05 * fbm(p * 0.45, 3) + 0.012 * fbm(p * 3.0, 3)
    r2 = (x / 0.5) ** 2 + ((y - 0.02) / 0.45) ** 2
    h += 0.03 * math.exp(-r2)
    return h

# ground
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=260, y_segments=260, size=7.0)
for v in bm.verts: v.co.z = ground_height(v.co.x, v.co.y)
ground = bm_obj('Ground', bm, env)
m, nt, out = new_mat('Forest floor')
tc = node(nt, 'ShaderNodeTexCoord')
n_big = node(nt, 'ShaderNodeTexNoise', {'Scale': 1.6, 'Detail': 3.0, 'Roughness': 0.6}); L(nt, tc.outputs['Object'], n_big.inputs['Vector'])
n_mid = node(nt, 'ShaderNodeTexNoise', {'Scale': 14.0, 'Detail': 4.0, 'Roughness': 0.6}); L(nt, tc.outputs['Object'], n_mid.inputs['Vector'])
vor = node(nt, 'ShaderNodeTexVoronoi', {'Scale': 90.0}); L(nt, tc.outputs['Object'], vor.inputs['Vector'])
cr = ramp(nt, [(0.35, (0.035, 0.028, 0.018, 1)), (0.5, (0.05, 0.075, 0.025, 1)), (0.62, (0.06, 0.10, 0.03, 1)), (0.75, (0.09, 0.07, 0.035, 1))])
mixf = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', n_big.outputs['Fac'], 0.65), math_node(nt, 'MULTIPLY', n_mid.outputs['Fac'], 0.35))
L(nt, mixf, cr.inputs[0])
hgt = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', n_mid.outputs['Fac'], 0.6), math_node(nt, 'MULTIPLY', vor.outputs['Distance'], 0.4))
bump = node(nt, 'ShaderNodeBump', {'Strength': 0.6, 'Distance': 0.01}); L(nt, hgt, bump.inputs['Height'])
p = principled(nt, Roughness=0.85)
L(nt, cr.outputs[0], p.inputs['Base Color']); L(nt, bump.outputs[0], p.inputs['Normal']); L(nt, p.outputs[0], out.inputs[0])
ground.data.materials.append(m)

# rock with mossy plateau
ROCK_C = V(0.0, 0.02, 0.0)
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
for v in bm.verts:
    p = v.co.copy()
    r = 1 + 0.16 * fbm(p * 1.1 + V(3, 1, 2), 4) + 0.04 * abs(noise.noise(p * 5.0))
    q = p * r
    q = V(q.x * 0.36, q.y * 0.30, q.z * 0.26)
    zt = 0.19; band = 0.05
    if q.z > zt - band:
        t = q.z - (zt - band)
        q.z = zt - band + band * math.tanh(t / band)
        q.z += 0.008 * (1 - min(1, (q.x / 0.3) ** 2 + (q.y / 0.25) ** 2)) + 0.0015 * noise.noise(q * 30)
    v.co = q
rock = bm_obj('Rock', bm, env); rock.location = ROCK_C
m, nt, out = new_mat('Mossy rock')
tc = node(nt, 'ShaderNodeTexCoord'); geo = node(nt, 'ShaderNodeNewGeometry')
nz = node(nt, 'ShaderNodeTexNoise', {'Scale': 6.0, 'Detail': 5.0, 'Roughness': 0.65}); L(nt, tc.outputs['Object'], nz.inputs['Vector'])
vr = node(nt, 'ShaderNodeTexVoronoi', {'Scale': 22.0}); L(nt, tc.outputs['Object'], vr.inputs['Vector'])
fine = node(nt, 'ShaderNodeTexNoise', {'Scale': 70.0, 'Detail': 3.0}); L(nt, tc.outputs['Object'], fine.inputs['Vector'])
stone = ramp(nt, [(0.3, (0.07, 0.07, 0.075, 1)), (0.55, (0.17, 0.16, 0.15, 1)), (0.8, (0.24, 0.23, 0.21, 1))])
L(nt, nz.outputs['Fac'], stone.inputs[0])
sepn = node(nt, 'ShaderNodeSeparateXYZ'); L(nt, geo.outputs['Normal'], sepn.inputs[0])
mossm = math_node(nt, 'ADD', sepn.outputs['Z'], math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', nz.outputs['Fac'], 0.5), 1.4))
mossr = node(nt, 'ShaderNodeMapRange', {'From Min': 0.35, 'From Max': 0.65}, interpolation_type='SMOOTHSTEP'); L(nt, mossm, mossr.inputs['Value'])
mosscol = ramp(nt, [(0.2, (0.03, 0.10, 0.012, 1)), (0.6, (0.08, 0.22, 0.02, 1)), (0.9, (0.20, 0.32, 0.04, 1))])
L(nt, fine.outputs['Fac'], mosscol.inputs[0])
mx = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(nt, mossr.outputs[0], mi(mx, 'Factor'))
L(nt, stone.outputs[0], mi(mx, 'A')); L(nt, mosscol.outputs[0], mi(mx, 'B'))
rgh = node(nt, 'ShaderNodeMix', data_type='FLOAT'); L(nt, mossr.outputs[0], mi(rgh, 'Factor'))
mi(rgh, 'A').default_value = 0.62; mi(rgh, 'B').default_value = 0.9
h = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', vr.outputs['Distance'], 0.5), math_node(nt, 'MULTIPLY', fine.outputs['Fac'], math_node(nt, 'ADD', mossr.outputs[0], 0.4)))
bump = node(nt, 'ShaderNodeBump', {'Strength': 0.35, 'Distance': 0.004}); L(nt, h, bump.inputs['Height'])
p = principled(nt, Sheen_Weight=0.0)
L(nt, mo(mx), p.inputs['Base Color']); L(nt, mo(rgh), p.inputs['Roughness'])
L(nt, bump.outputs[0], p.inputs['Normal']); L(nt, p.outputs[0], out.inputs[0])
rock.data.materials.append(m)

def rock_z(x, y):
    o = V(x, y, 2.0) - ROCK_C
    hit, loc, nrm, idx = rock.ray_cast(o, V(0, 0, -1))
    return (loc + ROCK_C).z if hit else None

# trees
bark, nt, out = new_mat('Bark')
tc = node(nt, 'ShaderNodeTexCoord'); geo = node(nt, 'ShaderNodeNewGeometry')
mapn = node(nt, 'ShaderNodeMapping'); mapn.inputs['Scale'].default_value = V(6, 6, 1.2); L(nt, tc.outputs['Object'], mapn.inputs['Vector'])
vb = node(nt, 'ShaderNodeTexVoronoi', {'Scale': 4.0, 'Randomness': 1.0}, feature='DISTANCE_TO_EDGE'); L(nt, mapn.outputs[0], vb.inputs['Vector'])
nb = node(nt, 'ShaderNodeTexNoise', {'Scale': 12.0, 'Detail': 4.0}); L(nt, mapn.outputs[0], nb.inputs['Vector'])
bc = ramp(nt, [(0.2, (0.02, 0.016, 0.012, 1)), (0.6, (0.07, 0.055, 0.042, 1)), (0.9, (0.11, 0.10, 0.085, 1))])
L(nt, nb.outputs['Fac'], bc.inputs[0])
sepn = node(nt, 'ShaderNodeSeparateXYZ'); L(nt, geo.outputs['Normal'], sepn.inputs[0])
mm = node(nt, 'ShaderNodeMapRange', {'From Min': -0.1, 'From Max': 0.6}, interpolation_type='SMOOTHSTEP')
L(nt, math_node(nt, 'ADD', sepn.outputs['Y'], math_node(nt, 'MULTIPLY', nb.outputs['Fac'], 0.5)), mm.inputs['Value'])
mx = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(nt, mm.outputs[0], mi(mx, 'Factor'))
L(nt, bc.outputs[0], mi(mx, 'A')); mi(mx, 'B').default_value = (0.05, 0.10, 0.025, 1)
bh_ = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', math_node(nt, 'POWER', vb.outputs['Distance'], 0.5), 0.7), math_node(nt, 'MULTIPLY', nb.outputs['Fac'], 0.3))
bump = node(nt, 'ShaderNodeBump', {'Strength': 0.9, 'Distance': 0.03}); L(nt, bh_, bump.inputs['Height'])
p = principled(nt, Roughness=0.9); L(nt, mo(mx), p.inputs['Base Color']); L(nt, bump.outputs[0], p.inputs['Normal']); L(nt, p.outputs[0], out.inputs[0])

def make_trunk(name, pos, r0, height=9.0, seed=0):
    nseg, nr = 40, 70
    verts, faces = [], []
    for j in range(nr + 1):
        t = j / nr; z = -0.3 + height * t ** 1.6
        for i in range(nseg):
            a = 2 * math.pi * i / nseg
            flare = 1 + 1.4 * math.exp(-max(z, 0) / 0.35) * (0.55 + 0.45 * abs(math.sin(2.5 * a + seed)))
            rr = r0 * flare * (1 - 0.18 * t) * (1 + 0.06 * noise.noise(V(math.cos(a) * 2, math.sin(a) * 2, z * 1.5 + seed)))
            lean = V(0.15 * math.sin(seed), 0.15 * math.cos(seed), 0) * (z / height) ** 2
            verts.append(V(pos[0] + rr * math.cos(a), pos[1] + rr * math.sin(a), z) + lean * height * 0.1)
    for j in range(nr):
        for i in range(nseg):
            a0 = j * nseg + i; b0 = j * nseg + (i + 1) % nseg
            faces.append((a0, b0, b0 + nseg, a0 + nseg))
    ob = mesh_obj(name, verts, faces, env); ob.data.materials.append(bark)
    return ob

TREES = [((-1.15, 2.3), 0.30), ((1.4, 3.1), 0.38), ((-2.6, 4.6), 0.45), ((0.25, 5.8), 0.5), ((2.9, 5.2), 0.42),
         ((-0.9, -3.05), 0.22), ((2.2, -1.6), 0.26), ((-3.2, 1.0), 0.4), ((3.6, 1.8), 0.4), ((-1.8, 7.5), 0.55),
         ((1.8, 8.5), 0.55), ((-4.4, 6.5), 0.5)]
for i, ((x, y), r) in enumerate(TREES):
    make_trunk('Trunk%02d' % i, (x, y), r, seed=i * 1.7)

# mushrooms
mush, nt, out = new_mat('Mushroom')
attr = node(nt, 'ShaderNodeAttribute', attribute_name='capmask', attribute_type='GEOMETRY')
tc = node(nt, 'ShaderNodeTexCoord'); oi = node(nt, 'ShaderNodeObjectInfo')
vs = node(nt, 'ShaderNodeTexVoronoi', {'Scale': 140.0}); L(nt, tc.outputs['Object'], vs.inputs['Vector'])
spots = node(nt, 'ShaderNodeMapRange', {'From Min': 0.18, 'From Max': 0.12}); L(nt, vs.outputs['Distance'], spots.inputs['Value'])
capc = ramp(nt, [(0.0, (0.55, 0.28, 0.12, 1)), (0.5, (0.72, 0.40, 0.16, 1)), (1.0, (0.45, 0.16, 0.10, 1))]); L(nt, oi.outputs['Random'], capc.inputs[0])
capm = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(nt, spots.outputs[0], mi(capm, 'Factor')); L(nt, capc.outputs[0], mi(capm, 'A')); mi(capm, 'B').default_value = (0.85, 0.78, 0.62, 1)
mx = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(nt, attr.outputs['Fac'], mi(mx, 'Factor'))
mi(mx, 'A').default_value = (0.78, 0.72, 0.60, 1); L(nt, mo(capm), mi(mx, 'B'))
mg = node(nt, 'ShaderNodeValue', name='MushGlow'); mg.outputs[0].default_value = 0.4
mgc = node(nt, 'ShaderNodeRGB', name='MushGlowColor'); mgc.outputs[0].default_value = (0.35, 0.8, 1.0, 1)
under = node(nt, 'ShaderNodeMapRange', {'From Min': 0.25, 'From Max': 0.6}); L(nt, attr.outputs['Fac'], under.inputs['Value'])
em = math_node(nt, 'MULTIPLY', mg.outputs[0], math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', 1.0, under.outputs[0]), attr.outputs['Fac']))
em = math_node(nt, 'ADD', em, math_node(nt, 'MULTIPLY', mg.outputs[0], math_node(nt, 'MULTIPLY', spots.outputs[0], 0.6)))
p = principled(nt, Roughness=0.45, Subsurface_Weight=0.7, Subsurface_Scale=0.01, Sheen_Weight=0.2)
L(nt, mo(mx), p.inputs['Base Color']); L(nt, mgc.outputs[0], p.inputs['Emission Color']); L(nt, em, p.inputs['Emission Strength'])
L(nt, p.outputs[0], out.inputs[0])

def make_mushroom(name, pos, hs, rc, tilt=(0, 0), seed=0.0):
    rs = rc * 0.22
    prof = [(0.0002, 0.0, 0), (rs * 1.25, 0.0, 0), (rs * 1.08, 0.18 * hs, 0), (rs * 0.95, 0.6 * hs, 0), (rs * 0.9, 0.9 * hs, 0),
            (rs * 1.1, hs * 0.97, 0.3), (rc * 0.55, hs * 0.99, 0.5), (rc * 0.9, hs + 0.02 * rc, 0.5), (rc * 1.0, hs + 0.1 * rc, 1),
            (rc * 0.97, hs + 0.3 * rc, 1), (rc * 0.8, hs + 0.58 * rc, 1), (rc * 0.45, hs + 0.8 * rc, 1), (0.0002, hs + 0.86 * rc, 1)]
    seg = 36; verts, faces, cm = [], [], []
    for j, (r, z, c) in enumerate(prof):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            w = 1 + (0.06 * noise.noise(V(math.cos(a) * 1.5, math.sin(a) * 1.5, seed)) if c > 0.6 else 0)
            verts.append(V(r * w * math.cos(a), r * w * math.sin(a), z)); cm.append(c)
    for j in range(len(prof) - 1):
        for i in range(seg):
            a0 = j * seg + i; b0 = j * seg + (i + 1) % seg
            faces.append((a0, a0 + seg, b0 + seg, b0))
    ob = mesh_obj(name, verts, faces, env)
    ca = ob.data.color_attributes.new('capmask', 'FLOAT_COLOR', 'POINT')
    for i, c in enumerate(cm): ca.data[i].color = (c, c, c, 1)
    subsurf(ob, 1, 2); ob.data.materials.append(mush)
    ob.location = pos; ob.rotation_euler = (tilt[0], tilt[1], seed)
    return ob

MUSH = [((-0.33, -0.22), 0.05, 0.022), ((-0.38, -0.12), 0.032, 0.015), ((-0.27, -0.3), 0.022, 0.011),
        ((0.36, -0.12), 0.06, 0.026), ((0.42, -0.02), 0.035, 0.016),
        ((0.25, 0.42), 0.07, 0.03), ((0.33, 0.38), 0.045, 0.02), ((-0.3, 0.5), 0.08, 0.035), ((-0.22, 0.58), 0.05, 0.02),
        ((-1.0, 2.05), 0.09, 0.04), ((-0.85, 2.1), 0.06, 0.025), ((1.2, 2.8), 0.1, 0.045), ((0.6, -1.2), 0.05, 0.022),
        ((-0.7, -0.9), 0.06, 0.025), ((-0.62, -0.95), 0.035, 0.015)]
for i, ((x, y), hs, rc) in enumerate(MUSH):
    make_mushroom('Mushroom%02d' % i, (x, y, ground_height(x, y) - 0.003), hs, rc,
                  (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15)), seed=i * 2.3)

# ferns
fernm, nt, out = new_mat('Fern')
oi = node(nt, 'ShaderNodeObjectInfo')
fc_ = ramp(nt, [(0.0, (0.03, 0.09, 0.02, 1)), (1.0, (0.07, 0.16, 0.03, 1))]); L(nt, oi.outputs['Random'], fc_.inputs[0])
pf = principled(nt, Roughness=0.55, Specular_IOR_Level=0.35); L(nt, fc_.outputs[0], pf.inputs['Base Color'])
tr = node(nt, 'ShaderNodeBsdfTranslucent'); L(nt, fc_.outputs[0], tr.inputs['Color'])
ms = node(nt, 'ShaderNodeMixShader', {'Fac': 0.35}); L(nt, pf.outputs[0], ms.inputs[1]); L(nt, tr.outputs[0], ms.inputs[2]); L(nt, ms.outputs[0], out.inputs[0])

def frond_geo(Lf, seed):
    verts, faces = [], []
    r = random.Random(seed)
    def rach(t): return V(0, Lf * t, Lf * (0.42 * math.sin(math.pi * t * 0.75) - 0.25 * t * t))
    nleaf = 22
    for k in range(nleaf):
        t = 0.12 + 0.86 * k / nleaf
        p0 = rach(t); tan = (rach(t + 0.01) - p0).normalized()
        ll = 0.30 * Lf * math.sin(math.pi * (0.1 + 0.9 * (1 - t))) ** 0.8 * (1.0 - 0.3 * t) + 0.01 * Lf
        for s in (1, -1):
            side = V(s, 0, 0)
            dirl = (side * 0.85 + tan * 0.5 + V(0, 0, -0.18)).normalized()
            nrm = dirl.cross(tan).normalized()
            base_i = len(verts); segs = 4
            for q in range(segs + 1):
                u = q / segs
                w = 0.22 * ll * math.sin(math.pi * min(1, u * 0.95 + 0.05)) ** 0.6 * (1 - 0.6 * u)
                c = p0 + dirl * (ll * u) + V(0, 0, -0.15 * ll * u * u)
                wv = tan * w
                verts.append(c + wv); verts.append(c - wv * 0.6)
            for q in range(segs):
                a0 = base_i + 2 * q
                faces.append((a0, a0 + 1, a0 + 3, a0 + 2))
    pts = [rach(i / 15) for i in range(16)]
    tv, tf = tube_geo(pts, [0.006 * Lf * (1 - 0.8 * i / 15) for i in range(16)], 5)
    o = len(verts); verts += tv; faces += [tuple(i + o for i in f) for f in tf]
    return verts, faces

def make_fern(name, pos, size, seed):
    allv, allf = [], []
    r = random.Random(seed)
    for k in range(9):
        v, f = frond_geo(size * r.uniform(0.75, 1.1), seed * 10 + k)
        Rz = Matrix.Rotation(2 * math.pi * k / 9 + r.uniform(-0.2, 0.2), 3, 'Z') @ Matrix.Rotation(r.uniform(-0.35, 0.05), 3, 'X')
        o = len(allv); allv += [Rz @ x for x in v]; allf += [tuple(i + o for i in fc) for fc in f]
    ob = mesh_obj(name, allv, allf, env); ob.data.materials.append(fernm)
    ob.location = (pos[0], pos[1], ground_height(*pos) - 0.01)
    return ob

FERNS = [((-0.72, 0.35), 0.42), ((0.78, 0.55), 0.4), ((-1.35, 1.9), 0.55), ((1.6, 2.6), 0.6), ((-0.55, -1.35), 0.45),
         ((1.25, -0.75), 0.5), ((-2.2, 3.5), 0.7), ((0.1, 1.5), 0.5)]
for i, (p_, s_) in enumerate(FERNS): make_fern('Fern%02d' % i, p_, s_, i + 1)

# ---------- scatter sources: grass clumps, leaves, pebbles (sway animated by shape keys)
grassm, nt, out = new_mat('Grass')
oi = node(nt, 'ShaderNodeObjectInfo'); tc = node(nt, 'ShaderNodeTexCoord')
gr = ramp(nt, [(0.0, (0.025, 0.07, 0.015, 1)), (0.6, (0.06, 0.14, 0.025, 1)), (1.0, (0.11, 0.13, 0.04, 1))]); L(nt, oi.outputs['Random'], gr.inputs[0])
sepz = node(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc.outputs['Generated'], sepz.inputs[0])
dark = node(nt, 'ShaderNodeMapRange', {'From Min': 0.0, 'From Max': 0.5, 'To Min': 0.35, 'To Max': 1.0}); L(nt, sepz.outputs['Z'], dark.inputs['Value'])
gm = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); mi(gm, 'Factor').default_value = 1.0
L(nt, gr.outputs[0], mi(gm, 'A')); cc = node(nt, 'ShaderNodeCombineColor')
for i in range(3): L(nt, dark.outputs[0], cc.inputs[i])
L(nt, cc.outputs[0], mi(gm, 'B'))
pg = principled(nt, Roughness=0.45, Specular_IOR_Level=0.45); L(nt, mo(gm), pg.inputs['Base Color'])
tg = node(nt, 'ShaderNodeBsdfTranslucent'); L(nt, mo(gm), tg.inputs['Color'])
ms = node(nt, 'ShaderNodeMixShader', {'Fac': 0.4}); L(nt, pg.outputs[0], ms.inputs[1]); L(nt, tg.outputs[0], ms.inputs[2]); L(nt, ms.outputs[0], out.inputs[0])

grass_vars = []
for gv in range(5):
    r = random.Random(100 + gv)
    verts, faces, bend = [], [], []
    nbl = 7
    for b in range(nbl):
        a = r.uniform(0, 2 * math.pi); off = V(math.cos(a), math.sin(a), 0) * r.uniform(0, 0.012)
        hgt = r.uniform(0.05, 0.12); w = r.uniform(0.0025, 0.004)
        lean = V(math.cos(a + r.uniform(-0.6, 0.6)), math.sin(a + r.uniform(-0.6, 0.6)), 0) * r.uniform(0.2, 0.55)
        fa = a + math.pi / 2; fw = V(math.cos(fa), math.sin(fa), 0)
        base = len(verts); segs = 6
        for q in range(segs + 1):
            t = q / segs
            c = off + V(0, 0, hgt * t) + lean * hgt * t * t
            ww = w * (1 - t) ** 0.7 + 0.0002
            verts += [c + fw * ww, c - fw * ww]
            bend += [t * t, t * t]
        for q in range(segs):
            a0 = base + 2 * q; faces.append((a0, a0 + 1, a0 + 3, a0 + 2))
    ob = mesh_obj('GrassClump%d' % gv, verts, faces, src); ob.data.materials.append(grassm)
    ob.location = (0, 0, -50)
    ob.shape_key_add(name='Basis')
    kb = ob.shape_key_add(name='bend', from_mix=False)
    sway_dir = V(1, 0.3, 0).normalized()
    for i, v in enumerate(ob.data.vertices):
        kb.data[i].co = v.co + sway_dir * (0.03 * bend[i]) - V(0, 0, 0.006 * bend[i])
    kb.slider_min = -1.5; kb.slider_max = 1.5
    grass_vars.append(ob)

leafm, nt, out = new_mat('Fallen leaf')
oi = node(nt, 'ShaderNodeObjectInfo'); tc = node(nt, 'ShaderNodeTexCoord')
lr = ramp(nt, [(0.0, (0.12, 0.05, 0.015, 1)), (0.35, (0.28, 0.11, 0.02, 1)), (0.7, (0.35, 0.22, 0.04, 1)), (1.0, (0.08, 0.06, 0.03, 1))]); L(nt, oi.outputs['Random'], lr.inputs[0])
ln = node(nt, 'ShaderNodeTexNoise', {'Scale': 120.0, 'Detail': 5.0}); L(nt, tc.outputs['Object'], ln.inputs['Vector'])
lb = node(nt, 'ShaderNodeBump', {'Strength': 0.3, 'Distance': 0.001}); L(nt, ln.outputs['Fac'], lb.inputs['Height'])
pl = principled(nt, Roughness=0.6); L(nt, lr.outputs[0], pl.inputs['Base Color']); L(nt, lb.outputs[0], pl.inputs['Normal'])
tl = node(nt, 'ShaderNodeBsdfTranslucent'); L(nt, lr.outputs[0], tl.inputs['Color'])
ms = node(nt, 'ShaderNodeMixShader', {'Fac': 0.25}); L(nt, pl.outputs[0], ms.inputs[1]); L(nt, tl.outputs[0], ms.inputs[2]); L(nt, ms.outputs[0], out.inputs[0])
leaf_vars = []
for lv in range(3):
    r = random.Random(300 + lv)
    Ll = r.uniform(0.035, 0.055); verts, faces = [], []
    nu_ = 10; nv_ = 4
    for i in range(nu_ + 1):
        x = i / nu_
        w = 0.42 * Ll * math.sin(math.pi * x) ** 0.8 * (1 - 0.3 * x)
        for j in range(nv_ + 1):
            v = -1 + 2 * j / nv_
            y = w * v
            z = 0.12 * Ll * (v * v) + 0.1 * Ll * math.sin(math.pi * x) * r.uniform(0.3, 1.0) - 0.04 * Ll * abs(v) * x
            verts.append(V(x * Ll - Ll / 2, y, z + 0.002))
    for i in range(nu_):
        for j in range(nv_):
            a0 = i * (nv_ + 1) + j; faces.append((a0, a0 + 1, a0 + nv_ + 2, a0 + nv_ + 1))
    ob = mesh_obj('Leaf%d' % lv, verts, faces, src); ob.data.materials.append(leafm); ob.location = (0, 0, -50)
    leaf_vars.append(ob)

pebm, nt, out = new_mat('Pebble')
oi = node(nt, 'ShaderNodeObjectInfo')
pr_ = ramp(nt, [(0.0, (0.08, 0.08, 0.08, 1)), (1.0, (0.25, 0.23, 0.2, 1))]); L(nt, oi.outputs['Random'], pr_.inputs[0])
pp = principled(nt, Roughness=0.6); L(nt, pr_.outputs[0], pp.inputs['Base Color']); L(nt, pp.outputs[0], out.inputs[0])
for pv in range(3):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        q = v.co * (1 + 0.25 * fbm(v.co * 1.5 + V(pv * 5, 0, 0), 3)); v.co = V(q.x * 0.012, q.y * 0.009, q.z * 0.006)
    ob = bm_obj('Pebble%d' % pv, bm, src); ob.data.materials.append(pebm); ob.location = (0, 0, -50)

def rv_sock(n, ident, out=False):
    for s in (n.outputs if out else n.inputs):
        if s.identifier == ident: return s
    raise KeyError(ident)

def scatter(target, name, coll, dn, dfar, r0, r1, rmax, seed, smin, smax, tilt=0.15, excl=(0.0, 0.02, 0.37, 0.31)):
    ng = D.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nd = ng.nodes; lk = ng.links
    gi = nd.new('NodeGroupInput'); go = nd.new('NodeGroupOutput')
    pos = nd.new('GeometryNodeInputPosition'); sep = nd.new('ShaderNodeSeparateXYZ'); lk.new(pos.outputs[0], sep.inputs[0])
    def M(op, a, b=None):
        m = nd.new('ShaderNodeMath'); m.operation = op
        for i, x in enumerate((a, b)):
            if x is None: continue
            if isinstance(x, (int, float)): m.inputs[i].default_value = x
            else: lk.new(x, m.inputs[i])
        return m.outputs[0]
    cx, cy, rx, ry = excl
    ex = M('DIVIDE', M('SUBTRACT', sep.outputs[0], cx), rx); ey = M('DIVIDE', M('SUBTRACT', sep.outputs[1], cy), ry)
    e = M('ADD', M('MULTIPLY', ex, ex), M('MULTIPLY', ey, ey))
    mask = M('GREATER_THAN', e, 1.0)
    rr = M('SQRT', M('ADD', M('MULTIPLY', sep.outputs[0], sep.outputs[0]), M('MULTIPLY', sep.outputs[1], sep.outputs[1])))
    mr = nd.new('ShaderNodeMapRange'); mr.clamp = True; lk.new(rr, mr.inputs['Value'])
    mr.inputs['From Min'].default_value = r0; mr.inputs['From Max'].default_value = r1
    mr.inputs['To Min'].default_value = dn; mr.inputs['To Max'].default_value = dfar
    inside = M('LESS_THAN', rr, rmax)
    dens = M('MULTIPLY', M('MULTIPLY', mr.outputs[0], mask), inside)
    dist = nd.new('GeometryNodeDistributePointsOnFaces'); dist.distribute_method = 'RANDOM'
    lk.new(gi.outputs[0], dist.inputs['Mesh']); lk.new(dens, dist.inputs['Density']); dist.inputs['Seed'].default_value = seed
    ci = nd.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = coll
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    iop = nd.new('GeometryNodeInstanceOnPoints'); lk.new(dist.outputs['Points'], iop.inputs['Points']); lk.new(ci.outputs[0], iop.inputs['Instance'])
    iop.inputs['Pick Instance'].default_value = True
    ri = nd.new('FunctionNodeRandomValue'); ri.data_type = 'INT'
    rv_sock(ri, 'Min_002').default_value = 0; rv_sock(ri, 'Max_002').default_value = len(coll.objects) - 1
    rv_sock(ri, 'Seed').default_value = seed + 1
    lk.new(rv_sock(ri, 'Value_002', True), iop.inputs['Instance Index'])
    rv = nd.new('FunctionNodeRandomValue'); rv.data_type = 'FLOAT_VECTOR'
    rv_sock(rv, 'Min').default_value = V(-tilt, -tilt, 0); rv_sock(rv, 'Max').default_value = V(tilt, tilt, 6.283)
    rv_sock(rv, 'Seed').default_value = seed + 2
    e2r = nd.new('FunctionNodeEulerToRotation'); lk.new(rv_sock(rv, 'Value', True), e2r.inputs[0]); lk.new(e2r.outputs[0], iop.inputs['Rotation'])
    rs = nd.new('FunctionNodeRandomValue'); rs.data_type = 'FLOAT'
    rv_sock(rs, 'Min_001').default_value = smin; rv_sock(rs, 'Max_001').default_value = smax; rv_sock(rs, 'Seed').default_value = seed + 3
    lk.new(rv_sock(rs, 'Value_001', True), iop.inputs['Scale'])
    join = nd.new('GeometryNodeJoinGeometry'); lk.new(iop.outputs[0], join.inputs[0]); lk.new(gi.outputs[0], join.inputs[0])
    lk.new(join.outputs[0], go.inputs[0])
    mod = target.modifiers.new(name, 'NODES'); mod.node_group = ng
    return mod

gcoll = new_coll('GrassSrc', src); lcoll = new_coll('LeafSrc', src); pcoll = new_coll('PebbleSrc', src)
for o in list(src.objects):
    src.objects.unlink(o)
    (gcoll if o.name.startswith('Grass') else lcoll if o.name.startswith('Leaf') else pcoll).objects.link(o)
scatter(ground, 'ScatterGrass', gcoll, 230.0, 40.0, 0.4, 3.5, 5.5, 3, 0.45, 0.95)
scatter(ground, 'ScatterLeaves', lcoll, 40.0, 8.0, 0.4, 3.0, 4.5, 7, 0.7, 1.3, tilt=0.25, excl=(0.0, 0.02, 0.35, 0.29))
scatter(ground, 'ScatterPebbles', pcoll, 12.0, 2.0, 0.4, 3.0, 4.0, 11, 0.6, 1.6, tilt=0.3, excl=(0.0, 0.02, 0.35, 0.29))

# =================================================================== CHARACTERS
chars = new_coll('Characters')
PIP = dict(name='Pip', R=0.034, zs=1.02, flat=0.72, wb=0.10, ys=0.98, eye_r=0.36, eye_az=22, eye_el=10, mouth_el=-21,
           base=(0.13, 0.45, 0.70), belly=(0.75, 0.92, 0.62), glow=(0.75, 1.0, 0.5), sss=(0.9, 0.55, 0.4),
           iris=(0.05, 0.30, 0.62), ant_len=0.95, bulb=0.19, wing=0.8, wingtint=(0.85, 0.95, 1.0))
BLOOM = dict(name='Bloom', R=0.029, zs=0.98, flat=0.7, wb=0.08, ys=0.98, eye_r=0.38, eye_az=22, eye_el=10, mouth_el=-21,
             base=(0.98, 0.40, 0.36), belly=(1.0, 0.86, 0.55), glow=(1.0, 0.58, 0.18), sss=(1.0, 0.45, 0.3),
             iris=(0.38, 0.16, 0.04), ant_len=1.5, bulb=0.2, wing=1.0, wingtint=(1.0, 0.9, 0.8))
build_character(PIP, chars)
build_character(BLOOM, chars)

# placement on the rock plateau
def place_height(C, x, y, rot):
    R = C['R']; best = -1
    for s in (1, -1):
        off = Matrix.Rotation(rad(rot), 3, 'Z') @ V(s * 0.42 * R, -0.12 * R, 0)
        for dx, dy in ((0, 0), (0.2 * R, 0), (-0.2 * R, 0), (0, 0.3 * R), (0, -0.3 * R)):
            z = rock_z(x + off.x + dx, y + off.y + dy)
            if z is not None: best = max(best, z)
    return best

PIP_POS = V(0.0, 0.0, 0.0); PIP_POS.z = max(place_height(PIP, 0, 0, 0), place_height(PIP, 0, 0, -38))
BLOOM_XY = (-0.074, -0.03)
BLOOM_Z = place_height(BLOOM, BLOOM_XY[0], BLOOM_XY[1], 52)
TOP = PIP_POS.z
print('rock top', TOP, 'bloom z', BLOOM_Z)

# =================================================================== ANIMATION
def K(*pairs): return pchip(list(pairs))

def hop(f, t0, t1, h):
    if t0 <= f <= t1:
        u = (f - t0) / (t1 - t0); return 4 * h * u * (1 - u)
    return 0.0

def blinks(frames, f, dur=(2, 4)):
    v = 0.0
    for b in frames:
        if b - dur[0] <= f <= b: v = max(v, smooth((f - (b - dur[0])) / dur[0]))
        elif b < f <= b + dur[1]: v = max(v, 1 - smooth((f - b) / dur[1]))
    return v

# ------------------------------------------------------------------ PIP
P = {}
P['sq'] = K((1, 1), (150, 1), (158, 0.99), (166, 0.86), (171, 0.86), (176, 1.09), (182, 1.03), (190, 0.97), (200, 0.95),
            (207, 0.99), (215, 0.93), (234, 0.93), (240, 0.95), (250, 1.06), (258, 1.02), (310, 1.02), (315, 0.84),
            (318, 1.12), (321, 1.06), (324, 0.84), (328, 1.04), (333, 0.99), (350, 1.0), (356, 1.07), (366, 1.0),
            (372, 0.84), (378, 0.86), (380, 1.16), (387, 1.04), (392, 1.03), (395, 0.8), (399, 1.05), (404, 0.98), (410, 1.0), (480, 1.0))
P['lean'] = K((1, 5), (97, 5), (150, 6), (158, 10), (166, 14), (176, -6), (182, -3), (192, 8), (214, 15), (236, 14),
              (248, -5), (262, -3), (288, -3), (300, -5), (312, 6), (316, 8), (319, -6), (324, 9), (330, 0), (340, 12),
              (348, 16), (356, -9), (366, 0), (373, 10), (380, -8), (392, 0), (395, 8), (402, -2), (410, 0), (440, -4), (480, -7))
P['side'] = K((1, 0), (105, 0), (115, -5), (138, -2), (146, 0), (236, 0), (252, 8), (270, 4), (288, 0), (330, 0), (345, 6),
              (366, 0), (400, -6), (420, 0), (452, 5), (480, 3))
P['twist'] = K((1, 0), (28, 0), (34, 10), (54, 10), (60, -10), (78, -10), (84, 0), (100, 0), (105, 14), (122, 14), (127, -16),
               (140, -16), (145, 0), (288, 0), (292, -18), (302, -14), (310, -20), (316, -20), (324, 0), (480, 0))
P['yaw'] = K((1, 0), (30, 0), (32, 18), (55, 18), (57, -14), (80, -14), (82, 0), (100, 0), (102, 22), (122, 22), (124, -24),
             (140, -24), (143, 0), (288, 0), (290, -24), (300, -18), (306, -26), (316, -26), (322, -6), (346, -5), (356, -3),
             (366, 0), (420, 0), (424, 14), (450, 14), (453, -10), (480, -10))
P['pitch'] = K((1, -3), (140, -3), (143, -22), (192, -22), (214, -26), (232, -26), (236, 8), (288, 8), (290, 12), (300, 4),
               (306, -4), (330, 0), (346, -3), (366, 4), (420, 10), (424, 28), (480, 30))
_cup = K((1, 0.12), (140, 0.15), (143, 0.35), (158, 0.35), (164, 0.95), (172, 0.95), (175, 0.0), (182, 0.05), (190, 0.3),
         (200, 0.5), (232, 0.5), (236, -0.1), (250, -0.05), (288, 0.0), (300, -0.1), (316, 0.0), (346, 0.08), (351, 0.0),
         (354, -0.15), (364, 0.0), (372, 0.9), (378, 0.9), (381, 0.3), (400, 0.25), (420, 0.15), (480, 0.12))
P['cup'] = lambda f: max(_cup(f), lerp(_cup(f), 1.0, blinks([20, 74, 132, 226, 296, 337, 440], f)))
P['clo'] = K((1, 0), (372, 0), (378, 0.6), (381, 0.65), (400, 0.5), (420, 0.32), (480, 0.3))
P['braise'] = K((1, 2), (150, 0), (160, -10), (172, -8), (176, 6), (186, 4), (196, 0), (232, 0), (236, 16), (250, 10),
                (288, 8), (300, 13), (330, 6), (350, 4), (354, 16), (366, 8), (380, 12), (420, 6), (480, 8))
P['btilt'] = K((1, 12), (150, 14), (158, 6), (160, -14), (172, -14), (178, 0), (186, 10), (196, 26), (232, 24), (236, 4),
               (250, 0), (366, -3), (480, -3))
P['frown'] = K((1, 0.35), (150, 0.35), (159, 0.15), (178, 0.0), (186, 0.5), (196, 0.95), (232, 0.9), (236, 0.2), (244, 0), (480, 0))
P['open'] = K((1, 0), (174, 0), (176, 0.35), (182, 0.1), (190, 0), (234, 0), (237, 0.55), (246, 0.3), (260, 0.15), (288, 0.15),
              (296, 0.5), (310, 0.3), (320, 0.1), (330, 0), (352, 0), (355, 0.7), (364, 0.4), (372, 0), (480, 0))
P['smile'] = K((1, 0), (325, 0), (334, 0.45), (345, 0.6), (352, 0.4), (366, 0.6), (372, 0.4), (378, 0.05), (480, 0.05))
P['bigsmile'] = K((1, 0), (366, 0), (372, 0.25), (378, 0.8), (384, 1.0), (400, 0.9), (420, 0.65), (480, 0.7))
P['araise'] = K((1, -5), (170, -5), (176, 22), (184, 0), (200, -10), (232, -10), (240, 10), (250, 5), (288, 5), (372, -10),
                (380, 72), (392, 60), (400, 30), (420, 15), (480, 15))
P['afwd'] = K((1, 32), (150, 32), (160, 10), (176, 0), (196, 25), (232, 25), (240, 5), (300, 10), (340, 18), (378, 0), (480, 5))
P['fold'] = K((1, 0), (372, 0), (380, 1), (400, 1), (412, 0.6), (480, 0.6))
P['flap'] = K((1, 0), (378, 0), (381, 1), (394, 1), (399, 0), (480, 0))
P['droop'] = K((1, 0.25), (180, 0.2), (198, 0.85), (232, 0.8), (238, -0.15), (250, 0.0), (480, 0.0))
P['shiver'] = K((1, 0.45), (100, 0.65), (140, 0.65), (150, 0.2), (160, 0), (194, 0.25), (232, 0.15), (236, 0), (480, 0))
P['hop'] = lambda f: hop(f, 318, 324, 0.016) + hop(f, 380, 395, 0.036)
P['rot'] = K((1, 0), (318, 0), (324, -38), (480, -38))
P['loc'] = lambda f: PIP_POS
_G = K((1, 0.9), (150, 0.8), (166, 0.8), (172, 1.0), (176, 3.2), (180, 2.0), (184, 0.6), (188, 0.25), (194, 0.05), (345, 0.05),
       (349, 0.15), (352, 1.2), (356, 4.0), (364, 6.5), (372, 5.0), (380, 7.5), (390, 6.5), (420, 6.0), (480, 6.0))
_FL = K((1, 0.5), (170, 0.4), (178, 0.15), (181, 0.85), (194, 0.6), (345, 0.3), (350, 0.0), (480, 0.05))
def P_glow(f):
    fl = _FL(f)
    flick = 0.5 + 0.5 * n1(f * 0.35, 1.0) + 0.5 * n1(f * 1.3, 2.0)
    sput = 1.0
    for b in (181, 184, 186, 189, 192):
        sput *= 1 - 0.8 * math.exp(-((f - b) / 0.8) ** 2)
    return max(0.0, _G(f) * (1 - fl * clamp(flick, 0, 1)) * (sput if f < 196 else 1))
P['glow'] = P_glow
P['warm'] = K((1, 0), (350, 0), (368, 1), (480, 1))

# ------------------------------------------------------------------ BLOOM
B = {}
BLAND = V(BLOOM_XY[0], BLOOM_XY[1], BLOOM_Z)
_bp = [(217, V(-0.9, -5.2, 0.85)), (238, V(-0.55, -3.6, 0.8)), (262, V(-0.15, -2.2, 0.55)), (288, V(-0.28, -1.15, 0.42)),
       (296, V(-0.36, -0.55, 0.33)), (302, V(-0.2, -0.2, TOP + 0.055)), (308, BLAND)]
_bx = K(*[(t, p.x) for t, p in _bp]); _by = K(*[(t, p.y) for t, p in _bp]); _bz = K(*[(t, p.z) for t, p in _bp])
FLAPHZ = 6.0
def B_loc(f):
    if f < 217: return V(-0.9, -8.0, 0.85)
    flying = clamp((308 - f) / 6.0)
    bob = 0.004 * math.sin(2 * math.pi * FLAPHZ * f / FPS) * flying + 0.02 * n1(f * 0.05, 9) * flying
    return V(_bx(f), _by(f), _bz(f) + bob + hop(f, 384, 394, 0.022))
B['loc'] = B_loc
B['rot'] = K((1, 180), (292, 180), (302, 120), (307, 52), (480, 52))
B['sq'] = K((1, 1), (300, 1), (304, 1.07), (308, 0.98), (309, 0.8), (312, 1.05), (316, 0.98), (320, 1.0), (340, 1.0), (346, 1.03),
            (366, 1.0), (378, 0.86), (383, 0.88), (384, 1.14), (390, 1.03), (394, 0.82), (398, 1.04), (404, 1.0), (480, 1.0))
B['lean'] = K((1, 18), (296, 18), (302, 0), (306, -10), (309, 8), (314, 0), (330, 0), (342, 17), (348, 19), (360, 17),
              (368, 0), (378, 10), (384, -8), (392, 0), (394, 8), (400, 0), (440, -5), (480, -7))
B['side'] = K((1, 0), (318, 0), (326, -8), (336, -4), (366, 0), (410, 6), (440, 0), (480, -3))
B['twist'] = K((1, 0), (480, 0))
B['yaw'] = K((1, 0), (300, 0), (306, 20), (330, 28), (346, 24), (366, 24), (420, 20), (426, -8), (452, -8), (455, 12), (480, 12))
B['pitch'] = K((1, 0), (300, -4), (310, 0), (346, 2), (420, 8), (426, 26), (480, 28))
_bcup = K((1, 0.05), (310, 0.05), (318, 0.15), (340, 0.15), (346, 0.8), (360, 0.8), (366, 0.0), (376, 0.85), (382, 0.85),
          (385, 0.3), (410, 0.2), (480, 0.12))
B['cup'] = lambda f: max(_bcup(f), lerp(_bcup(f), 1.0, blinks([250, 322, 430, 468], f)))
B['clo'] = K((1, 0), (340, 0), (346, 0.4), (360, 0.4), (366, 0.1), (376, 0.6), (390, 0.5), (420, 0.3), (480, 0.3))
B['braise'] = K((1, 6), (310, 8), (326, 12), (346, 4), (366, 14), (480, 8))
B['btilt'] = K((1, 0), (326, 6), (346, 8), (366, -2), (480, -2))
B['frown'] = K((1, 0), (480, 0))
B['open'] = K((1, 0.2), (300, 0.2), (310, 0.0), (480, 0))
B['smile'] = K((1, 0.3), (300, 0.5), (316, 0.7), (346, 0.8), (366, 0.5), (378, 0.1), (480, 0.1))
B['bigsmile'] = K((1, 0), (366, 0.0), (378, 0.8), (390, 1.0), (420, 0.8), (480, 0.8))
B['araise'] = K((1, 10), (300, 10), (306, 30), (312, 0), (330, -5), (378, -5), (384, 70), (396, 55), (410, 20), (480, 15))
B['afwd'] = K((1, 0), (330, 10), (346, 25), (366, 5), (480, 5))
B['fold'] = K((1, 1), (304, 1), (316, 0.15), (380, 0.15), (384, 1), (396, 1), (408, 0.3), (480, 0.3))
B['flap'] = K((1, 1), (302, 1), (306, 0.6), (310, 0), (380, 0), (384, 0.8), (394, 0.8), (398, 0), (480, 0))
B['droop'] = K((1, -0.15), (480, -0.15))
B['shiver'] = K((1, 0), (480, 0))
B['hop'] = lambda f: 0.0
_BG = K((1, 5.0), (300, 5.0), (346, 5.5), (356, 7.0), (380, 7.0), (480, 6.5))
B['glow'] = lambda f: _BG(f) * (1 - 0.12 * (0.5 + 0.5 * n1(f * 0.3, 5)))
B['warm'] = K((1, 1), (480, 1))

# ------------------------------------------------------------------ pose evaluation
def qrot(axis, deg): return Quaternion(axis, rad(deg))
X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)

def eval_pose(C, A, f):
    out = {}
    sq = A['sq'](f) * (1 + 0.012 * math.sin(2 * math.pi * f / 66.0))
    sxy = 1 / math.sqrt(sq)
    sh = A['shiver'](f)
    shv = sh * 1.4 * n1(f * 0.55, 3.3); shs = sh * 1.2 * n1(f * 0.6, 4.4)
    qb = qrot(Z, A['twist'](f)) @ qrot(X, A['lean'](f) + shv) @ qrot(Y, A['side'](f) + shs)
    out['body'] = (qb, (sxy, sq, sxy))
    yaw, pitch = A['yaw'](f), A['pitch'](f)
    qe = qrot(Z, yaw) @ qrot(X, -pitch)
    cu, cl = A['cup'](f), clamp(A['clo'](f))
    for s, sfx in ((1, 'L'), (-1, 'R')):
        out['eye' + sfx] = (qe, None)
        out['lidUp' + sfx] = (qrot(X, lerp(-66, 36, cu) - 0.35 * pitch), None)
        out['lidLo' + sfx] = (qrot(X, lerp(66, 28, cl) - 0.2 * pitch), None)
        bd = C['brows'][s]['dir']; axr = bd.cross(Z).normalized()
        out['brow' + sfx] = (Quaternion(bd, rad(-s * A['btilt'](f))) @ Quaternion(axr, rad(A['braise'](f) * 0.5)), None)
        ar, af = A['araise'](f), A['afwd'](f)
        out['arm' + sfx] = (qrot(Z, -s * af) @ qrot(Y, -s * ar), None)
        fo = A['fold'](f); fl = A['flap'](f)
        flapang = fl * (35 + 30 * math.sin(2 * math.pi * FLAPHZ * f / FPS))
        out['wing' + sfx] = (qrot(Y, -s * flapang) @ qrot(Z, s * 55 * (1 - fo)) @ qrot(Y, s * 22 * (1 - fo)), None)
    return out, qb, (sxy, sxy, sq)

def bake_character(C, A):
    arm = C['arm']; bones = arm.data.bones
    poses = {f: eval_pose(C, A, f) for f in FRAMES}
    # ----- antenna springs (follow-through & overlap)
    K_, Cd, k_in = 420.0, 7.5, 0.55
    head = C['bodyhead']
    def base_world(f, s):
        _, qb, S = poses[f]
        rel = C['ants'][s]['base'] - head
        rel = V(rel.x * S[0], rel.y * S[1], rel.z * S[2])
        Rr = Euler((0, 0, rad(A['rot'](f)))).to_matrix()
        return A['loc'](f) + V(0, 0, A['hop'](f)) + Rr @ (head + qb @ rel)
    def frame_rot(f):
        _, qb, _ = poses[f]
        return Euler((0, 0, rad(A['rot'](f)))).to_matrix() @ qb.to_matrix()
    ant_q = {}
    for s in (1, -1):
        A0 = C['ants'][s]; La = A0['L']; d0 = A0['d0']
        bw = {f: base_world(f, s) for f in [FRAMES[0] - 1] + FRAMES + [FRAMES[-1] + 1] if 1 <= f <= NF}
        bw[0] = bw[1]; bw[NF + 1] = bw[NF]
        p = d0 * La; v = V(0, 0, 0); res = {}
        for f in FRAMES:
            acc_w = (bw[f + 1] - 2 * bw[f] + bw[f - 1]) * FPS * FPS
            Rm = frame_rot(f); Rt = Rm.transposed()
            dr = Matrix.Rotation(A['droop'](f), 3, 'X') @ d0
            wind = V(0, 0, 0)
            if A is P or A is B:
                g = gust(f); wind = V(1.0, 0.25, 0) * g
            F = Rt @ (-acc_w * k_in + wind)
            for _ in range(8):
                dt = 1.0 / (FPS * 8)
                a = (dr * La - p) * K_ - v * Cd + F
                v += a * dt; p += v * dt
                pn = p.normalized() * La; v -= p.normalized() * v.dot(p.normalized()); p = pn
            ang = dr.angle(p.normalized())
            q = d0.rotation_difference(p.normalized())
            res[f] = q
        ant_q[s] = res
    # ----- write keys
    def conv(bname, q):
        Rr = bones[bname].matrix_local.to_quaternion()
        return Rr.inverted() @ q @ Rr
    chans = {}
    for f in FRAMES:
        out, _, _ = poses[f]
        for s, sfx in ((1, 'L'), (-1, 'R')):
            q = ant_q[s][f]; half = Quaternion().slerp(q, 0.5)
            curl = qrot(X, C.get('curl', 0.0))
            out['ant' + sfx + '1'] = (half, None)
            out['ant' + sfx + '2'] = (half @ curl, None)
        for bn, (q, scl) in out.items():
            qq = conv(bn, q)
            prev = chans.get(bn, {}).get('q')
            if prev and prev[-1].dot(qq) < 0: qq = -qq
            chans.setdefault(bn, {'q': [], 's': []})['q'].append(qq)
            chans[bn]['s'].append(scl)
    for bn, ch in chans.items():
        path = 'pose.bones["%s"].rotation_quaternion' % bn
        for i in range(4): bake(arm, path, [q[i] for q in ch['q']], i)
        if ch['s'][0] is not None:
            for i in range(3): bake(arm, 'pose.bones["%s"].scale' % bn, [s_[i] for s_ in ch['s']], i)
    for i in range(3):
        bake(arm, 'location', [(A['loc'](f) + V(0, 0, A['hop'](f)))[i] for f in FRAMES], i)
    bake(arm, 'rotation_euler', [rad(A['rot'](f)) for f in FRAMES], 2)
    # mouth shapes
    key = C['mats'] and D.objects[C['name'] + '_mouth'].data.shape_keys
    for k in ('smile', 'frown', 'open', 'bigsmile'):
        bake(key, 'key_blocks["%s"].value' % k, [clamp(A[k](f)) for f in FRAMES])
    # glow (body + bulbs), colour warms
    for mn in ('skin', 'bulb'):
        ntree = C['mats'][mn].node_tree
        bake(ntree, 'nodes["GlowStrength"].outputs[0].default_value', [A['glow'](f) for f in FRAMES])
        c0 = V(C['glow']); c1 = V(C['glow_warm'])
        cols = [c0.lerp(c1, A['warm'](f)) for f in FRAMES]
        for i in range(3): bake(ntree, 'nodes["GlowColor"].outputs[0].default_value', [c[i] for c in cols], i)

def gust(f):
    g = 0.0
    if 96 <= f <= 150:
        env_ = smooth((f - 100) / 10) * (1 - smooth((f - 132) / 16))
        g = env_ * (5.0 + 2.5 * n1(f * 0.2, 7))
    return g + 0.6 * n1(f * 0.04, 8)

PIP['glow_warm'] = (1.0, 0.72, 0.3); PIP['curl'] = 6.0
BLOOM['glow_warm'] = (1.0, 0.55, 0.16); BLOOM['curl'] = 28.0
bake_character(PIP, P)
bake_character(BLOOM, B)

# ---------------- antenna touch (IK to a shared meeting point)
sc.frame_set(346)
dg = bpy.context.evaluated_depsgraph_get()
def tip_world(C, s):
    arm = C['arm']; pb = arm.pose.bones['ant%s2' % ('L' if s > 0 else 'R')]
    return arm.matrix_world @ pb.tail
bestd, pair = 9, None
for sp in (1, -1):
    for sb in (1, -1):
        d_ = (tip_world(PIP, sp) - tip_world(BLOOM, sb)).length
        if d_ < bestd: bestd, pair = d_, (sp, sb)
sp, sb = pair
tP, tB = tip_world(PIP, sp), tip_world(BLOOM, sb)
Mid = (tP + tB) / 2
print('tip distance before touch', (tP - tB).length)
u = (tP - tB).normalized()
rP = PIP['bulb'] * PIP['R']; rB = BLOOM['bulb'] * BLOOM['R']
targets = {}
for C, s, t in ((PIP, sp, Mid + u * rP * 0.95), (BLOOM, sb, Mid - u * rB * 0.95)):
    e = D.objects.new(C['name'] + '_touchTarget', None); link(e, chars); e.location = t; e.empty_display_size = 0.005
    arm = C['arm']; sfx = 'L' if s > 0 else 'R'
    pb = arm.pose.bones['ant%s2' % sfx]
    con = pb.constraints.new('IK'); con.target = e; con.chain_count = 2; con.use_tail = True
    bake_fn(arm, 'pose.bones["ant%s2"].constraints["IK"].influence' % sfx, K((1, 0), (334, 0), (346, 1), (360, 1), (372, 0)))
    base = arm.matrix_world @ arm.pose.bones['ant%s1' % sfx].head
    print('touch reach', C['name'], (t - base).length, 'chain', C['ants'][s]['L'])
SPARK_AT = Mid.copy()

# =================================================================== FX: sparks + fireflies
fxc = new_coll('FX')
fxm, nt, out = new_mat('Firefly light')
oi = node(nt, 'ShaderNodeObjectInfo')
sepc = node(nt, 'ShaderNodeSeparateColor'); L(nt, oi.outputs['Color'], sepc.inputs[0])
emi = node(nt, 'ShaderNodeEmission'); emi.inputs['Color'].default_value = (1.0, 0.7, 0.28, 1)
L(nt, math_node(nt, 'MULTIPLY', sepc.outputs[0], 40.0), emi.inputs['Strength']); L(nt, emi.outputs[0], out.inputs[0])
def ico(name, r, coll):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    ob = bm_obj(name, bm, coll); ob.data.materials.append(fxm); return ob

def anim_particle(ob, f0, f1, posfn, brightfn):
    fr = list(range(max(1, f0 - 1), min(NF, f1) + 1))
    for i in range(3):
        bake(ob, 'location', [posfn(f)[i] for f in fr], i, frames=fr)
        bake(ob, 'scale', [0.0 if f < f0 else max(0.0, min(1.0, brightfn(f) * 3)) for f in fr], i, frames=fr)
    bake(ob, 'color', [brightfn(f) for f in fr], 0, frames=fr)
    ob.color = (0, 1, 1, 1)

prng = random.Random(5)
for i in range(26):
    d = V(prng.gauss(0, 1), prng.gauss(0, 1), abs(prng.gauss(0, 1)) * 0.8 + 0.3).normalized()
    sp_ = prng.uniform(0.06, 0.16); life = prng.uniform(16, 30); t0 = 350 + prng.uniform(0, 3)
    ob = ico('Spark%02d' % i, 0.0011, fxc)
    def pos(f, d=d, sp_=sp_, t0=t0):
        t = max(0.0, (f - t0) / FPS); dist = sp_ * (1 - math.exp(-t * 3.0)) / 3.0
        return SPARK_AT + d * dist + V(0, 0, 0.02 * t)
    def br(f, t0=t0, life=life):
        if f < t0: return 0.0
        return max(0.0, 1 - (f - t0) / life) ** 1.5 * (0.7 + 0.3 * math.sin(f * 1.7 + i))
    anim_particle(ob, int(t0), int(t0 + life) + 2, pos, br)

for i in range(150):
    while True:
        a = prng.uniform(-math.pi, math.pi); r = prng.uniform(0.3, 2.4) ** 1.0
        x, y = r * math.sin(a), -r * math.cos(a) * 0.9 + 0.3
        if (x / 0.4) ** 2 + ((y - 0.02) / 0.34) ** 2 > 1: break
    z0 = ground_height(x, y) + prng.uniform(0.02, 0.09)
    t0 = prng.uniform(368, 455) if r > 0.6 else prng.uniform(362, 420)
    vz = prng.uniform(0.06, 0.16); fx_, fy_ = prng.uniform(0.3, 0.8), prng.uniform(0.3, 0.8); ph = prng.uniform(0, 6.28)
    ob = ico('Firefly%03d' % i, 0.0035, fxc)
    def pos(f, x=x, y=y, z0=z0, t0=t0, vz=vz, fx_=fx_, fy_=fy_, ph=ph):
        t = max(0.0, (f - t0) / FPS)
        return V(x + 0.05 * math.sin(fx_ * t * 6.28 + ph) * t, y + 0.05 * math.cos(fy_ * t * 6.28 + ph) * t, z0 + vz * t * (0.6 + 0.4 * t))
    def br(f, t0=t0, ph=ph):
        if f < t0: return 0.0
        return smooth((f - t0) / 10) * (0.55 + 0.45 * (0.5 + 0.5 * math.sin(f * 0.25 + ph * 3)))
    anim_particle(ob, int(t0), NF, pos, br)

# =================================================================== FOG, LIGHTS, WORLD
fogm, nt, out = new_mat('Forest fog')
pv = node(nt, 'ShaderNodeVolumePrincipled', {'Anisotropy': 0.45}, name='Fog')
pv.inputs['Color'].default_value = (0.7, 0.8, 1.0, 1); pv.inputs['Density'].default_value = 0.3
L(nt, pv.outputs[0], out.inputs['Volume'])
bpy.ops.mesh.primitive_cube_add(size=1)
fog = bpy.context.active_object; fog.name = 'FogVolume'; fog.scale = (16, 22, 7); fog.location = (0, 3, 3.3)
for c in fog.users_collection: c.objects.unlink(fog)
env.objects.link(fog); fog.data.materials.append(fogm)
fogkeys_d = K((1, 0.34), (300, 0.32), (360, 0.3), (420, 0.24), (480, 0.22))
_di = [i for i, s_ in enumerate(pv.inputs) if s_.name == 'Density'][0]
_ci = [i for i, s_ in enumerate(pv.inputs) if s_.name == 'Color'][0]
bake_fn(fogm.node_tree, 'nodes["Fog"].inputs[%d].default_value' % _di, fogkeys_d)
warmT = K((1, 0), (345, 0), (420, 1), (480, 1))
fc0, fc1 = V((0.68, 0.8, 1.0)), V((1.0, 0.82, 0.62))
for i in range(3):
    bake(fogm.node_tree, 'nodes["Fog"].inputs[%d].default_value' % _ci, [fc0.lerp(fc1, warmT(f))[i] for f in FRAMES], i)

world = D.worlds.new('Night'); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs[1].default_value = 1.0
w0, w1 = V((0.010, 0.016, 0.034)), V((0.026, 0.018, 0.02))
for i in range(3):
    bake(world.node_tree, 'nodes["Background"].inputs[0].default_value', [w0.lerp(w1, warmT(f))[i] for f in FRAMES], i)

lights = new_coll('Lights')
def add_light(name, typ, loc, target, energy, color, size=0.1, spot=None, blend=0.6):
    ld = D.lights.new(name, typ); ld.energy = energy; ld.color = color
    if typ == 'AREA': ld.shape = 'DISK'; ld.size = size
    else: ld.shadow_soft_size = size
    if typ == 'SPOT': ld.spot_size = rad(spot); ld.spot_blend = blend
    ob = D.objects.new(name, ld); link(ob, lights); ob.location = loc
    d = (V(target) - V(loc)).normalized()
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob

moon1 = add_light('MoonShaft1', 'SPOT', (-2.2, 5.6, 8.0), (0.0, 0.0, 0.1), 9000, (0.55, 0.7, 1.0), 0.1, 26, 0.4)
moon2 = add_light('MoonShaft2', 'SPOT', (2.6, 6.5, 8.2), (0.7, 0.9, 0.0), 6000, (0.5, 0.65, 1.0), 0.1, 24, 0.4)
key = add_light('Key', 'AREA', (-0.7, -0.85, 0.85), (0, 0, TOP + 0.04), 5.0, (0.6, 0.72, 1.0), 0.6)
warm = add_light('WarmFill', 'AREA', (0.75, -0.55, 0.45), (0, 0, TOP + 0.04), 0.0, (1.0, 0.68, 0.35), 0.5)
eyel = add_light('EyeLight', 'AREA', (0.1, -0.6, TOP + 0.1), (0, 0, TOP + 0.04), 0.4, (0.9, 0.95, 1.0), 0.06)
kE = K((1, 5.0), (345, 5.0), (400, 2.5), (480, 2.0))
bake_fn(key.data, 'energy', kE)
kc0, kc1 = V((0.6, 0.72, 1.0)), V((0.9, 0.75, 0.75))
for i in range(3): bake(key.data, 'color', [kc0.lerp(kc1, warmT(f))[i] for f in FRAMES], i)
bake_fn(warm.data, 'energy', K((1, 0.0), (350, 0.0), (400, 9.0), (480, 11.0)))
for L_, e0 in ((moon1, 9000), (moon2, 6000)):
    bake_fn(L_.data, 'energy', K((1, e0), (350, e0), (430, e0 * 0.45), (480, e0 * 0.4)))
    for i in range(3):
        c0 = V(L_.data.color); c1 = V((0.85, 0.82, 0.95))
        bake(L_.data, 'color', [c0.lerp(c1, warmT(f))[i] for f in FRAMES], i)
mg_ = K((1, 0.35), (350, 0.35), (420, 2.2), (480, 2.6))
bake_fn(mush.node_tree, 'nodes["MushGlow"].outputs[0].default_value', mg_)
mc0, mc1 = V((0.35, 0.8, 1.0)), V((1.0, 0.75, 0.35))
for i in range(3): bake(mush.node_tree, 'nodes["MushGlowColor"].outputs[0].default_value', [mc0.lerp(mc1, warmT(f))[i] for f in FRAMES], i)

# grass sway (gust in shot B)
for gi_, ob in enumerate(grass_vars):
    bake(ob.data.shape_keys, 'key_blocks["bend"].value',
         [0.25 * math.sin(2 * math.pi * f / (64 + 11 * gi_) + gi_) + 0.15 * gust(f) + 0.12 * n1(f * 0.08, 20 + gi_) for f in FRAMES])

# ---- leaf canopy: a holed occluder so the moon breaks into shafts through the fog
can_m = flat_material('Canopy', (0.01, 0.02, 0.008), 0.8)
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=160, y_segments=160, size=9.0)
for v in bm.verts: v.co.z = 5.6 + 0.4 * noise.noise(v.co * 0.4)
kill = []
for fce in bm.faces:
    c = fce.calc_center_median()
    nz_ = fbm(c * 0.9 + V(4, 2, 0), 3)
    hole = nz_ > 0.12
    for Lo in (moon1, moon2):
        a = Lo.location; b = V((0.0, 0.0, 0.1)); ab = (b - a).normalized()
        t_ = (c - a).dot(ab); dline = (c - (a + ab * t_)).length
        if dline < 0.35: hole = True
    if hole: kill.append(fce)
bmesh.ops.delete(bm, geom=kill, context='FACES')
canopy = bm_obj('Canopy', bm, env, smooth_shade=False); canopy.location = (0, 2, 0); canopy.data.materials.append(can_m)

# ---- emission: visible, but light is carried by explicit lights (fast, clean)
for m_ in D.materials:
    try: m_.cycles.emission_sampling = 'NONE'
    except Exception: pass
for C, A, mult in ((PIP, P, 0.04), (BLOOM, B, 0.04)):
    ld = D.lights.new(C['name'] + '_glowlight', 'POINT'); ld.shadow_soft_size = 0.03
    gl_ = D.objects.new(C['name'] + '_glowlight', ld); link(gl_, lights); gl_.visible_camera = False
    belly = (C['ctr'] + egg_point(V(0, -0.5, -0.866).normalized(), C) * 1.7)
    gl_.location = belly
    arm = C['arm']; gl_.parent = arm; gl_.parent_type = 'BONE'; gl_.parent_bone = 'body'
    b_ = arm.data.bones['body']
    gl_.matrix_parent_inverse = (b_.matrix_local @ Matrix.Translation((0, b_.length, 0))).inverted()
    boost = (lambda f: 1 + 9 * clamp((300 - f) / 10)) if A is B else (lambda f: 1.0)
    bake(ld, 'energy', [A['glow'](f) * mult * boost(f) for f in FRAMES])
    c0 = V(C['glow']); c1 = V(C['glow_warm'])
    for i in range(3): bake(ld, 'color', [c0.lerp(c1, A['warm'](f))[i] for f in FRAMES], i)

# =================================================================== CAMERAS
camc = new_coll('Cameras')
def camera(name, lens, fstop):
    cd = D.cameras.new(name); cd.lens = lens; cd.sensor_width = 36
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop; cd.dof.aperture_blades = 7; cd.dof.aperture_rotation = 0.3
    cd.clip_start = 0.01; cd.clip_end = 100
    ob = D.objects.new(name, cd); link(ob, camc); return ob

CAMDATA = {}
def animate_cam(cam, f0, f1, locs, tgts, focus=None):
    fr = list(range(f0, f1 + 1))
    lx = [K(*[(t, p[i]) for t, p in locs]) for i in range(3)]
    tx = [K(*[(t, p[i]) for t, p in tgts]) for i in range(3)]
    Lv, Rv, Fv = [], [], []
    prevq = None
    for f in fr:
        l = V([lx[i](f) for i in range(3)]); t = V([tx[i](f) for i in range(3)])
        q = (t - l).to_track_quat('-Z', 'Y')
        Lv.append(l); Rv.append(q)
        Fv.append(focus(f, l) if focus else (t - l).length)
    CAMDATA.update({f: (l, q, cam.data.lens) for f, l, q in zip(fr, Lv, Rv)})
    cam.rotation_mode = 'QUATERNION'
    for i in range(3): bake(cam, 'location', [v[i] for v in Lv], i, frames=fr)
    for i in range(4): bake(cam, 'rotation_quaternion', [q[i] for q in Rv], i, frames=fr)
    bake(cam.data, 'dof.focus_distance', Fv, frames=fr)

PH = TOP + 0.042   # Pip eye height
camA = camera('CamA_establish', 32, 4.0)
animate_cam(camA, 1, 96, [(1, (1.3, -4.6, 1.05)), (96, (0.45, -1.95, 0.5))], [(1, (0.0, 0.5, 0.4)), (96, (0.0, 0.0, TOP + 0.03))])
camB = camera('CamB_pip', 70, 3.2)
animate_cam(camB, 97, 216, [(97, (0.13, -0.64, TOP + 0.075)), (216, (0.09, -0.47, TOP + 0.065))],
            [(97, (0.0, -0.03, PH + 0.004)), (216, (0.0, -0.03, PH - 0.002))])
camC = camera('CamC_ots', 40, 2.8)
def focusC(f, l):
    pipd = (V((0, 0, PH)) - l).length
    bd = (B_loc(f) + V(0, 0, 0.03) - l).length
    return lerp(pipd, bd, smooth((f - 244) / 18))
animate_cam(camC, 217, 288, [(217, (0.075, 0.30, TOP + 0.07)), (288, (0.065, 0.26, TOP + 0.065))],
            [(217, (-0.15, -2.0, TOP + 0.12)), (288, (-0.15, -1.6, TOP + 0.08))], focus=focusC)
camD = camera('CamD_two', 55, 4.0)
animate_cam(camD, 289, 408, [(289, (0.02, -0.56, TOP + 0.07)), (345, (0.0, -0.5, TOP + 0.065)), (408, (-0.01, -0.44, TOP + 0.062))],
            [(289, (-0.04, -0.02, TOP + 0.04)), (408, (-0.042, -0.018, TOP + 0.045))])
camE = camera('CamE_crane', 28, 5.6)
animate_cam(camE, 409, 480, [(409, (0.22, -0.72, TOP + 0.12)), (480, (0.6, -1.95, 1.0))],
            [(409, (-0.04, 0.0, TOP + 0.05)), (480, (-0.05, 0.05, TOP + 0.16))],
            focus=lambda f, l: (V((-0.04, 0, TOP + 0.04)) - l).length)
for nm_, f_, cam in (('A', 1, camA), ('B', 97, camB), ('C', 217, camC), ('D', 289, camD), ('E', 409, camE)):
    mk = sc.timeline_markers.new(nm_, frame=f_); mk.camera = cam
sc.camera = camA
# catch-light follows the active camera
eyepos = {1: (0.4, -1.4, 0.5), 97: (0.16, -0.55, TOP + 0.1), 217: (-0.15, -0.6, TOP + 0.12), 289: (0.03, -0.45, TOP + 0.1), 409: (0.2, -0.6, TOP + 0.15)}
def eyeloc(f):
    k = max(k for k in eyepos if k <= f); return eyepos[k]
for i in range(3): bake(eyel, 'location', [eyeloc(f)[i] for f in FRAMES], i)
eyel.constraints.new('TRACK_TO').target = PIP['arm']
eyel.constraints[0].track_axis = 'TRACK_NEGATIVE_Z'; eyel.constraints[0].up_axis = 'UP_Y'

# =================================================================== RENDER SETTINGS
r = sc.render
r.engine = 'CYCLES'
cy = sc.cycles
cy.device = 'CPU'
cy.samples = int(os.environ.get('GLOW_SAMPLES', 12))
cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02; cy.adaptive_min_samples = 16
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try:
    cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'; cy.denoising_quality = 'HIGH'
except Exception: pass
cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.volume_bounces = 0
cy.transparent_max_bounces = 8
cy.sample_clamp_indirect = 4.0; cy.blur_glossy = 0.8
cy.caustics_reflective = False; cy.caustics_refractive = False
cy.volume_step_rate = 2.0
cy.use_light_tree = True
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
r.resolution_x = int(os.environ.get('GLOW_W', 960)); r.resolution_y = int(os.environ.get('GLOW_H', 540))
r.use_persistent_data = True
r.filepath = '/tmp/claude-0/glow/frames/f_'
r.resolution_percentage = 100
r.film_transparent = False
r.image_settings.file_format = 'PNG'; r.image_settings.color_depth = '8'
r.dither_intensity = 1.0
sc.view_settings.view_transform = 'AgX'
for lk_ in ('AgX - Medium High Contrast', 'Medium High Contrast', 'AgX - Base Contrast'):
    try: sc.view_settings.look = lk_; break
    except Exception: pass
sc.view_settings.exposure = 0.6

# compositor: soft bloom
sc.use_nodes = True
ct = sc.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers'); comp = ct.nodes.new('CompositorNodeComposite')
gl = ct.nodes.new('CompositorNodeGlare')
try: gl.glare_type = 'BLOOM'
except Exception: gl.glare_type = 'FOG_GLOW'
for attr_, val in (('quality', 'HIGH'), ('threshold', 1.2), ('size', 8), ('mix', -0.75)):
    try: setattr(gl, attr_, val)
    except Exception: pass
for nm_, val in (('Threshold', 1.2), ('Strength', 0.35), ('Size', 0.6)):
    if nm_ in gl.inputs:
        try: gl.inputs[nm_].default_value = val
        except Exception: pass
ct.links.new(rl.outputs['Image'], gl.inputs['Image']); ct.links.new(gl.outputs['Image'], comp.inputs['Image'])

import json
ad_ = {'pip_glow': [P['glow'](f) for f in FRAMES], 'pip_flap': [P['flap'](f) for f in FRAMES],
       'bloom_flap': [B['flap'](f) for f in FRAMES], 'bloom_dist': [], 'bloom_pan': []}
for f in FRAMES:
    l, q, lens = CAMDATA[f]
    rel = q.to_matrix().transposed() @ (B_loc(f) - l)
    ad_['bloom_dist'].append(rel.length)
    ad_['bloom_pan'].append(max(-1, min(1, (rel.x / max(-rel.z, 0.01)) * lens / 18.0)))
sc.frame_set(1)
out_path = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '/tmp/glow.blend'
bpy.ops.wm.save_as_mainfile(filepath=out_path)
json.dump(ad_, open(os.path.join(os.path.dirname(out_path), 'anim_data.json'), 'w'))
print('SAVED', out_path)
