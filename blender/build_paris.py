"""Paris: Eiffel Tower, the Seine with its bridges and boats, quays with plane trees, Haussmann blocks, Trocadero and Champ de Mars.
Sunny afternoon, camera pull-back from the lattice with a short orbit around the tower at the end.

Run:  python build_paris.py [--still N,M] [--samples S] [--res WxH] [--out DIR] [--anim] [--save FILE]
Units are meters. Tower at the origin. The Seine runs north of the tower, Pont d'Iena on the tower axis.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, noise

args = sys.argv[1:]
def arg(name, default):
    return args[args.index(name) + 1] if name in args else default
OUT = arg('--out', '/home/user/obelisco/paris_out')
SAMPLES = int(arg('--samples', '10'))
RW, RH = map(int, arg('--res', '960x540').split('x'))
os.makedirs(OUT, exist_ok=True)
random.seed(1889)
FRAMES = 192

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene; col = scn.collection

# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.7, metallic=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metallic
    return m
M_IRON = mat('eiffel_brown', (0.30, 0.20, 0.13), 0.55, 0.3)
M_DECK = mat('deck', (0.26, 0.18, 0.12), 0.6, 0.2)
M_LAWN = mat('lawn', (0.12, 0.26, 0.06), 0.9)
M_ROAD = mat('road', (0.20, 0.20, 0.21), 0.8)
M_PAVE = mat('pale_paving', (0.62, 0.58, 0.5), 0.85)
M_QUAY = mat('quay_stone', (0.55, 0.5, 0.42), 0.85)
M_BRIDGE = mat('bridge_stone', (0.68, 0.64, 0.56), 0.8)
M_LEAF = mat('plane_tree', (0.10, 0.24, 0.05), 0.85)
M_LEAF2 = mat('plane_tree_dark', (0.07, 0.17, 0.04), 0.85)
M_TRUNK = mat('trunk', (0.2, 0.17, 0.13), 0.9)
M_BOAT = mat('boat_white', (0.85, 0.86, 0.88), 0.35)
M_BOATG = mat('boat_glass', (0.1, 0.14, 0.18), 0.05)
M_TRACK = mat('running_track', (0.55, 0.12, 0.08), 0.9)
M_ZINC = mat('zinc_roof', (0.30, 0.33, 0.37), 0.45, 0.4)
M_CHIM = mat('chimney', (0.55, 0.32, 0.22), 0.9)
M_GOLD = mat('gilded_dome', (0.85, 0.62, 0.22), 0.25, 1.0)
M_DARKT = mat('tower_glass_dark', (0.06, 0.06, 0.07), 0.2, 0.3)

def water_mat():
    m = bpy.data.materials.new('seine'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.02, 0.07, 0.06, 1); b.inputs['Roughness'].default_value = 0.12
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.35; nz.inputs['Detail'].default_value = 6
    mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1, 3, 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.15
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m
M_WATER = water_mat()

def facade_material():
    """Haussmann limestone with a window grid, balcony lines at the 2nd and 5th floors"""
    m = bpy.data.materials.new('haussmann'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    def math_(op, a, bb=None):
        n = N.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate((a, bb)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: Lk(v, n.inputs[i])
        return n.outputs[0]
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    sep = N.new('ShaderNodeSeparateXYZ'); Lk(uv.outputs['UV'], sep.inputs[0]); u, v = sep.outputs['X'], sep.outputs['Y']
    wall = N.new('ShaderNodeAttribute'); wall.attribute_type = 'GEOMETRY'; wall.attribute_name = 'wall'
    seed = N.new('ShaderNodeAttribute'); seed.attribute_type = 'GEOMETRY'; seed.attribute_name = 'seed'
    fu = math_('FRACT', math_('DIVIDE', u, 3.2)); fv = math_('FRACT', math_('DIVIDE', v, 3.1))
    win = math_('MULTIPLY', math_('MULTIPLY', math_('GREATER_THAN', fu, 0.3), math_('LESS_THAN', fu, 0.7)),
                math_('MULTIPLY', math_('GREATER_THAN', fv, 0.22), math_('LESS_THAN', fv, 0.86)))
    win = math_('MULTIPLY', win, math_('MULTIPLY', math_('GREATER_THAN', v, 4.2), math_('GREATER_THAN', wall.outputs['Fac'], 0.5)))
    fl = math_('FLOOR', math_('DIVIDE', v, 3.1))
    balcony = math_('MULTIPLY', math_('LESS_THAN', fv, 0.12), math_('ADD', math_('COMPARE', fl, 2.0), math_('COMPARE', fl, 5.0)))
    dark = math_('MAXIMUM', win, math_('MULTIPLY', balcony, math_('GREATER_THAN', wall.outputs['Fac'], 0.5)))
    tone = N.new('ShaderNodeValToRGB'); te = tone.color_ramp.elements
    te[0].color = (0.78, 0.72, 0.6, 1); te[1].color = (0.9, 0.86, 0.76, 1); te.new(0.5).color = (0.84, 0.78, 0.66, 1)
    Lk(seed.outputs['Fac'], tone.inputs['Fac'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['B'].default_value = (0.05, 0.06, 0.07, 1)
    Lk(dark, mix.inputs['Factor']); Lk(tone.outputs['Color'], mix.inputs['A']); Lk(mix.outputs['Result'], b.inputs['Base Color'])
    rough = N.new('ShaderNodeMapRange'); Lk(win, rough.inputs['Value']); rough.inputs['To Min'].default_value = 0.85; rough.inputs['To Max'].default_value = 0.15
    Lk(rough.outputs['Result'], b.inputs['Roughness'])
    return m
M_FACADE = facade_material()

# ---------------------------------------------------------------- helpers
def new_obj(name, bm, material):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); col.objects.link(ob)
    for mm in (material if isinstance(material, list) else [material]): me.materials.append(mm)
    return ob

def prism(bm, pts, z0, z1):
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]; hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    fs = []
    for i in range(len(pts)):
        j = (i + 1) % len(pts); fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    fs.append(bm.faces.new(hi)); fs.append(bm.faces.new(list(reversed(lo))))
    return fs

def boxc(bm, x0, y0, x1, y1, z0, z1):
    return prism(bm, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)

def beam(bm, a, b, t):
    """square beam of thickness t from point a to point b"""
    a, b = Vector(a), Vector(b); d = b - a
    if d.length < 1e-4: return
    d.normalize()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    s1 = d.cross(up).normalized() * t / 2; s2 = d.cross(s1).normalized() * t / 2
    c = [s1 + s2, s1 - s2, -s1 - s2, -s1 + s2]
    lo = [bm.verts.new(a + q) for q in c]; hi = [bm.verts.new(b + q) for q in c]
    for i in range(4):
        j = (i + 1) % 4; bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(hi); bm.faces.new(list(reversed(lo)))

# ---------------------------------------------------------------- the Eiffel Tower (puddled iron lattice)
PROFILE = [(0, 62.5), (25, 50), (57, 36), (85, 27), (115, 20), (160, 13.5), (200, 9.8), (240, 7.2), (276, 5.2)]
def W(z):
    for (z0, w0), (z1, w1) in zip(PROFILE, PROFILE[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0); return w0 + (w1 - w0) * t
    return PROFILE[-1][1]
def leg_side(z):
    return 26 + (14.5 - 26) * min(1, z / 115)

bm = bmesh.new()
legz = [0, 6, 13, 20, 28, 36, 44, 51, 57, 66, 75, 85, 95, 105, 115]
for sx in (1, -1):
    for sy in (1, -1):
        def corners(z):
            w, s = W(z), leg_side(z)
            ox, oy = sx * w, sy * w; ix, iy = sx * (w - s), sy * (w - s)
            return [Vector((ox, oy, z)), Vector((ix, oy, z)), Vector((ix, iy, z)), Vector((ox, iy, z))]
        for z0, z1 in zip(legz, legz[1:]):
            A, B = corners(z0), corners(z1)
            for i in range(4):
                beam(bm, A[i], B[i], 2.0)
                j = (i + 1) % 4
                beam(bm, B[i], B[j], 0.9)
                beam(bm, A[i], B[j], 0.6); beam(bm, A[j], B[i], 0.6)
                M = (A[i] + B[i]) / 2; Mj = (A[j] + B[j]) / 2; beam(bm, M, Mj, 0.45)
            # a second, finer lattice inside each face panel
            for i in range(4):
                j = (i + 1) % 4
                ma, mb = (A[i] + A[j]) / 2, (B[i] + B[j]) / 2
                beam(bm, ma, mb, 0.5)
shz = [115, 128, 142, 158, 175, 192, 210, 228, 246, 262, 276]
for z0, z1 in zip(shz, shz[1:]):
    A = [Vector((sx * W(z0), sy * W(z0), z0)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    B = [Vector((sx * W(z1), sy * W(z1), z1)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for i in range(4):
        j = (i + 1) % 4
        beam(bm, A[i], B[i], 1.6); beam(bm, B[i], B[j], 0.7)
        beam(bm, A[i], B[j], 0.5); beam(bm, A[j], B[i], 0.5)
        # inner corner members make the shaft read as four merged legs
        ai = A[i] * 0.72; bi = B[i] * 0.72; ai.z, bi.z = A[i].z, B[i].z
        beam(bm, ai, bi, 0.6)
# the decorative arches between the legs
for k in range(4):
    ang = k * math.pi / 2
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(25):
        t = math.pi * i / 24
        x = 37 * math.cos(t); z = 6 + 44 * math.sin(t)
        w = W(z) - 1.0
        pts.append(Vector((ca * x - sa * (-w), sa * x + ca * (-w), z)))
    for a, b in zip(pts, pts[1:]):
        beam(bm, a, b, 1.6)
        beam(bm, a + Vector((0, 0, 3)), b + Vector((0, 0, 3)), 0.5)
new_obj('Eiffel_lattice', bm, M_IRON)

bm = bmesh.new()
def deck(z, half, hole, skirt):
    for x0, y0, x1, y1 in [(-half, -half, half, -hole), (-half, hole, half, half), (-half, -hole, -hole, hole), (hole, -hole, half, hole)]:
        boxc(bm, x0, y0, x1, y1, z, z + 1.2)
    for x0, y0, x1, y1 in [(-half, -half, half, -half + .5), (-half, half - .5, half, half), (-half, -half, -half + .5, half), (half - .5, -half, half, half)]:
        boxc(bm, x0, y0, x1, y1, z - skirt, z + 2.5)
deck(57, 37, 18, 5.5); deck(115, 21.5, 7, 3.5)
boxc(bm, -8, -8, 8, 8, 276, 283); boxc(bm, -6.5, -6.5, 6.5, 6.5, 283, 290)
boxc(bm, -3, -3, 3, 3, 290, 300)
for z0, z1, r in [(300, 312, 1.6), (312, 324, 1.0), (324, 330, 0.5)]:
    boxc(bm, -r, -r, r, r, z0, z1)
new_obj('Eiffel_decks', bm, M_DECK)

# ---------------------------------------------------------------- ground, Seine, quays
bm = bmesh.new(); boxc(bm, -9000, -9000, 9000, 9000, -0.2, 0.0); new_obj('ground', bm, M_ROAD)
RIVER = [(-2600, 520), (-1500, 330), (-700, 255), (0, 250), (600, 330), (1200, 520), (1800, 830), (2500, 1050), (3400, 1150)]
RW_ = 150
def river_frame(i):
    (ax, ay), (bx, by) = RIVER[max(0, i - 1)], RIVER[min(len(RIVER) - 1, i + 1)]
    d = Vector((bx - ax, by - ay, 0)).normalized(); return d, Vector((-d.y, d.x, 0))
def river_dist(x, y):
    best = 1e9
    for (ax, ay), (bx, by) in zip(RIVER, RIVER[1:]):
        A, B, P = Vector((ax, ay)), Vector((bx, by)), Vector((x, y))
        t = max(0, min(1, (P - A).dot(B - A) / (B - A).length_squared)); best = min(best, (A + (B - A) * t - P).length)
    return best
def ribbon(offset0, offset1, z, material, name):
    bm = bmesh.new(); rows = []
    for i, (x, y) in enumerate(RIVER):
        d, n = river_frame(i); P = Vector((x, y, 0))
        rows.append((bm.verts.new(P + n * offset0 + Vector((0, 0, z))), bm.verts.new(P + n * offset1 + Vector((0, 0, z)))))
    for (a, b), (c, d_) in zip(rows, rows[1:]): bm.faces.new((a, c, d_, b))
    return new_obj(name, bm, material)
ribbon(-RW_ / 2, RW_ / 2, -5.0, M_WATER, 'seine_water')
for side in (1, -1):
    ribbon(side * RW_ / 2, side * (RW_ / 2 + 0.01), 0, M_QUAY, f'quay_edge_{side}')
# quay walls (vertical) and lower quays
for side in (1, -1):
    bm = bmesh.new(); rows = []
    for i, (x, y) in enumerate(RIVER):
        d, n = river_frame(i); P = Vector((x, y, 0)) + n * side * RW_ / 2
        rows.append((bm.verts.new(P + Vector((0, 0, -5))), bm.verts.new(P + Vector((0, 0, 0.3)))))
    for (a, b), (c, d_) in zip(rows, rows[1:]): bm.faces.new((a, c, d_, b) if side > 0 else (b, d_, c, a))
    new_obj(f'quay_wall_{side}', bm, M_QUAY)
    ribbon(side * (RW_ / 2), side * (RW_ / 2 + 7), 0.05, M_PAVE, f'quay_walk_{side}')

# bridges: Pont d'Iena (stone arches) on the tower axis, others up and down the river
def stone_bridge(i_seg_t, width, arches, name):
    (ax, ay), (bx, by) = RIVER[i_seg_t[0]], RIVER[i_seg_t[0] + 1]
    t = i_seg_t[1]; P = Vector((ax + (bx - ax) * t, ay + (by - ay) * t, 0))
    d = Vector((bx - ax, by - ay, 0)).normalized(); n = Vector((-d.y, d.x, 0))
    bm = bmesh.new()
    L = RW_ + 20
    deck_pts = [P - n * L / 2 - d * width / 2, P + n * L / 2 - d * width / 2, P + n * L / 2 + d * width / 2, P - n * L / 2 + d * width / 2]
    prism(bm, [(q.x, q.y) for q in deck_pts], 5.0, 7.0)
    span = RW_ / arches
    for k in range(arches + 1):
        c = P - n * RW_ / 2 + n * span * k
        q = [c - n * 3 - d * width / 2, c + n * 3 - d * width / 2, c + n * 3 + d * width / 2, c - n * 3 + d * width / 2]
        prism(bm, [(v.x, v.y) for v in q], -5, 5.0)
        for j in range(8):   # arch voussoirs as stepped blocks between piers
            if k == arches: break
            t0 = j / 8; t1 = (j + 1) / 8
            a0 = c + n * (3 + (span - 6) * t0); a1 = c + n * (3 + (span - 6) * t1)
            zb = 5.0 - 3.6 * (1 - math.sin(math.pi * (t0 + t1) / 2)) ** 0.5 * 2.2
            q = [a0 - d * width / 2, a1 - d * width / 2, a1 + d * width / 2, a0 + d * width / 2]
            prism(bm, [(v.x, v.y) for v in q], max(-4.5, zb), 5.2)
    for s in (-1, 1):   # parapets
        q = [P - n * L / 2 + d * s * (width / 2 - .5), P + n * L / 2 + d * s * (width / 2 - .5), P + n * L / 2 + d * s * width / 2, P - n * L / 2 + d * s * width / 2]
        prism(bm, [(v.x, v.y) for v in q], 7.0, 8.1)
    new_obj(name, bm, M_BRIDGE)
    return P, n
iena_P, iena_n = stone_bridge((2, 0.999), 35, 5, 'Pont_dIena')
stone_bridge((3, 0.55), 20, 3, 'Pont_de_lAlma')
stone_bridge((1, 0.35), 24, 4, 'Pont_de_Bir_Hakeim')
# Passerelle Debilly: a slim steel arch footbridge
(ax, ay), (bx, by) = RIVER[3], RIVER[4]; P = Vector((ax + (bx - ax) * .18, ay + (by - ay) * .18, 0)); d = Vector((bx - ax, by - ay, 0)).normalized(); n = Vector((-d.y, d.x, 0))
bm = bmesh.new()
for s in (-2.5, 2.5):
    pts = [P + n * (-RW_ / 2 + RW_ * i / 20) + d * s + Vector((0, 0, 3 + 9 * math.sin(math.pi * i / 20))) for i in range(21)]
    for a, b in zip(pts, pts[1:]): beam(bm, a, b, 0.8)
q = [P - n * (RW_ / 2 + 5) - d * 3, P + n * (RW_ / 2 + 5) - d * 3, P + n * (RW_ / 2 + 5) + d * 3, P - n * (RW_ / 2 + 5) + d * 3]
prism(bm, [(v.x, v.y) for v in q], 7.5, 8.2)
new_obj('Passerelle_Debilly', bm, M_IRON)

# ---------------------------------------------------------------- parks: Champ de Mars, Trocadero gardens, the sports ground
occupied = []
def occ(x0, y0, x1, y1): occupied.append((x0, y0, x1, y1))
bm = bmesh.new()
boxc(bm, -95, -1050, 95, -70, 0, 0.12)
for x0, x1 in [(-95, -25), (25, 95)]: pass
new_obj('champ_de_mars_lawn', bm, M_LAWN); occ(-140, -1150, 140, -60)
bm = bmesh.new(); boxc(bm, -70, -70, 70, 70, 0, 0.08); new_obj('tower_esplanade', bm, M_PAVE); occ(-90, -90, 90, 175)
bm = bmesh.new(); boxc(bm, -24, -1050, -12, -70, 0, 0.14); boxc(bm, 12, -1050, 24, -70, 0, 0.14); new_obj('champ_paths', bm, M_PAVE)
# Ecole Militaire at the far end
bm = bmesh.new(); boxc(bm, -190, -1130, 190, -1080, 0, 22)
fs = prism(bm, [(-190, -1130), (190, -1130), (190, -1080), (-190, -1080)], 22, 22.01)
boxc(bm, -18, -1112, 18, -1098, 22, 34)
new_obj('ecole_militaire', bm, M_PAVE)
# Trocadero: gardens with the long fountain basin, and the two curved wings of the Palais de Chaillot
P0 = iena_P + iena_n * (RW_ / 2 + 20)
bm = bmesh.new(); boxc(bm, P0.x - 140, P0.y, P0.x + 140, P0.y + 330, 0, 0.1); new_obj('trocadero_lawn', bm, M_LAWN)
bm = bmesh.new(); boxc(bm, P0.x - 25, P0.y + 30, P0.x + 25, P0.y + 220, 0.1, 0.4); new_obj('warsaw_fountain', bm, M_WATER)
bm = bmesh.new(); boxc(bm, P0.x - 30, P0.y + 25, P0.x + 30, P0.y + 225, 0, 0.6); new_obj('fountain_rim', bm, M_PAVE)
bm = bmesh.new()
C2 = Vector((P0.x, P0.y + 480, 0))
for side in (1, -1):
    for i in range(16):
        a0 = math.radians(-90 + side * (18 + i * 4.5)); a1 = math.radians(-90 + side * (18 + (i + 1) * 4.5))
        r0, r1 = 185, 215
        q = [(C2.x + r0 * math.cos(a0), C2.y + r0 * math.sin(a0)), (C2.x + r0 * math.cos(a1), C2.y + r0 * math.sin(a1)),
             (C2.x + r1 * math.cos(a1), C2.y + r1 * math.sin(a1)), (C2.x + r1 * math.cos(a0), C2.y + r1 * math.sin(a0))]
        if side < 0: q = q[::-1]
        prism(bm, q, 0, 24)
new_obj('palais_de_chaillot', bm, M_PAVE)
occ(P0.x - 240, P0.y - 10, P0.x + 240, P0.y + 520)
# the red running track and pitch on the south bank
bm = bmesh.new(); boxc(bm, -560, 40, -420, 120, 0, 0.12); new_obj('track', bm, M_TRACK)
bm = bmesh.new(); boxc(bm, -550, 48, -430, 112, 0.12, 0.16); new_obj('pitch', bm, M_LAWN); occ(-575, 30, -405, 130)

# ---------------------------------------------------------------- Haussmann blocks
bmB = bmesh.new(); uvl = bmB.loops.layers.uv.new('UVMap')
A_wall = bmB.faces.layers.float.new('wall'); A_seed = bmB.faces.layers.float.new('seed')
bmR = bmesh.new(); bmC = bmesh.new()
cell = {}
def free(pts, margin=0):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin
    for a, b, c, d in occupied:
        if x0 < c and x1 > a and y0 < d and y1 > b: return False
    if river_dist((x0 + x1) / 2, (y0 + y1) / 2) < RW_ / 2 + 22 + max(x1 - x0, y1 - y0) / 2: return False
    for gx in range(int(x0 // 8), int(x1 // 8) + 1):
        for gy in range(int(y0 // 8), int(y1 // 8) + 1):
            if (gx, gy) in cell: return False
    return True
def mark(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    cx_, cy_ = sum(xs) / len(xs), sum(ys) / len(ys)
    xs = [cx_ + (x - cx_) * 0.9 for x in xs]; ys = [cy_ + (y - cy_) * 0.9 for y in ys]
    for gx in range(int(min(xs) // 8), int(max(xs) // 8) + 1):
        for gy in range(int(min(ys) // 8), int(max(ys) // 8) + 1): cell[(gx, gy)] = 1

def haussmann(pts, h, seed):
    fs = prism(bmB, pts, 0, h); n = len(pts); acc = 0
    for i in range(n):
        f = fs[i]; L = (Vector(pts[(i + 1) % n]) - Vector(pts[i])).length
        for loop, c in zip(f.loops, [(acc, 0), (acc + L, 0), (acc + L, h), (acc, h)]): loop[uvl].uv = c
        f[A_wall] = 1.0; f[A_seed] = seed; acc += L + 1.3
    for f in fs[n:]:
        f[A_wall] = 0.0; f[A_seed] = seed
        for loop in f.loops: loop[uvl].uv = (0, -50)
    # mansard roof: inset frustum in zinc, with chimney stacks
    cx = sum(p[0] for p in pts) / n; cy = sum(p[1] for p in pts) / n
    inner = [(cx + (p[0] - cx) * 0.82, cy + (p[1] - cy) * 0.82) for p in pts]
    lo = [bmR.verts.new((x, y, h)) for x, y in pts]; hi = [bmR.verts.new((x, y, h + 4.5)) for x, y in inner]
    for i in range(n):
        j = (i + 1) % n; bmR.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmR.faces.new(hi)
    for _ in range(random.randint(1, 3)):
        px, py = random.choice(pts); qx = cx + (px - cx) * 0.75; qy = cy + (py - cy) * 0.75
        boxc(bmC, qx - .8, qy - .4, qx + .8, qy + .4, h + 2, h + 6.5)

def block(cx, cy, ang, bw, bd):
    ca, sa = math.cos(ang), math.sin(ang)
    def P(u, v): return (cx + u * ca - v * sa, cy + u * sa + v * ca)
    outline = [P(-bw / 2, -bd / 2), P(bw / 2, -bd / 2), P(bw / 2, bd / 2), P(-bw / 2, bd / 2)]
    if not free(outline, 0): return False
    mark(outline)
    # buildings around the perimeter, 14-20 m frontage, 14-18 m deep, even cornice
    base_h = random.choice((20, 21, 22, 23))
    for side in range(4):
        L = bw if side % 2 == 0 else bd; D = random.uniform(13, 17)
        pos = 0 if side % 2 == 0 else D; end = L if side % 2 == 0 else L - D
        while pos < end - 4:
            w = min(random.uniform(14, 22), end - pos)
            u0, u1 = pos, pos + w
            if side == 0: q = [(-bw / 2 + u0, -bd / 2), (-bw / 2 + u1, -bd / 2), (-bw / 2 + u1, -bd / 2 + D), (-bw / 2 + u0, -bd / 2 + D)]
            elif side == 1: q = [(bw / 2, -bd / 2 + u0), (bw / 2, -bd / 2 + u1), (bw / 2 - D, -bd / 2 + u1), (bw / 2 - D, -bd / 2 + u0)]
            elif side == 2: q = [(bw / 2 - u0, bd / 2), (bw / 2 - u1, bd / 2), (bw / 2 - u1, bd / 2 - D), (bw / 2 - u0, bd / 2 - D)]
            else: q = [(-bw / 2, bd / 2 - u0), (-bw / 2, bd / 2 - u1), (-bw / 2 + D, bd / 2 - u1), (-bw / 2 + D, bd / 2 - u0)]
            haussmann([P(*p) for p in q], base_h + random.uniform(-1, 1.2), random.random())
            pos += w + 0.05
    return True

# districts: patches of street grid at different angles, as in the real city
patches = [(-700, -400, math.radians(8)), (600, -500, math.radians(-30)), (300, 900, math.radians(20)), (-600, 800, math.radians(-12)),
           (1200, 200, math.radians(35)), (-1400, 100, math.radians(5)), (1500, 1400, math.radians(-10)), (-300, -1500, math.radians(0)),
           (900, -1500, math.radians(-20)), (-1500, -1200, math.radians(15)), (0, 1700, math.radians(25)), (2000, -400, math.radians(10)),
           (-2300, 900, math.radians(-25)), (2400, 2000, math.radians(5)), (-900, 2300, math.radians(12)), (-2500, -2000, math.radians(30)),
           (2600, -2200, math.radians(-15)), (300, -2600, math.radians(20)), (-3000, 2600, 0), (3200, 600, math.radians(-30))]
for (px, py, ang) in patches:
    ca, sa = math.cos(ang), math.sin(ang)
    for i in range(-7, 8):
        for j in range(-7, 8):
            bw, bd = random.uniform(88, 100), random.uniform(66, 78)
            u, v = i * 110, j * 88
            block(px + u * ca - v * sa, py + u * sa + v * ca, ang + random.uniform(-0.05, 0.05), bw, bd)
for i in range(-30, 31):
    for j in range(-36, 37):
        block(i * 108 + 20, j * 86 + 10, math.radians(3), random.uniform(86, 98), random.uniform(64, 76))
B = new_obj('haussmann_blocks', bmB, M_FACADE)
new_obj('mansard_roofs', bmR, M_ZINC); new_obj('chimneys', bmC, M_CHIM)
for p in B.data.polygons: p.use_smooth = False
# Les Invalides dome glinting in the distance, and the dark Montparnasse tower
bm = bmesh.new(); g = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=16)
for v in g['verts']: v.co.z = max(0, v.co.z) * 1.4 + 60; v.co.x += 1300; v.co.y -= 900
new_obj('invalides_dome', bm, M_GOLD)
bm = bmesh.new(); boxc(bm, 1280, -920, 1320, -880, 0, 60); new_obj('invalides_drum', bm, M_PAVE)
bm = bmesh.new(); boxc(bm, 1100, -2700, 1150, -2640, 0, 210); new_obj('montparnasse', bm, M_DARKT)

# ---------------------------------------------------------------- trees: quays, Champ de Mars rows, Trocadero groves
def tree_proto(name, leaf, h, r):
    bm = bmesh.new(); boxc(bm, -0.3, -0.3, 0.3, 0.3, 0, h * 0.5); nt = len(bm.faces)
    for k in range(5):
        a = 2 * math.pi * k / 5; rr = r * random.uniform(0.55, 0.75)
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rr)
        for v in g['verts']: v.co = v.co * random.uniform(0.85, 1.15); v.co += Vector((math.cos(a) * r * 0.4, math.sin(a) * r * 0.4, h * 0.7))
    g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * 0.8)
    for v in g['verts']: v.co = v.co * random.uniform(0.85, 1.1); v.co.z += h * 0.88
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(M_TRUNK); me.materials.append(leaf)
    for i, p in enumerate(me.polygons): p.material_index = 0 if i < nt else 1; p.use_smooth = True
    return me
TREES = [tree_proto(f'plane_{i}', M_LEAF if i % 2 else M_LEAF2, random.uniform(14, 19), random.uniform(5, 7)) for i in range(5)]
veg = bpy.data.collections.new('trees'); col.children.link(veg)
def tree(x, y, s=1.0):
    ob = bpy.data.objects.new('tree', random.choice(TREES)); veg.objects.link(ob)
    ob.location = (x, y, 0); ob.rotation_euler.z = random.uniform(0, 6.3); ob.scale = (s, s, s * random.uniform(.9, 1.1))
for i in range(len(RIVER) - 1):
    (ax, ay), (bx, by) = RIVER[i], RIVER[i + 1]; L = math.hypot(bx - ax, by - ay); d, n = river_frame(i)
    for k in range(int(L / 11)):
        t = k * 11 / L; P = Vector((ax + (bx - ax) * t, ay + (by - ay) * t, 0))
        for side, off in ((1, RW_ / 2 + 14), (-1, RW_ / 2 + 14), (1, RW_ / 2 + 4), (-1, RW_ / 2 + 4)):
            if off < RW_ / 2 + 10 and random.random() < 0.5: continue
            q = P + n * side * off
            if (q - iena_P).length < 30: continue
            tree(q.x, q.y, random.uniform(0.8, 1.1))
for y in range(-1040, -90, 10):
    for x in (-110, -100, -88, 88, 100, 110):
        tree(x + random.uniform(-1, 1), y, random.uniform(0.85, 1.05))
    for x in (-60, -45, 45, 60):
        if random.random() < 0.25: tree(x + random.uniform(-4, 4), y, random.uniform(0.7, 1.0))
for _ in range(180):
    x, y = P0.x + random.uniform(-135, 135), P0.y + random.uniform(10, 320)
    if abs(x - P0.x) < 40: continue
    tree(x, y, random.uniform(0.8, 1.2))
for _ in range(120):
    tree(random.uniform(-80, 80) + random.choice((-1, 1)) * 75, random.uniform(-70, 120), random.uniform(0.8, 1.1))
for _ in range(1400):   # courtyard and avenue trees scattered through the city
    x, y = random.uniform(-3200, 3200), random.uniform(-3200, 3200)
    if river_dist(x, y) < RW_ / 2 + 8: continue
    tree(x, y, random.uniform(0.7, 1.0))

# ---------------------------------------------------------------- boats on the Seine
def boat(i, t, side, length, kind):
    (ax, ay), (bx, by) = RIVER[i], RIVER[i + 1]; d, n = river_frame(i)
    P = Vector((ax + (bx - ax) * t, ay + (by - ay) * t, 0)) + n * side * (RW_ / 2 - 9)
    bm = bmesh.new(); hw = 4.2 if kind == 'mouche' else 3.4
    pts = [P - d * length / 2 - n * hw, P + d * (length / 2 - 4) - n * hw, P + d * length / 2, P + d * (length / 2 - 4) + n * hw, P - d * length / 2 + n * hw]
    prism(bm, [(q.x, q.y) for q in pts], -5.0, -3.6)
    cab = [P - d * (length / 2 - 3) - n * (hw - .6), P + d * (length / 2 - 8) - n * (hw - .6), P + d * (length / 2 - 8) + n * (hw - .6), P - d * (length / 2 - 3) + n * (hw - .6)]
    fs = prism(bm, [(q.x, q.y) for q in cab], -3.6, -1.4)
    me_ob = new_obj('boat', bm, [M_BOAT, M_BOATG])
    for k, p in enumerate(me_ob.data.polygons):
        if k >= 7 and k < 11: p.material_index = 1
for k in range(9): boat(3, 0.08 + k * 0.075, -1, random.choice((45, 55, 60)), 'mouche')
for k in range(6): boat(2, 0.5 + k * 0.08, 1, random.choice((30, 38)), 'peniche')
for k in range(5): boat(4, 0.2 + k * 0.12, -1, 40, 'peniche')
for k in range(3): boat(3, 0.3 + k * 0.2, 1, 55, 'mouche')

# ---------------------------------------------------------------- sky, sun, haze
world = bpy.data.worlds.new('summer'); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links; bg = wn['Background']
sky = wn.new('ShaderNodeTexGradient'); tc = wn.new('ShaderNodeTexCoord'); mp = wn.new('ShaderNodeMapping'); ramp = wn.new('ShaderNodeValToRGB')
mp.inputs['Rotation'].default_value = (0, math.radians(-90), 0)
sepz = wn.new('ShaderNodeSeparateXYZ'); wl.new(tc.outputs['Generated'], sepz.inputs[0]); wl.new(sepz.outputs['Z'], ramp.inputs['Fac']); wl.new(ramp.outputs['Color'], bg.inputs['Color'])
e = ramp.color_ramp.elements
e[0].position = 0.0; e[0].color = (0.72, 0.82, 0.92, 1); e[1].position = 0.32; e[1].color = (0.04, 0.26, 0.78, 1)
e.new(0.07).color = (0.38, 0.6, 0.9, 1)
bg.inputs['Strength'].default_value = 0.8
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 7.0; sun.color = (1.0, 0.95, 0.88); sun.angle = math.radians(1)
so = bpy.data.objects.new('sun', sun); col.objects.link(so)
so.rotation_euler = Vector((-0.45, 0.55, -0.7)).normalized().to_track_quat('-Z', 'Y').to_euler()

HAZE_D = float(arg('--haze', '5000'))
def add_haze(m):
    nt = m.node_tree; N = nt.nodes; out = N.get('Material Output')
    if not out or not out.inputs['Surface'].links: return
    src = out.inputs['Surface'].links[0].from_socket
    lp = N.new('ShaderNodeLightPath')
    e1 = N.new('ShaderNodeMath'); e1.operation = 'DIVIDE'; nt.links.new(lp.outputs['Ray Length'], e1.inputs[0]); e1.inputs[1].default_value = -HAZE_D
    e2 = N.new('ShaderNodeMath'); e2.operation = 'EXPONENT'; nt.links.new(e1.outputs[0], e2.inputs[0])
    e3 = N.new('ShaderNodeMath'); e3.operation = 'SUBTRACT'; e3.inputs[0].default_value = 1.0; nt.links.new(e2.outputs[0], e3.inputs[1])
    e4 = N.new('ShaderNodeMath'); e4.operation = 'MULTIPLY'; nt.links.new(e3.outputs[0], e4.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], e4.inputs[1])
    e5 = N.new('ShaderNodeMath'); e5.operation = 'MULTIPLY'; nt.links.new(e4.outputs[0], e5.inputs[0]); e5.inputs[1].default_value = 0.45
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.72, 0.80, 0.90, 1); em.inputs['Strength'].default_value = 0.9
    mx = N.new('ShaderNodeMixShader'); nt.links.new(e5.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
for m in bpy.data.materials: add_haze(m)

# ---------------------------------------------------------------- camera: in the lattice, pull back over Trocadero, short orbit
cam_data = bpy.data.cameras.new('cam'); cam_data.clip_end = 30000
cam = bpy.data.objects.new('camera', cam_data); col.objects.link(cam); scn.camera = cam
target = bpy.data.objects.new('cam_target', None); col.objects.link(target)
tr = cam.constraints.new('TRACK_TO'); tr.target = target; tr.track_axis = 'TRACK_NEGATIVE_Z'; tr.up_axis = 'UP_Y'
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
def ss(v): v = min(1, max(0, v)); return v * v * (3 - 2 * v)
a_start = math.radians(128); a_end = math.radians(135)
for fr in range(1, FRAMES + 1):
    if fr <= 30:
        u = ss((fr - 1) / 29)
        rad = 34 + 30 * u; z = 128 + 12 * u; tl = Vector((0, 0, 205 - 25 * u)); lens = 26 + 4 * u; ang = a_start
    else:
        u = ss((fr - 30) / (FRAMES - 30))
        rad = 64 + (980 - 64) * u ** 1.25; z = 140 + 150 * u
        ang = a_start + (a_end - a_start) * u + math.radians(24) * ss((fr - 110) / (FRAMES - 110)) ** 1.3
        tl = Vector((0, 0, 180 - 95 * u)); lens = 30 + 8 * u
    cam.location = (rad * math.cos(ang), rad * math.sin(ang), z); target.location = tl; cam_data.lens = lens
    cam.keyframe_insert('location', frame=fr); target.keyframe_insert('location', frame=fr); cam_data.keyframe_insert('lens', frame=fr)
scn.frame_start, scn.frame_end = 1, FRAMES; scn.render.fps = 24

r = scn.render
r.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.cycles.max_bounces = 4
r.resolution_x, r.resolution_y = RW, RH; r.resolution_percentage = 100
scn.view_settings.view_transform = 'AgX'; scn.view_settings.exposure = float(arg('--exposure', '-0.5'))
r.image_settings.file_format = 'PNG'
r.use_overwrite = False
if '--save' in args: bpy.ops.wm.save_as_mainfile(filepath=arg('--save', ''))
if '--still' in args:
    for fr in arg('--still', '1').split(','):
        scn.frame_set(int(fr)); r.filepath = os.path.join(OUT, f'still_{int(fr):04d}.png'); bpy.ops.render.render(write_still=True)
if '--anim' in args:
    r.filepath = os.path.join(OUT, 'frames', 'f_'); bpy.ops.render.render(animation=True)
pass
print('BUILD_DONE', len(B.data.polygons), 'facade faces', len(veg.objects), 'trees')
