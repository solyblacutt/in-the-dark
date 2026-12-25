"""Plaza de la República / Obelisco de Buenos Aires, night scene with a camera pull-back.

Run:  python build_obelisco.py [--still N] [--samples S] [--res WxH] [--out DIR] [--anim]
Units are meters. X = east, Y = north. Obelisk at the origin.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector

args = sys.argv[1:]
def arg(name, default):
    return args[args.index(name) + 1] if name in args else default
OUT = arg('--out', '/home/user/obelisco/out')
SAMPLES = int(arg('--samples', '24'))
RW, RH = map(int, arg('--res', '1280x720').split('x'))
os.makedirs(OUT, exist_ok=True)
random.seed(1936)  # the obelisk was built in 1936

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
col = scn.collection

# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.6, emit=None, strength=0.0, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metallic
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = strength
    return m

M_STONE = mat('obelisk_stone', (0.82, 0.80, 0.74), 0.55)
def _stone(m):
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Scale'].default_value = 1.0; br.inputs['Mortar Size'].default_value = 0.012
    br.inputs['Brick Width'].default_value = 1.6; br.inputs['Row Height'].default_value = 0.55
    br.inputs['Color1'].default_value = (0.80, 0.78, 0.72, 1); br.inputs['Color2'].default_value = (0.74, 0.72, 0.66, 1)
    br.inputs['Mortar'].default_value = (0.45, 0.44, 0.41, 1); br.offset = 0.5
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (math.radians(90), 0, 0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], br.inputs['Vector'])
    nt.links.new(br.outputs['Color'], b.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.25
    nt.links.new(br.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
_stone(M_STONE)
M_DARK = mat('opening', (0.01, 0.01, 0.012), 0.4)
M_ASPH = mat('asphalt', (0.035, 0.036, 0.04), 0.75)
M_WALK = mat('sidewalk', (0.22, 0.21, 0.2), 0.85)
M_PAVE = mat('plaza_paving', (0.42, 0.4, 0.37), 0.7)
M_GRASS = mat('grass', (0.03, 0.07, 0.025), 0.9)
M_LINE = mat('road_line', (0.75, 0.75, 0.72), 0.6)
M_LAMP = mat('street_lamp', (1, 1, 1), 0.5, (1.0, 0.86, 0.68), 25)
M_POLE = mat('pole', (0.05, 0.05, 0.055), 0.4, metallic=0.8)
M_LEAF = mat('tipa_leaves', (0.025, 0.06, 0.022), 0.8)
M_JACA = mat('jacaranda', (0.22, 0.09, 0.42), 0.8)
M_TRUNK = mat('trunk', (0.05, 0.035, 0.025), 0.9)
M_GLASS = mat('station_glass', (0.3, 0.35, 0.4), 0.1, (0.55, 0.75, 1.0), 1.5)
M_HEAD = mat('headlight', (1, 1, 1), 0.3, (1.0, 0.95, 0.85), 40)
M_TAIL = mat('taillight', (1, 0, 0), 0.3, (1.0, 0.05, 0.02), 25)

def billboard_mat(name, c1, c2):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); grad = nt.nodes.new('ShaderNodeTexGradient')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(tc.outputs['UV'], grad.inputs['Vector']); nt.links.new(grad.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 2.2
    b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    return m

# Building material: facade tone per building, procedural window grid from UVs in meters
def building_material():
    m = bpy.data.materials.new('buildings'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    b = N['Principled BSDF']
    def node(t, **kw):
        n = N.new(t)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def math_(op, a, bb=None, clamp=False):
        n = node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, bb)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: Lk(v, n.inputs[i])
        return n.outputs[0]
    uv = node('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    sep = node('ShaderNodeSeparateXYZ'); Lk(uv.outputs['UV'], sep.inputs[0])
    u, v = sep.outputs['X'], sep.outputs['Y']
    seed = node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='seed').outputs['Fac']
    wall = node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='wall').outputs['Fac']
    bay = node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='bay').outputs['Fac']
    lit_ratio = node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='lit').outputs['Fac']

    ub = math_('DIVIDE', u, bay); vf = math_('DIVIDE', v, 3.0)
    fu, fv = math_('FRACT', ub), math_('FRACT', vf)
    cu, cv = math_('FLOOR', ub), math_('FLOOR', vf)
    inu = math_('MULTIPLY', math_('GREATER_THAN', fu, 0.18), math_('LESS_THAN', fu, 0.82))
    inv = math_('MULTIPLY', math_('GREATER_THAN', fv, 0.28), math_('LESS_THAN', fv, 0.85))
    above_shop = math_('GREATER_THAN', v, 4.2)
    mask = math_('MULTIPLY', math_('MULTIPLY', inu, inv), math_('MULTIPLY', above_shop, math_('GREATER_THAN', wall, 0.5)))

    comb = node('ShaderNodeCombineXYZ'); Lk(cu, comb.inputs[0]); Lk(cv, comb.inputs[1])
    Lk(math_('MULTIPLY', seed, 977.0), comb.inputs[2])
    wn = node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); Lk(comb.outputs[0], wn.inputs['Vector'])
    lit = math_('GREATER_THAN', wn.outputs['Value'], math_('SUBTRACT', 1.0, lit_ratio))
    warm = node('ShaderNodeValToRGB')
    e = warm.color_ramp.elements
    e[0].color = (1.0, 0.62, 0.30, 1); e[1].color = (0.80, 0.88, 1.0, 1); e[1].position = 0.85
    e.new(0.55).color = (1.0, 0.82, 0.58, 1)
    Lk(wn.outputs['Color'], warm.inputs['Fac'])
    win_strength = math_('MULTIPLY', math_('MULTIPLY', lit, mask), math_('ADD', 1.2, math_('MULTIPLY', wn.outputs['Value'], 3.0)))

    # ground-floor shop fronts: lit bands per 6 m bay
    shop_band = math_('MULTIPLY', math_('GREATER_THAN', v, 0.6), math_('LESS_THAN', v, 3.4))
    shop_cell = node('ShaderNodeCombineXYZ'); Lk(math_('FLOOR', math_('DIVIDE', u, 6.0)), shop_cell.inputs[0])
    Lk(math_('MULTIPLY', seed, 431.0), shop_cell.inputs[1])
    wn2 = node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); Lk(shop_cell.outputs[0], wn2.inputs['Vector'])
    shop = math_('MULTIPLY', math_('MULTIPLY', shop_band, math_('GREATER_THAN', wn2.outputs['Value'], 0.45)),
                 math_('MULTIPLY', math_('GREATER_THAN', wall, 0.5), math_('GREATER_THAN', math_('FRACT', math_('DIVIDE', u, 6.0)), 0.08)))
    shop_s = math_('MULTIPLY', shop, 2.2)

    total = math_('ADD', win_strength, shop_s)
    Lk(total, b.inputs['Emission Strength'])
    Lk(warm.outputs['Color'], b.inputs['Emission Color'])

    # facade tone: concrete, sandstone, brick-ish, pale render
    tone = node('ShaderNodeValToRGB'); te = tone.color_ramp.elements
    te[0].color = (0.16, 0.15, 0.14, 1); te[1].color = (0.50, 0.47, 0.42, 1)
    te.new(0.3).color = (0.34, 0.25, 0.19, 1); te.new(0.6).color = (0.40, 0.39, 0.37, 1)
    Lk(seed, tone.inputs['Fac'])
    glassmix = node('ShaderNodeMix', data_type='RGBA')
    glassmix.inputs['B'].default_value = (0.015, 0.02, 0.03, 1)
    Lk(math_('MAXIMUM', mask, shop), glassmix.inputs['Factor']); Lk(tone.outputs['Color'], glassmix.inputs['A'])
    Lk(glassmix.outputs['Result'], b.inputs['Base Color'])
    rough = node('ShaderNodeMapRange')
    Lk(math_('MAXIMUM', mask, shop), rough.inputs['Value'])
    rough.inputs['To Min'].default_value = 0.85; rough.inputs['To Max'].default_value = 0.12
    Lk(rough.outputs['Result'], b.inputs['Roughness'])
    return m

M_BUILD = building_material()

# ---------------------------------------------------------------- mesh helpers
def new_obj(name, bm, material, parent_col=col):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); parent_col.objects.link(ob)
    if isinstance(material, list):
        for mm in material: me.materials.append(mm)
    else:
        me.materials.append(material)
    return ob

def box(bm, x0, y0, x1, y1, z0, z1):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return prism(bm, pts, z0, z1)

def prism(bm, pts, z0, z1):
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    faces = []
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    faces.append(bm.faces.new(hi))
    faces.append(bm.faces.new(list(reversed(lo))))
    return faces

def flat(name, x0, y0, x1, y1, z, material):
    bm = bmesh.new(); box(bm, x0, y0, x1, y1, z - 0.02, z); return new_obj(name, bm, material)

# ---------------------------------------------------------------- the obelisk
def obelisk():
    bm = bmesh.new()
    base, top_w, shaft_h, total_h = 6.8, 3.5, 63.5, 67.5
    hb, ht = base / 2, top_w / 2
    lo = [bm.verts.new(p) for p in [(-hb, -hb, 0), (hb, -hb, 0), (hb, hb, 0), (-hb, hb, 0)]]
    hi = [bm.verts.new(p) for p in [(-ht, -ht, shaft_h), (ht, -ht, shaft_h), (ht, ht, shaft_h), (-ht, ht, shaft_h)]]
    apex = bm.verts.new((0, 0, total_h))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bm.faces.new((hi[i], hi[j], apex))
    bm.faces.new(list(reversed(lo)))
    # stone course lines: subdivide shaft horizontally for subtle bevel-like banding
    ob = new_obj('Obelisco', bm, M_STONE)
    # low plinth step
    bm = bmesh.new(); box(bm, -4.6, -4.6, 4.6, 4.6, 0, 0.45); box(bm, -5.6, -5.6, 5.6, 5.6, 0, 0.2)
    new_obj('Obelisco_plinth', bm, M_STONE)
    # door on the west face and the single small window on each face near the top
    bm = bmesh.new()
    box(bm, -hb - 0.03, -0.75, -hb + 0.02, 0.75, 0.45, 3.2)
    for sgn, axis in [(1, 'x'), (-1, 'x'), (1, 'y'), (-1, 'y')]:
        w = ht + (base - top_w) / 2 * (1 - 61.0 / shaft_h) + 0.02
        if axis == 'x':
            box(bm, sgn * w - 0.05, -0.35, sgn * w + 0.05, 0.35, 60.6, 61.6)
        else:
            box(bm, -0.35, sgn * w - 0.05, 0.35, sgn * w + 0.05, 60.6, 61.6)
    new_obj('Obelisco_openings', bm, M_DARK)
    return ob

obelisk()

# ---------------------------------------------------------------- streets and plaza
FAC = 70.0          # 9 de Julio facade line (|x|)
COR = 15.0          # Corrientes half width
DIAG = Vector((math.cos(math.radians(-45)), math.sin(math.radians(-45)), 0))  # Diagonal Norte, toward Plaza de Mayo
DIAG_HW = 16.5
PITCH, BLOCK = 129.9, 112.6   # classic Buenos Aires grid: 129.9 m between street axes
EXT = 1150

def perp(x, y):   # signed distance to Diagonal Norte axis
    return x * DIAG.y - y * DIAG.x
def along(x, y):
    return x * DIAG.x + y * DIAG.y

flat('ground_asphalt', -EXT - 200, -EXT - 200, EXT + 200, EXT + 200, 0.0, M_ASPH)

# 9 de Julio cross-section, west to east
strips = [(-70, -66, M_WALK, 0.15), (-50, -42, M_GRASS, 0.18), (-18, -12, M_GRASS, 0.18), (-3, 3, M_WALK, 0.2),
          (12, 18, M_GRASS, 0.18), (42, 50, M_GRASS, 0.18), (66, 70, M_WALK, 0.15)]
PLAZA_A, PLAZA_B = 20.0, 70.0   # oval island semi-axes (x, y)
for i, (a, b, m, z) in enumerate(strips):
    for ys, ye in [(-EXT, -PLAZA_B - 6), (PLAZA_B + 6, EXT)] if abs(a) < 20 else [(-EXT, EXT)]:
        flat(f'9dejulio_strip_{i}_{ys:.0f}', a, ys, b, ye, z, m)

# lane dashes on 9 de Julio
bm = bmesh.new()
for xl in [-38, -34, -30, -26, -22, 22, 26, 30, 34, 38, -62, -58, -54, 54, 58, 62]:
    y = -EXT
    while y < EXT:
        if True:
            box(bm, xl - 0.08, y, xl + 0.08, y + 4.5, 0.0, 0.012)
        y += 12
new_obj('lane_marks', bm, M_LINE)

# Plaza de la República: oval island, paving inside a ring of grass, paths
def oval(bm, a, b, z0, z1, n=96):
    pts = [(a * math.cos(2 * math.pi * k / n), b * math.sin(2 * math.pi * k / n)) for k in range(n)]
    prism(bm, pts, z0, z1)
bm = bmesh.new(); oval(bm, PLAZA_A, PLAZA_B, 0, 0.2); new_obj('plaza_curb', bm, M_WALK)
bm = bmesh.new(); oval(bm, PLAZA_A - 2, PLAZA_B - 2, 0.2, 0.24); new_obj('plaza_grass', bm, M_GRASS)
bm = bmesh.new(); oval(bm, 12, 12, 0.24, 0.27); new_obj('plaza_center_paving', bm, M_PAVE)
bm = bmesh.new()
for ang in [math.radians(a) for a in (90, 270, 0, 180)]:
    dx, dy = math.cos(ang), math.sin(ang)
    L = PLAZA_B - 3 if abs(dy) > .5 else PLAZA_A - 3
    w = 2.0
    pts = [(dx * 11 - dy * w, dy * 11 + dx * w), (dx * L - dy * w, dy * L + dx * w), (dx * L + dy * w, dy * L - dx * w), (dx * 11 + dy * w, dy * 11 - dx * w)]
    prism(bm, pts, 0.24, 0.27)
new_obj('plaza_paths', bm, M_PAVE)

# Corrientes sidewalks and crosswalks
for sgn in (1, -1):
    flat(f'corrientes_walk_e{sgn}', FAC, sgn * COR - (4 if sgn > 0 else 0), EXT, sgn * COR + (0 if sgn > 0 else 4), 0.15, M_WALK)
    flat(f'corrientes_walk_w{sgn}', -EXT, sgn * COR - (4 if sgn > 0 else 0), -FAC, sgn * COR + (0 if sgn > 0 else 4), 0.15, M_WALK)
bm = bmesh.new()
for yc in (PLAZA_B + 10, -PLAZA_B - 10):
    for k in range(28):
        x = -42 + k * 3
        box(bm, x, yc - 3, x + 1.5, yc + 3, 0, 0.012)
for xc in (FAC + 6, -FAC - 6):
    for k in range(10):
        y = -COR + 1 + k * 3
        box(bm, xc - 3, y, xc + 3, y + 1.5, 0, 0.012)
new_obj('crosswalks', bm, M_LINE)

# Diagonal Norte sidewalks
bm = bmesh.new()
for side in (1, -1):
    o = side * (DIAG_HW - 2)
    p0 = Vector((70, 0, 0)) + Vector((-DIAG.y, DIAG.x, 0)) * o
    nrm = Vector((-DIAG.y, DIAG.x, 0)) * side * 4
    L0, L1 = 75, EXT * 1.4
    q = [p0 + DIAG * 0, p0 + DIAG * L1, p0 + DIAG * L1 + nrm, p0 + nrm]
    base = Vector((-DIAG.y, DIAG.x, 0)) * side * (DIAG_HW - 4)
    q = [DIAG * L0 + base, DIAG * L1 + base, DIAG * L1 + base + nrm, DIAG * L0 + base + nrm]
    prism(bm, [(v.x, v.y) for v in q], 0, 0.15)
new_obj('diagonal_walks', bm, M_WALK)

# Metrobus stations on the central median
bm_g, bm_r = bmesh.new(), bmesh.new()
for yc in (-PLAZA_B - 60, PLAZA_B + 60, -PLAZA_B - 260, PLAZA_B + 260, PLAZA_B + 480, -PLAZA_B - 480):
    box(bm_r, -3.2, yc - 35, 3.2, yc + 35, 3.4, 3.6)
    for x in (-2.6, 2.6):
        box(bm_g, x - 0.05, yc - 33, x + 0.05, yc + 33, 0.9, 3.2)
new_obj('metrobus_roofs', bm_r, M_POLE)
new_obj('metrobus_glass', bm_g, M_GLASS)

# ---------------------------------------------------------------- street lamps
bm_p, bm_l = bmesh.new(), bmesh.new()
def lamp(x, y, h=10, arm=(0, 0)):
    box(bm_p, x - 0.12, y - 0.12, x + 0.12, y + 0.12, 0, h)
    lx, ly = x + arm[0], y + arm[1]
    box(bm_p, min(x, lx) - .06, min(y, ly) - .06, max(x, lx) + .06, max(y, ly) + .06, h - 0.1, h)
    box(bm_l, lx - 0.35, ly - 0.2, lx + 0.35, ly + 0.2, h - 0.35, h - 0.1)
for y in range(-EXT + 20, EXT, 36):
    for x, ax in [(-15, -2.5), (15, 2.5), (-46, 2.5), (46, -2.5), (-68, 2.0), (68, -2.0)]:
        if abs(y) < PLAZA_B + 10 and abs(x) < 20: continue
        lamp(x, y, 11, (ax, 0))
for k in range(24):
    a = 2 * math.pi * k / 24
    lamp((PLAZA_A + 1) * math.cos(a), (PLAZA_B + 1) * math.sin(a), 8)
for x in range(int(FAC) + 10, EXT, 30):
    for sgn in (1, -1):
        lamp(x, sgn * (COR - 1), 9, (0, -sgn * 2)); lamp(-x, sgn * (COR - 1), 9, (0, -sgn * 2))
for t in range(90, int(EXT * 1.3), 32):
    for side in (1, -1):
        p = DIAG * t + Vector((-DIAG.y, DIAG.x, 0)) * side * (DIAG_HW - 2)
        lamp(p.x, p.y, 9)
new_obj('lamp_poles', bm_p, M_POLE)
new_obj('lamp_heads', bm_l, M_LAMP)

# obelisk uplights
for dx, dy in [(1, 1), (1, -1), (-1, 1), (-1, -1)]:
    ld = bpy.data.lights.new(f'uplight_{dx}{dy}', 'SPOT')
    ld.energy = 2200000 / 40; ld.spot_size = math.radians(26); ld.spot_blend = 0.6
    ld.color = (1.0, 0.93, 0.82); ld.shadow_soft_size = 0.3
    lo = bpy.data.objects.new(ld.name, ld); col.objects.link(lo)
    lo.location = (dx * 14, dy * 14, 0.4)
    direction = Vector((0, 0, 42)) - lo.location
    lo.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
# a warm fill so the plaza reads at night
for i, (x, y) in enumerate([(0, 60), (0, -60), (0, 0)]):
    ld = bpy.data.lights.new(f'plaza_fill_{i}', 'POINT'); ld.energy = 60000; ld.color = (1.0, 0.85, 0.65); ld.shadow_soft_size = 6
    lo = bpy.data.objects.new(ld.name, ld); col.objects.link(lo); lo.location = (x, y, 14)

# ---------------------------------------------------------------- trees (tipas and jacarandas in bloom)
def make_tree_proto(name, leaf_mat, r):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in bm.verts:
        n = v.co.normalized()
        v.co = n * r * (0.82 + 0.3 * random.random())
        v.co.z *= 0.75
        v.co.z += 5.5
    trunk = bmesh.new()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(leaf_mat); me.materials.append(M_TRUNK)
    tb = bmesh.new(); tb.from_mesh(me)
    for f in box(tb, -0.25, -0.25, 0.25, 0.25, 0, 4.2):
        f.material_index = 1
    tb.to_mesh(me); tb.free()
    for p in me.polygons: p.use_smooth = False
    return me
protos = [make_tree_proto('tipa_a', M_LEAF, 4.8), make_tree_proto('tipa_b', M_LEAF, 3.9), make_tree_proto('jacaranda', M_JACA, 3.6)]
trees = bpy.data.collections.new('trees'); col.children.link(trees)
def tree(x, y):
    me = protos[2] if random.random() < 0.18 else protos[random.randint(0, 1)]
    ob = bpy.data.objects.new('tree', me); trees.objects.link(ob)
    ob.location = (x + random.uniform(-1, 1), y + random.uniform(-1, 1), 0.18)
    s = random.uniform(0.8, 1.25); ob.scale = (s, s, s * random.uniform(0.9, 1.1))
    ob.rotation_euler.z = random.uniform(0, 6.3)
for y in range(-EXT + 5, EXT, 11):
    for x in (-46, -15, 15, 46):
        if abs(y) < PLAZA_B + 8 and abs(x) < 20: continue
        tree(x, y)
for k in range(30):
    a = 2 * math.pi * (k + 0.5) / 30
    tree((PLAZA_A - 5) * math.cos(a), (PLAZA_B - 6) * math.sin(a))

# ---------------------------------------------------------------- buildings
bmB = bmesh.new()
uvl = bmB.loops.layers.uv.new('UVMap')
A_seed = bmB.faces.layers.float.new('seed')
A_wall = bmB.faces.layers.float.new('wall')
A_bay = bmB.faces.layers.float.new('bay')
A_lit = bmB.faces.layers.float.new('lit')

def building(pts, z0, z1, seed, bay=2.9, lit=0.32):
    faces = prism(bmB, pts, z0, z1)
    n = len(pts)
    acc = 0.0
    for i in range(n):
        f = faces[i]
        a, b = Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        L = (b - a).length
        # loops order: lo[i], lo[j], hi[j], hi[i]
        coords = [(acc, z0), (acc + L, z0), (acc + L, z1), (acc, z1)]
        for loop, c in zip(f.loops, coords):
            loop[uvl].uv = c
        f[A_wall] = 1.0
        acc += L + 1.7
    for f in faces[n:]:
        f[A_wall] = 0.0
        for loop in f.loops: loop[uvl].uv = (0, -100)
    for f in faces:
        f[A_seed] = seed; f[A_bay] = bay; f[A_lit] = lit

def rot_rect(cx, cy, ux, uy, w, d):
    """rectangle with front edge centered at (cx,cy), front along (ux,uy), depth inward along the left normal"""
    nx, ny = -uy, ux
    hw = w / 2
    return [(cx - ux * hw, cy - uy * hw), (cx + ux * hw, cy + uy * hw),
            (cx + ux * hw + nx * d, cy + uy * hw + ny * d), (cx - ux * hw + nx * d, cy - uy * hw + ny * d)]

def tower(pts_front, floors, seed, setback_dir, lit, bay=2.9, facing_avenue=False):
    h = floors * 3.0 + 1.2
    building(pts_front, 0, h, seed, bay, lit)
    # roof details: water tanks / machine rooms, and a stepped crown on taller ones
    cxp = sum(p[0] for p in pts_front) / 4; cyp = sum(p[1] for p in pts_front) / 4
    if floors >= 14 and random.random() < 0.65:
        sx, sy = setback_dir
        k = 0.72
        inner = [(cxp + (p[0] - cxp) * k + sx * 1.0, cyp + (p[1] - cyp) * k + sy * 1.0) for p in pts_front]
        extra = random.randint(2, 4)
        building(inner, h, h + extra * 3.0, seed, bay, lit)
        h += extra * 3.0
    if random.random() < 0.7:
        r = random.uniform(1.4, 2.4)
        building([(cxp - r, cyp - r), (cxp + r, cyp - r), (cxp + r, cyp + r), (cxp - r, cyp + r)], h, h + random.uniform(2.5, 4.5), seed, 99, 0.0)

def in_diag_zone(x, y, margin):
    return along(x, y) > 40 and abs(perp(x, y)) < DIAG_HW + margin

def block_lots(x0, y0, x1, y1, dist):
    """Buenos Aires block: 8.66 m lots around the perimeter, interior courtyard."""
    sides = [((x0, y0), (1, 0), x1 - x0), ((x1, y0), (0, 1), y1 - y0), ((x1, y1), (-1, 0), x1 - x0), ((x0, y1), (0, -1), y1 - y0)]
    lot = 8.66
    for si, ((sx, sy), (ux, uy), length) in enumerate(sides):
        depth_main = random.uniform(18, 28)
        start = 0.0 if si % 2 == 0 else depth_main
        end = length if si % 2 == 0 else length - depth_main
        pos = start
        while pos < end - 3:
            merge = random.choice((1, 1, 2, 2, 3)) if dist < 700 else random.choice((3, 4, 6))
            w = min(lot * merge, end - pos)
            fx, fy = sx + ux * (pos + w / 2), sy + uy * (pos + w / 2)
            if in_diag_zone(fx, fy, 34):
                pos += w; continue
            # what does this lot face?
            facing_9j = abs(abs(fx) - FAC) < 1 and ux == 0
            facing_cor = abs(abs(fy) - COR) < 1 and uy == 0
            near = max(0, 1 - dist / 900)
            if facing_9j or facing_cor:
                floors = random.choice([8, 9, 10, 11, 12, 12, 13, 14, 15, 16, 18, 22])
            else:
                floors = int(random.triangular(3, 12 + 4 * near, 6 + 3 * near))
                if random.random() < 0.025 * (0.5 + near): floors = random.randint(18, 28)
            d = depth_main if si % 2 == 0 else random.uniform(16, 26)
            # inward normal for a counter-clockwise block is the left normal of (ux,uy)
            pts = rot_rect(fx, fy, ux, uy, w - 0.15, d)
            lit = random.uniform(0.08, 0.3)
            bay = random.choice((2.6, 2.9, 2.9, 3.4, 4.3))
            tower(pts, floors, random.random(), (-uy * -1, ux * -1), lit, bay)
            pos += w

# blocks east/west of 9 de Julio, north/south of Corrientes
xs_e = [FAC + i * PITCH for i in range(9)]
ys_n = [COR + i * PITCH for i in range(9)]
for xs in xs_e:
    for ys in ys_n:
        for sx in (1, -1):
            for sy in (1, -1):
                x0, x1 = sorted((sx * xs, sx * (xs + BLOCK)))
                y0, y1 = sorted((sy * ys, sy * (ys + BLOCK)))
                cxm, cym = (x0 + x1) / 2, (y0 + y1) / 2
                dist = math.hypot(cxm, cym)
                if dist > EXT: continue
                block_lots(x0, y0, x1, y1, dist)

# Diagonal Norte: the uniform-cornice buildings facing the diagonal, angled to it
for side in (1, -1):
    t = 82.0
    nrm = Vector((-DIAG.y, DIAG.x, 0)) * side
    while t < EXT * 1.25:
        w = 8.66 * random.choice((2, 3, 3, 4))
        front = DIAG * (t + w / 2) + nrm * (DIAG_HW + 2)
        ux, uy = (DIAG.x, DIAG.y) if side > 0 else (-DIAG.x, -DIAG.y)
        pts = rot_rect(front.x, front.y, ux, uy, w - 0.2, random.uniform(20, 30))
        floors = random.choice((10, 10, 11, 11, 12))   # Diagonal Norte keeps an even cornice line
        tower(pts, floors, random.random(), (0, 0), random.uniform(0.12, 0.32), 2.9)
        # domed corner pavilion now and then
        if random.random() < 0.12:
            c = DIAG * (t + w / 2) + nrm * (DIAG_HW + 8)
            r = 4.0
            building([(c.x - r, c.y - r), (c.x + r, c.y - r), (c.x + r, c.y + r), (c.x - r, c.y + r)], floors * 3 + 1.2, floors * 3 + 9, random.random(), 2.9, 0.0)
        t += w

B = new_obj('buildings', bmB, M_BUILD)
for p in B.data.polygons: p.use_smooth = False

# Billboards on the corner block north-east of the plaza (no brands, just light)
bb_mats = [billboard_mat('bb_red', (0.9, 0.05, 0.05), (1.0, 0.45, 0.1)), billboard_mat('bb_teal', (0.0, 0.5, 0.55), (0.2, 0.9, 0.8)),
           billboard_mat('bb_gold', (1.0, 0.7, 0.1), (1.0, 0.95, 0.6)), billboard_mat('bb_blue', (0.05, 0.15, 0.9), (0.5, 0.2, 0.9))]
def billboard(x, y0, y1, z0, z1, m):
    bm = bmesh.new(); box(bm, x - 0.35, y0, x - 0.05, y1, z0, z1)
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = ((l.vert.co.y - y0) / (y1 - y0), (l.vert.co.z - z0) / (z1 - z0))
    new_obj('billboard', bm, m)
billboard(FAC, 20, 34, 18, 30, bb_mats[0]); billboard(FAC, 36, 48, 14, 24, bb_mats[1])
billboard(FAC, 52, 60, 26, 40, bb_mats[2]); billboard(FAC, 18, 30, 33, 41, bb_mats[3])
billboard(-FAC + 0.4, -40, -28, 20, 30, bb_mats[2])

# ---------------------------------------------------------------- traffic (moving cars with lights)
car_body = [mat(f'car_{i}', c, 0.25, metallic=0.6) for i, c in enumerate([(0.02, 0.02, 0.02), (0.5, 0.5, 0.52), (0.4, 0.03, 0.03), (0.05, 0.1, 0.25), (0.9, 0.9, 0.88), (0.75, 0.6, 0.05)])]
FRAMES = 192
scn.frame_start, scn.frame_end = 1, FRAMES
scn.render.fps = 24
def car_mesh(mi):
    bm = bmesh.new()
    for f in box(bm, -2.2, -0.9, 2.2, 0.9, 0.3, 1.1): f.material_index = 0
    for f in box(bm, -1.2, -0.8, 1.0, 0.8, 1.1, 1.55): f.material_index = 0
    for f in box(bm, 2.18, -0.8, 2.25, -0.5, 0.6, 0.85): f.material_index = 1
    for f in box(bm, 2.18, 0.5, 2.25, 0.8, 0.6, 0.85): f.material_index = 1
    for f in box(bm, -2.25, -0.85, -2.18, 0.85, 0.75, 0.9): f.material_index = 2
    me = bpy.data.meshes.new(f'car{mi}'); bm.to_mesh(me); bm.free()
    for m in (car_body[mi], M_HEAD, M_TAIL): me.materials.append(m)
    return me
cars = [car_mesh(i) for i in range(len(car_body))]
def bus_mesh():
    bm = bmesh.new()
    for f in box(bm, -6, -1.3, 6, 1.3, 0.4, 3.2): f.material_index = 0
    for f in box(bm, -5.5, -1.32, 5.5, 1.32, 1.6, 2.6): f.material_index = 3
    for f in box(bm, 5.98, -1.1, 6.05, 1.1, 0.7, 1.0): f.material_index = 1
    for f in box(bm, -6.05, -1.2, -5.98, 1.2, 0.8, 1.0): f.material_index = 2
    me = bpy.data.meshes.new('bus'); bm.to_mesh(me); bm.free()
    for m in (mat('bus_paint', (0.85, 0.85, 0.82), 0.3), M_HEAD, M_TAIL, mat('bus_window', (0.9, 0.95, 1.0), 0.2, (0.8, 0.9, 1.0), 2.5)): me.materials.append(m)
    return me
BUS = bus_mesh()
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
traffic = bpy.data.collections.new('traffic'); col.children.link(traffic)
def drive(me, p0, p1, speed):
    ob = bpy.data.objects.new('vehicle', me); traffic.objects.link(ob)
    d = (p1 - p0); L = d.length; d.normalize()
    ob.rotation_euler.z = math.atan2(d.y, d.x)
    travel = speed * (FRAMES - 1) / 24
    off = random.uniform(0, max(1, L - travel))
    for fr in (1, FRAMES):
        s = off + speed * (fr - 1) / 24
        ob.location = p0 + d * s
        ob.keyframe_insert('location', frame=fr)
    for fc in (ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, 'fcurves') else []):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    return ob
def lanes_9j():
    for x in (-38.5, -34.5, -30.5, -26.5, -22.5):
        yield Vector((x, EXT, 0)), Vector((x, -EXT, 0))   # southbound on the west side
    for x in (22.5, 26.5, 30.5, 34.5, 38.5):
        yield Vector((x, -EXT, 0)), Vector((x, EXT, 0))
for p0, p1 in lanes_9j():
    for k in range(9):
        a, b = p0.copy(), p1.copy()
        sp = random.uniform(9, 15)
        drive(cars[random.randrange(len(cars))], a, b, sp)
for x in (-7.5, 7.5):
    sg = 1 if x > 0 else -1
    for k in range(3):
        drive(BUS, Vector((x, -EXT * sg, 0)), Vector((x, -(PLAZA_B + 15) * sg, 0)), 10)
        drive(BUS, Vector((x, (PLAZA_B + 15) * sg, 0)), Vector((x, EXT * sg, 0)), 10)
for y in (-9, -5, 5, 9):
    for k in range(10):
        if y > 0: drive(cars[random.randrange(len(cars))], Vector((EXT, y, 0)), Vector((FAC + 2, y, 0)), random.uniform(7, 11))
        else: drive(cars[random.randrange(len(cars))], Vector((-EXT, y, 0)), Vector((-FAC - 2, y, 0)), random.uniform(7, 11))
for off in (-9, -4, 4, 9):
    n = Vector((-DIAG.y, DIAG.x, 0)) * off
    for k in range(10):
        a, b = DIAG * 80 + n, DIAG * EXT * 1.3 + n
        if off < 0: a, b = b, a
        drive(cars[random.randrange(len(cars))], a, b, random.uniform(8, 13))

# ---------------------------------------------------------------- world, camera, render
world = bpy.data.worlds.new('night'); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links
bg = wn['Background']
sky = wn.new('ShaderNodeTexGradient'); tc = wn.new('ShaderNodeTexCoord'); mp = wn.new('ShaderNodeMapping')
ramp = wn.new('ShaderNodeValToRGB')
mp.inputs['Rotation'].default_value = (0, math.radians(-90), 0)
wl.new(tc.outputs['Generated'], mp.inputs['Vector']); wl.new(mp.outputs['Vector'], sky.inputs['Vector'])
wl.new(sky.outputs['Fac'], ramp.inputs['Fac']); wl.new(ramp.outputs['Color'], bg.inputs['Color'])
ramp.color_ramp.elements[0].color = (0.014, 0.011, 0.02, 1)   # city glow at the horizon
ramp.color_ramp.elements[1].color = (0.0005, 0.0006, 0.0015, 1)
ramp.color_ramp.elements[0].position = 0.5; ramp.color_ramp.elements[1].position = 0.62
bg.inputs['Strength'].default_value = 1.0
moon = bpy.data.lights.new('moon', 'SUN'); moon.energy = 0.03; moon.color = (0.6, 0.7, 1.0); moon.angle = math.radians(1)
mo = bpy.data.objects.new('moon', moon); col.objects.link(mo); mo.rotation_euler = (math.radians(55), 0, math.radians(140))

bpy.context.preferences.edit.keyframe_new_interpolation_type = 'BEZIER'
cam_data = bpy.data.cameras.new('cam'); cam_data.lens = 35; cam_data.clip_end = 6000
cam = bpy.data.objects.new('camera', cam_data); col.objects.link(cam); scn.camera = cam
target = bpy.data.objects.new('cam_target', None); col.objects.link(target)
tr = cam.constraints.new('TRACK_TO'); tr.target = target; tr.track_axis = 'TRACK_NEGATIVE_Z'; tr.up_axis = 'UP_Y'
# start: close on the pyramidion; end: the classic view from above Diagonal Norte (like the reference photo)
# camera: close on the pyramidion, then pull back; from frame 90 it also orbits slowly around the obelisk
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
def ss(v): v = min(1, max(0, v)); return v * v * (3 - 2 * v)
for fr in range(1, FRAMES + 1):
    if fr <= 30:
        u = ss((fr - 1) / 29)
        cl = Vector((11, -16, 64.5)).lerp(Vector((18, -27, 60)), u); tl = Vector((0, 0, 63)).lerp(Vector((0, 0, 54)), u); lens = 30 + 2 * u
    else:
        u = ss((fr - 30) / (FRAMES - 30))
        rad = 32.4 + (360 - 32.4) * u ** 1.15
        ang = math.radians(-56.3) + math.radians(50) * ss((fr - 90) / (FRAMES - 90)) ** 1.3
        cl = Vector((rad * math.cos(ang), rad * math.sin(ang), 60 + 140 * u ** 1.3))
        tl = Vector((0, 0, 54 - 30 * u)); lens = 32 - 2 * u
    cam.location = cl; target.location = tl; cam_data.lens = lens
    cam.keyframe_insert('location', frame=fr); target.keyframe_insert('location', frame=fr); cam_data.keyframe_insert('lens', frame=fr)

r = scn.render
r.engine = 'CYCLES'
scn.cycles.device = 'CPU'
scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True
scn.cycles.max_bounces = 4
scn.cycles.light_sampling_threshold = 0.01
r.resolution_x, r.resolution_y = RW, RH
r.resolution_percentage = 100
scn.view_settings.view_transform = 'AgX'
scn.view_settings.look = 'AgX - Punchy' if 'AgX - Punchy' in [i.identifier for i in type(scn.view_settings).bl_rna.properties['look'].enum_items] else 'None'
scn.view_settings.exposure = -0.2
r.image_settings.file_format = 'PNG'

if '--save' in args:
    bpy.ops.wm.save_as_mainfile(filepath=arg('--save', ''))
if '--still' in args:
    for fr in arg('--still', '1').split(','):
        scn.frame_set(int(fr))
        r.filepath = os.path.join(OUT, f'still_{int(fr):04d}.png')
        bpy.ops.render.render(write_still=True)
if '--anim' in args:
    r.filepath = os.path.join(OUT, 'frames', 'f_')
    if '--range' in args:
        a, b = arg('--range', '1-150').split('-'); scn.frame_start, scn.frame_end = int(a), int(b)
    bpy.ops.render.render(animation=True)
print('BUILD_DONE', len(B.data.polygons), 'building faces')
