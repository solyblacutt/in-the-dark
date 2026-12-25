"""Kyoto: Kiyomizu-dera on the Higashiyama hillside. Main hall with its bark roof and the wooden stage on a lattice of pillars,
the vermilion three-story pagoda, gates and halls with tiled roofs, the stone retaining wall, autumn maples and cedars,
Kyoto city in the valley and the mountains beyond. Sunset light. Camera pull-back with a short orbit around the main hall.

Run:  python build_kiyomizu.py [--still N,M] [--samples S] [--res WxH] [--out DIR] [--anim] [--save FILE]
Units are meters. X = east, Y = north. Main hall at the origin, facing west over the valley.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, noise

args = sys.argv[1:]
def arg(name, default):
    return args[args.index(name) + 1] if name in args else default
OUT = arg('--out', '/home/user/obelisco/kyoto_out')
SAMPLES = int(arg('--samples', '10'))
RW, RH = map(int, arg('--res', '960x540').split('x'))
os.makedirs(OUT, exist_ok=True)
random.seed(778)
FRAMES = 192

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene; col = scn.collection

# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.7, metallic=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metallic
    return m
def striped(name, c1, c2, scale, axis_rot=(0, 0, 0), rough=0.8, bump=0.3):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = axis_rot
    wv = N.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = scale; wv.inputs['Distortion'].default_value = 0.5
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*c1, 1); cr.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    nt.links.new(wv.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = rough
    return m
M_BARK = striped('hinoki_bark_roof', (0.16, 0.10, 0.06), (0.30, 0.19, 0.11), 1.2, rough=0.95, bump=0.4)
M_TILE = striped('kawara_tiles', (0.10, 0.11, 0.13), (0.24, 0.26, 0.30), 2.2, rough=0.45, bump=0.5)
M_WOOD = striped('aged_wood', (0.16, 0.09, 0.05), (0.30, 0.18, 0.10), 0.8, (0, math.radians(90), 0), 0.8, 0.2)
M_PILLAR = mat('keyaki_pillars', (0.24, 0.15, 0.09), 0.85)
M_RED = mat('vermilion', (0.72, 0.12, 0.04), 0.55)
M_WHITE = mat('white_plaster', (0.85, 0.82, 0.74), 0.8)
M_GOLDW = mat('ochre_lattice', (0.75, 0.55, 0.2), 0.6)
M_BRONZE = mat('sorin_bronze', (0.12, 0.1, 0.08), 0.4, 0.8)
M_RAIL = mat('rail_wood', (0.55, 0.5, 0.42), 0.8)
M_STAGEF = mat('stage_planks', (0.36, 0.26, 0.17), 0.7)
M_SOIL = mat('forest_floor', (0.07, 0.09, 0.04), 0.95)
M_CITY = mat('city_ground', (0.28, 0.27, 0.27), 0.9)
M_FAR = mat('mountains', (0.05, 0.08, 0.04), 0.95)

def stone_mat():
    m = bpy.data.materials.new('stone_wall'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 1.4
    ve = N.new('ShaderNodeTexVoronoi'); ve.feature = 'DISTANCE_TO_EDGE'; ve.inputs['Scale'].default_value = 1.4
    for v in (vo, ve): Lk(tc.outputs['Object'], v.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.25, 0.25, 0.24, 1); cr.color_ramp.elements[1].color = (0.55, 0.54, 0.5, 1)
    sep = N.new('ShaderNodeSeparateColor'); Lk(vo.outputs['Color'], sep.inputs['Color']); Lk(sep.outputs[0], cr.inputs['Fac'])
    mr = N.new('ShaderNodeMapRange'); Lk(ve.outputs['Distance'], mr.inputs['Value']); mr.inputs['From Max'].default_value = 0.07
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['A'].default_value = (0.08, 0.08, 0.08, 1)
    Lk(mr.outputs['Result'], mx.inputs['Factor']); Lk(cr.outputs['Color'], mx.inputs['B']); Lk(mx.outputs['Result'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.8; Lk(mr.outputs['Result'], bp.inputs['Height']); Lk(bp.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.9
    return m
M_STONE = stone_mat()

def city_mat():
    m = bpy.data.materials.new('city_blocks'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    at = N.new('ShaderNodeAttribute'); at.attribute_type = 'GEOMETRY'; at.attribute_name = 'seed'
    cr = N.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
    e[0].color = (0.55, 0.55, 0.56, 1); e[1].color = (0.88, 0.86, 0.82, 1); e.new(0.35).color = (0.72, 0.66, 0.58, 1); e.new(0.7).color = (0.45, 0.48, 0.52, 1)
    Lk(at.outputs['Fac'], cr.inputs['Fac'])
    tc = N.new('ShaderNodeTexCoord'); br = N.new('ShaderNodeTexBrick'); br.inputs['Scale'].default_value = 0.35
    br.inputs['Mortar Size'].default_value = 0.25; br.inputs['Brick Width'].default_value = 1.0; br.inputs['Row Height'].default_value = 1.0
    mp = N.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (math.radians(90), 0, 0)
    Lk(tc.outputs['Object'], mp.inputs['Vector']); Lk(mp.outputs['Vector'], br.inputs['Vector'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['B'].default_value = (0.12, 0.13, 0.15, 1)
    inv = N.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; Lk(br.outputs['Fac'], inv.inputs[1])
    mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; Lk(inv.outputs[0], mm.inputs[0]); mm.inputs[1].default_value = 0.7
    Lk(mm.outputs[0], mx.inputs['Factor']); Lk(cr.outputs['Color'], mx.inputs['A']); Lk(mx.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.75
    return m
M_CITYB = city_mat()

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
    a, b = Vector(a), Vector(b); d = b - a
    if d.length < 1e-4: return
    d.normalize(); up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    s1 = d.cross(up).normalized() * t / 2; s2 = d.cross(s1).normalized() * t / 2
    c = [s1 + s2, s1 - s2, -s1 - s2, -s1 + s2]
    lo = [bm.verts.new(a + q) for q in c]; hi = [bm.verts.new(b + q) for q in c]
    for i in range(4):
        j = (i + 1) % 4; bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(hi); bm.faces.new(list(reversed(lo)))

def jroof(bm, cx, cy, hx, hy, z_eave, rise, ridge_frac=0.55, upturn=0.9, n_side=10, thick=0.7):
    """Japanese roof: concave slopes, eaves turned up at the corners, short ridge along the longer axis"""
    rings = []
    profile = [(0.0, 0.0), (0.25, 0.12), (0.5, 0.3), (0.75, 0.58), (1.0, 1.0)]   # (inset fraction, height fraction): concave
    long_y = hy >= hx
    for k, (fi, fz) in enumerate(profile):
        ix = hx * (1 - fi) + (0.25 if k == 4 else 0) * (1 if not long_y else 0)
        iy = hy * (1 - fi)
        if k == 4:
            ix, iy = (0.25, hy * ridge_frac) if long_y else (hx * ridge_frac, 0.25)
        else:
            if long_y: iy = max(iy, hy * ridge_frac + (hy - hy * ridge_frac) * (1 - fi))
            else: ix = max(ix, hx * ridge_frac + (hx - hx * ridge_frac) * (1 - fi))
        ring = []
        for side in range(4):
            for s in range(n_side):
                t = s / n_side
                if side == 0: px, py = -ix + 2 * ix * t, -iy
                elif side == 1: px, py = ix, -iy + 2 * iy * t
                elif side == 2: px, py = ix - 2 * ix * t, iy
                else: px, py = -ix, iy - 2 * iy * t
                corner = max(abs(px) / max(ix, 1e-3), abs(py) / max(iy, 1e-3))
                cn = (abs(px) / max(ix, 1e-3)) * (abs(py) / max(iy, 1e-3))
                lift = upturn * (cn ** 3) * (1 - fz)
                ring.append(bm.verts.new((cx + px, cy + py, z_eave + rise * fz + lift)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        n = len(a)
        for i in range(n):
            j = (i + 1) % n; bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[-1])
    under = [bm.verts.new((v.co.x, v.co.y, v.co.z - thick)) for v in rings[0]]
    n = len(under)
    for i in range(n):
        j = (i + 1) % n; bm.faces.new((under[j], under[i], rings[0][i], rings[0][j]))
    bm.faces.new(list(reversed(under)))
    # ridge beam
    if long_y: boxc(bm, cx - 0.6, cy - hy * ridge_frac - 0.5, cx + 0.6, cy + hy * ridge_frac + 0.5, z_eave + rise - 0.2, z_eave + rise + 1.0)
    else: boxc(bm, cx - hx * ridge_frac - 0.5, cy - 0.6, cx + hx * ridge_frac + 0.5, cy + 0.6, z_eave + rise - 0.2, z_eave + rise + 1.0)

# ---------------------------------------------------------------- terrain: the hillside, the valley and Kyoto's plain
TERRACES = [(-14, -25, 45, 30, 0.0), (-30, 25, 40, 160, 0.0), (-55, 140, -20, 200, -8.0), (-12, -95, 30, -55, -4.0)]
def raw_h(x, y):
    if x < -650: h = -90.0
    elif x < -40:
        t = (x + 650) / 610; h = -90 + 74 * t ** 1.6
    elif x < -14:
        t = (x + 40) / 26; h = -16 + 16 * t
    elif x < 60: h = 0.0
    else: h = min(140, (x - 60) * 0.28)
    h -= 9 * math.exp(-((y + 40) ** 2) / 22 ** 2) * (1 if -60 < x < 60 else 0)   # the small ravine below the stage
    h += (3.5 * noise.noise(Vector((x / 60, y / 60, 0.5))) + 1.5 * noise.noise(Vector((x / 15, y / 15, 2)))) * (1 if x > -600 else 0.3)
    r = math.hypot(x + 2500, y)
    h += max(0, (abs(x + 2500) - 3500) / 4000) ** 1.4 * 700 * (0.6 + 0.4 * noise.noise(Vector((x / 1800, y / 1800, 5))))
    if y > 3000 or y < -3000: h += max(0, (abs(y) - 3000) / 3000) * 350 * (0.7 + 0.3 * noise.noise(Vector((x / 900, y / 900, 3))))
    return h
def height(x, y):
    h = raw_h(x, y)
    for x0, y0, x1, y1, z in TERRACES:
        dx = max(x0 - x, 0, x - x1); dy = max(y0 - y, 0, y - y1); d = math.hypot(dx, dy)
        if d < 8: k = d / 8; h = z * (1 - k) + h * k
    return h
def grid(name, x0, x1, y0, y1, nx, ny, material, drop=0.0, hole=None):
    bm = bmesh.new(); vs = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x, y = x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny
            z = height(x, y)
            if hole and hole[0] < x < hole[1] and hole[2] < y < hole[3]: z -= drop
            row.append(bm.verts.new((x, y, z)))
        vs.append(row)
    for j in range(ny):
        for i in range(nx): bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    ob = new_obj(name, bm, material)
    for p in ob.data.polygons: p.use_smooth = True
grid('hillside', -700, 900, -900, 900, 230, 260, M_SOIL)
grid('kyoto_plain_and_mountains', -14000, 6000, -12000, 12000, 140, 160, M_FAR, 3.0, (-690, 890, -890, 890))
bm = bmesh.new(); boxc(bm, -6000, -6000, -660, 6000, -90.2, -89.9); new_obj('city_ground', bm, M_CITY)

# ---------------------------------------------------------------- the main hall (Hondo) and the stage (butai)
bm_w, bm_p, bm_r, bm_rail, bm_f = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
HX0, HX1, HY = -14, 16, 18
boxc(bm_w, HX0, -HY, HX1, HY, 0, 7.5)
for x in range(HX0, HX1 + 1, 3):
    for y in (-HY - 0.3, HY + 0.3): boxc(bm_p, x - 0.35, y - 0.35, x + 0.35, y + 0.35, 0, 8)
for y in range(-HY, HY + 1, 3):
    for x in (HX0 - 0.3, HX1 + 0.3): boxc(bm_p, x - 0.35, y - 0.35, x + 0.35, y + 0.35, 0, 8)
jroof(bm_r, 1, 0, 19, 23, 8.0, 12.5, 0.55, 0.6, 12, 0.9)                 # the great hinoki-bark roof
# side wings framing the stage, with their own small gabled roofs
bm_t = bmesh.new()
for sy in (-1, 1):
    boxc(bm_w, -24, sy * 12 - 4, -14, sy * 12 + 4, 0, 6)
    jroof(bm_t, -19, sy * 12, 6.5, 5.5, 6.3, 4.2, 0.45, 0.5, 8, 0.6)
# the stage, cantilevered over the ravine on a lattice of keyaki pillars and nuki ties
SX0, SX1, SY = -34, -14, 10
boxc(bm_f, SX0, -SY, SX1, SY, -0.7, 0.0)
for x in range(SX0, SX1 + 1, 3):
    for y in range(-SY, SY + 1, 3):
        g = height(x, y)
        boxc(bm_p, x - 0.45, y - 0.45, x + 0.45, y + 0.45, g - 1, -0.7)
for zt in [-2.5, -5.0, -7.5, -10.0, -12.5]:
    for y in range(-SY, SY + 1, 3):
        if height(SX0, y) < zt: beam(bm_p, (SX0 - 0.6, y, zt), (SX1 + 4, y, zt), 0.35)
    for x in range(SX0, SX1 + 1, 3):
        if height(x, 0) < zt: beam(bm_p, (x, -SY - 0.6, zt), (x, SY + 0.6, zt), 0.35)
for x in range(SX0, SX1 + 1, 2):   # rail posts
    for y in (-SY + 0.2, SY - 0.2): boxc(bm_rail, x - 0.1, y - 0.1, x + 0.1, y + 0.1, 0, 1.1)
for y in range(-SY, SY + 1, 2): boxc(bm_rail, SX0 + 0.1, y - 0.1, SX0 + 0.3, y + 0.1, 0, 1.1)
boxc(bm_rail, SX0, -SY, SX0 + 0.3, SY, 1.0, 1.2); boxc(bm_rail, SX0, -SY, SX1, -SY + 0.3, 1.0, 1.2); boxc(bm_rail, SX0, SY - 0.3, SX1, SY, 1.0, 1.2)
new_obj('hondo_walls', bm_w, M_WOOD); new_obj('pillars', bm_p, M_PILLAR); new_obj('hondo_roof', bm_r, M_BARK)
new_obj('wing_roofs', bm_t, M_BARK); new_obj('stage_rails', bm_rail, M_RAIL); new_obj('stage_floor', bm_f, M_STAGEF)

# ---------------------------------------------------------------- stone retaining wall with its white railing
bm_s, bm_wr = bmesh.new(), bmesh.new()
for y0 in range(20, 160, 4):
    y1 = y0 + 4; zb = min(height(-34, y0), height(-34, y1)) - 1
    prism(bm_s, [(-34, y0), (-30, y0), (-30, y1), (-34, y1)], zb, 0.0)
    for k in range(2): boxc(bm_wr, -30.4, y0 + k * 2, -30.1, y0 + k * 2 + 0.2, 0, 1.2)
boxc(bm_wr, -30.5, 20, -30.0, 160, 1.1, 1.35)
new_obj('stone_wall', bm_s, M_STONE); new_obj('white_railing', bm_wr, M_WHITE)

# ---------------------------------------------------------------- the vermilion three-story pagoda (Sanjunoto)
def pagoda(cx, cy, z0, stories, base_w, story_h, top_spire, scale=1.0):
    bm_b, bm_rr, bm_tt, bm_s2, bm_y = bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()
    s = scale
    boxc(bm_s2, cx - base_w * .85 * s, cy - base_w * .85 * s, cx + base_w * .85 * s, cy + base_w * .85 * s, z0 - 6, z0 + 1.2 * s)
    z = z0 + 1.2 * s
    for k in range(stories):
        w = (base_w - k * 0.55) * s / 2
        boxc(bm_b, cx - w, cy - w, cx + w, cy + w, z, z + story_h * 0.55 * s)
        for i in range(-2, 3):   # vermilion bracket sets under the eaves
            for side in range(4):
                px, py = [(i * w / 2, -w - .5 * s), (w + .5 * s, i * w / 2), (i * w / 2, w + .5 * s), (-w - .5 * s, i * w / 2)][side]
                boxc(bm_b, cx + px - .4 * s, cy + py - .4 * s, cx + px + .4 * s, cy + py + .4 * s, z + story_h * .55 * s, z + story_h * .72 * s)
        if k > 0:   # balcony with ochre railing
            boxc(bm_y, cx - w - 1.2 * s, cy - w - 1.2 * s, cx + w + 1.2 * s, cy + w + 1.2 * s, z, z + 0.25 * s)
            for side in range(4):
                for i in range(9):
                    t = -1 + 2 * i / 8
                    px, py = [(t * (w + 1.1 * s), -w - 1.1 * s), (w + 1.1 * s, t * (w + 1.1 * s)), (t * (w + 1.1 * s), w + 1.1 * s), (-w - 1.1 * s, t * (w + 1.1 * s))][side]
                    boxc(bm_y, cx + px - .07, cy + py - .07, cx + px + .07, cy + py + .07, z, z + 0.9 * s)
        rw = w + 2.6 * s
        jroof(bm_tt, cx, cy, rw, rw, z + story_h * 0.74 * s, 1.6 * s, 0.05, 1.1 * s, 10, 0.45 * s)
        z += story_h * s
    boxc(bm_b, cx - 1.2 * s, cy - 1.2 * s, cx + 1.2 * s, cy + 1.2 * s, z - story_h * .3 * s, z + .6 * s)
    boxc(bm_rr, cx - .25 * s, cy - .25 * s, cx + .25 * s, cy + .25 * s, z, z + top_spire * s)
    for i in range(9):
        zz = z + 1.5 * s + i * top_spire * 0.075 * s
        boxc(bm_rr, cx - .9 * s, cy - .9 * s, cx + .9 * s, cy + .9 * s, zz, zz + .25 * s)
    new_obj('pagoda_body', bm_b, M_RED); new_obj('pagoda_spire', bm_rr, M_BRONZE); new_obj('pagoda_roofs', bm_tt, M_TILE)
    new_obj('pagoda_base', bm_s2, M_STONE); new_obj('pagoda_balconies', bm_y, M_GOLDW)
pagoda(-18, 128, 0.0, 3, 6.4, 6.6, 9.5)

# ---------------------------------------------------------------- other halls and gates
bm_hw, bm_hr, bm_hp = bmesh.new(), bmesh.new(), bmesh.new()
def hall(cx, cy, hx, hy, h, red=False, roof_rise=None, z0=None):
    z0 = height(cx, cy) if z0 is None else z0
    (bm_hp if red else bm_hw)
    boxc(bm_hp if red else bm_hw, cx - hx, cy - hy, cx + hx, cy + hy, z0 - 3, z0 + h)
    for x in (cx - hx, cx + hx):
        for y in (cy - hy, cy + hy): boxc(bm_hp, x - .3, y - .3, x + .3, y + .3, z0, z0 + h)
    jroof(bm_hr, cx, cy, hx + 2.5, hy + 2.5, z0 + h + 0.2, roof_rise or (min(hx, hy) * 0.9), 0.5, 0.7, 8, 0.5)
hall(12, 46, 9, 7, 6.5)                     # Asakura-do
hall(26, 22, 6, 12, 5.5)                    # Shakado
hall(10, 108, 6, 6, 6.0, True)              # Kaisando
hall(28, 120, 6, 6, 5.5, True)              # Kyodo, the sutra hall
hall(-2, 150, 5, 4, 5.0, True)              # bell tower
hall(4, -74, 8, 10, 6.0)                    # Okunoin
for x in range(-14, 4, 3):                  # Okunoin's small stage on pillars
    for y in range(-84, -63, 3): boxc(bm_hp, x - .3, y - .3, x + .3, y + .3, height(x, y) - 1, -4.0)
boxc(bm_hw, -14, -84, -4, -64, -4.6, -4.0)
for y0, y1, x in [(18, 40, 6), (54, 100, 16)]:   # roofed corridors
    boxc(bm_hw, x - 2, y0, x + 2, y1, height(x, (y0 + y1) / 2), height(x, (y0 + y1) / 2) + 3)
    jroof(bm_hr, x, (y0 + y1) / 2, 3, (y1 - y0) / 2, height(x, (y0 + y1) / 2) + 3.1, 1.6, 0.9, 0.2, 6, 0.3)
# the West Gate and the Nio-mon, vermilion, on the slope below the pagoda
def gate(cx, cy, hx, hy, h, two_story):
    z0 = height(cx, cy)
    for x in (cx - hx, cx - hx / 3, cx + hx / 3, cx + hx):
        for y in (cy - hy, cy + hy): boxc(bm_hp, x - .4, y - .4, x + .4, y + .4, z0, z0 + h)
    boxc(bm_hp, cx - hx - .5, cy - hy - .5, cx + hx + .5, cy + hy + .5, z0 + h - 1.0, z0 + h)
    jroof(bm_hr, cx, cy, hx + 2.8, hy + 2.8, z0 + h + .1, 3.2, 0.5, 0.8, 8, 0.5)
    if two_story:
        boxc(bm_hp, cx - hx + .5, cy - hy + .5, cx + hx - .5, cy + hy - .5, z0 + h + 1.5, z0 + h + 5)
        jroof(bm_hr, cx, cy, hx + 2.4, hy + 2.4, z0 + h + 5.2, 4.0, 0.5, 0.9, 8, 0.5)
gate(-46, 150, 6, 3.5, 6.5, False)
gate(-80, 185, 7, 4, 6.0, True)
new_obj('halls', bm_hw, M_WOOD); new_obj('halls_roofs', bm_hr, M_TILE); new_obj('vermilion_frames', bm_hp, M_RED)
FOOT = [(-40, -26, 48, 32), (-36, 18, 42, 165), (-62, 140, -36, 198), (-18, -98, 34, -52), (-90, 175, -66, 196)]

# ---------------------------------------------------------------- Kyoto in the valley, with a five-story pagoda among the houses
bmc = bmesh.new(); sl = bmc.faces.layers.float.new('seed')
for _ in range(9000):
    x = random.uniform(-5500, -640); y = random.uniform(-3800, 3800)
    dist = math.hypot(x + 640, y)
    tall = random.random() < 0.18 * max(0.2, 1 - dist / 4000)
    w, d = random.uniform(10, 26), random.uniform(10, 26); h = random.uniform(18, 40) if tall else random.uniform(5, 13)
    z = height(x, y) if x > -650 else -90
    s = random.random()
    for f in boxc(bmc, x, y, x + w, y + d, z - 1, z + h): f[sl] = s
for _ in range(2600):   # houses climbing the lower slope, right below the temple
    x = random.uniform(-660, -265); y = random.uniform(-800, 800)
    w, d, h = random.uniform(8, 14), random.uniform(8, 14), random.uniform(5, 9)
    z = height(x, y); s = random.random()
    for f in boxc(bmc, x, y, x + w, y + d, z - 2, z + h): f[sl] = s
new_obj('kyoto_city', bmc, M_CITYB)
pagoda(-760, 330, -90, 5, 7, 6.0, 9, 1.0)   # a distant five-story pagoda, as seen from the terrace

# ---------------------------------------------------------------- trees: autumn maples, green broadleaf, cedars
def canopy_proto(name, leaf, h, r, lumps, conical=False):
    bm = bmesh.new(); boxc(bm, -.25, -.25, .25, .25, 0, h * .5); nt = len(bm.faces)
    if conical:
        g = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r, radius2=0.2, depth=h * 0.85)
        for v in g['verts']: v.co.z += h * 0.55
    else:
        for k in range(lumps):
            a = 2 * math.pi * k / lumps; rr = r * random.uniform(.5, .75)
            g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rr)
            for v in g['verts']: v.co = v.co * random.uniform(.85, 1.15); v.co.z *= .75; v.co += Vector((math.cos(a) * r * .45, math.sin(a) * r * .45, h * random.uniform(.6, .8)))
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * .7)
        for v in g['verts']: v.co = v.co * random.uniform(.85, 1.1); v.co.z = v.co.z * .75 + h * .88
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat(name + '_trunk', (0.12, 0.08, 0.06), 0.9)); me.materials.append(leaf)
    for i, p in enumerate(me.polygons): p.material_index = 0 if i < nt else 1; p.use_smooth = not conical
    return me
LEAVES = {'red': [(0.55, 0.05, 0.02), (0.68, 0.12, 0.03), (0.45, 0.04, 0.03)], 'orange': [(0.78, 0.30, 0.04), (0.72, 0.42, 0.06)],
          'yellow': [(0.70, 0.52, 0.08)], 'green': [(0.12, 0.22, 0.05), (0.08, 0.17, 0.04), (0.18, 0.26, 0.06)], 'cedar': [(0.04, 0.10, 0.04)]}
PROTOS = {k: [canopy_proto(f'{k}_{i}', mat(f'leaf_{k}_{i}', c, 0.8), random.uniform(7, 12), random.uniform(3.5, 5.5), random.randint(4, 6), k == 'cedar')
              for i, c in enumerate(v * (2 if len(v) < 3 else 1))] for k, v in LEAVES.items()}
WEIGHTS = [('red', 0.26), ('orange', 0.16), ('yellow', 0.07), ('green', 0.36), ('cedar', 0.15)]
def pick():
    r = random.random()
    for k, w in WEIGHTS:
        if r < w: return random.choice(PROTOS[k])
        r -= w
    return random.choice(PROTOS['green'])
veg = bpy.data.collections.new('forest'); col.children.link(veg)
def blocked(x, y):
    if -95 < x < -30 and -95 < y < 0: return True      # keep the opening shot under the stage clear
    if x < -260: return True                             # the lower slope is houses, not forest
    for a, b, c, d in FOOT:
        if a < x < c and b < y < d: return True
    return False
def tree(x, y, s):
    ob = bpy.data.objects.new('tree', pick()); veg.objects.link(ob)
    ob.location = (x, y, height(x, y) - 0.3); ob.rotation_euler.z = random.uniform(0, 6.3); ob.scale = (s, s, s * random.uniform(.9, 1.15))
n = 0
while n < 17000:
    x, y = random.uniform(-450, 650), random.uniform(-600, 680)
    if blocked(x, y): continue
    tree(x, y, random.uniform(0.75, 1.25)); n += 1
for _ in range(500):   # trees in the city and temples below
    tree(random.uniform(-3000, -650), random.uniform(-2500, 2500), random.uniform(0.8, 1.2))

# ---------------------------------------------------------------- sunset sky, sun and haze
world = bpy.data.worlds.new('sunset'); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links; bg = wn['Background']
sky = wn.new('ShaderNodeTexGradient'); tc = wn.new('ShaderNodeTexCoord'); mp = wn.new('ShaderNodeMapping'); ramp = wn.new('ShaderNodeValToRGB')
mp.inputs['Rotation'].default_value = (0, math.radians(-90), 0)
sepz = wn.new('ShaderNodeSeparateXYZ'); wl.new(tc.outputs['Generated'], sepz.inputs[0]); wl.new(sepz.outputs['Z'], ramp.inputs['Fac']); wl.new(ramp.outputs['Color'], bg.inputs['Color'])
e = ramp.color_ramp.elements
e[0].position = 0.0; e[0].color = (1.0, 0.52, 0.22, 1); e[1].position = 0.4; e[1].color = (0.06, 0.22, 0.38, 1)
e.new(0.05).color = (0.95, 0.68, 0.40, 1); e.new(0.16).color = (0.45, 0.50, 0.55, 1)
bg.inputs['Strength'].default_value = 0.9
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 5.5; sun.color = (1.0, 0.74, 0.48); sun.angle = math.radians(1.5)
so = bpy.data.objects.new('sun', sun); col.objects.link(so)
so.rotation_euler = Vector((0.9, 0.3, -0.2)).normalized().to_track_quat('-Z', 'Y').to_euler()
HAZE_D = float(arg('--haze', '5500'))
def add_haze(m):
    nt = m.node_tree; N = nt.nodes; out = N.get('Material Output')
    if not out or not out.inputs['Surface'].links: return
    src = out.inputs['Surface'].links[0].from_socket
    lp = N.new('ShaderNodeLightPath')
    e1 = N.new('ShaderNodeMath'); e1.operation = 'DIVIDE'; nt.links.new(lp.outputs['Ray Length'], e1.inputs[0]); e1.inputs[1].default_value = -HAZE_D
    e2 = N.new('ShaderNodeMath'); e2.operation = 'EXPONENT'; nt.links.new(e1.outputs[0], e2.inputs[0])
    e3 = N.new('ShaderNodeMath'); e3.operation = 'SUBTRACT'; e3.inputs[0].default_value = 1.0; nt.links.new(e2.outputs[0], e3.inputs[1])
    e4 = N.new('ShaderNodeMath'); e4.operation = 'MULTIPLY'; nt.links.new(e3.outputs[0], e4.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], e4.inputs[1])
    e5 = N.new('ShaderNodeMath'); e5.operation = 'MULTIPLY'; nt.links.new(e4.outputs[0], e5.inputs[0]); e5.inputs[1].default_value = 0.6
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.58, 0.58, 0.70, 1); em.inputs['Strength'].default_value = 0.8
    mx = N.new('ShaderNodeMixShader'); nt.links.new(e5.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
for m in bpy.data.materials: add_haze(m)

# ---------------------------------------------------------------- camera: under the stage, pull back to the classic view, short orbit
cam_data = bpy.data.cameras.new('cam'); cam_data.clip_end = 40000
cam = bpy.data.objects.new('camera', cam_data); col.objects.link(cam); scn.camera = cam
target = bpy.data.objects.new('cam_target', None); col.objects.link(target)
tr = cam.constraints.new('TRACK_TO'); tr.target = target; tr.track_axis = 'TRACK_NEGATIVE_Z'; tr.up_axis = 'UP_Y'
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
def ss(v): v = min(1, max(0, v)); return v * v * (3 - 2 * v)
C = Vector((0, 40, 0))
p0, p1 = Vector((-50, -22, -6)), Vector((-75, -70, 2))
t0_, t1_ = Vector((-22, 0, -3)), Vector((-12, 10, 2))
r1 = (p1 - C).to_2d().length; a1 = math.atan2((p1 - C).y, (p1 - C).x)
for fr in range(1, FRAMES + 1):
    if fr <= 30:
        u = ss((fr - 1) / 29); cl = p0.lerp(p1, u); tl = t0_.lerp(t1_, u); lens = 26 + 4 * u
    else:
        u = ss((fr - 30) / (FRAMES - 30))
        rad = r1 + (400 - r1) * u ** 1.2
        ang = a1 + (math.radians(-112) - a1) * u + math.radians(-16) * ss((fr - 110) / (FRAMES - 110)) ** 1.3
        cl = Vector((C.x + rad * math.cos(ang), C.y + rad * math.sin(ang), 2 + 48 * u ** 1.2))
        tl = t1_.lerp(Vector((-105, 78, -20)), u); lens = 30 + 4 * u
    cam.location = cl; target.location = tl; cam_data.lens = lens
    cam.keyframe_insert('location', frame=fr); target.keyframe_insert('location', frame=fr); cam_data.keyframe_insert('lens', frame=fr)
scn.frame_start, scn.frame_end = 1, FRAMES; scn.render.fps = 24

r = scn.render
r.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.cycles.max_bounces = 4
r.resolution_x, r.resolution_y = RW, RH; r.resolution_percentage = 100
scn.view_settings.view_transform = 'AgX'; scn.view_settings.exposure = float(arg('--exposure', '-0.6'))
r.image_settings.file_format = 'PNG'
r.use_overwrite = False
if '--save' in args: bpy.ops.wm.save_as_mainfile(filepath=arg('--save', ''))
if '--still' in args:
    for fr in arg('--still', '1').split(','):
        scn.frame_set(int(fr)); r.filepath = os.path.join(OUT, f'still_{int(fr):04d}.png'); bpy.ops.render.render(write_still=True)
if '--anim' in args:
    r.filepath = os.path.join(OUT, 'frames', 'f_'); bpy.ops.render.render(animation=True)
print('BUILD_DONE', len(veg.objects), 'trees')
