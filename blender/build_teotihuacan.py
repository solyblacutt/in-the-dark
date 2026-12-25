"""Teotihuacan: Pyramid of the Moon, its plaza and the Avenue of the Dead, late-afternoon haze, camera pull-back with a slow orbit.

Run:  python build_teotihuacan.py [--still N,M] [--samples S] [--res WxH] [--out DIR] [--anim] [--save FILE]
Units are meters. X = east, Y = north. Pyramid of the Moon near the origin, facing south down the avenue.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, noise

args = sys.argv[1:]
def arg(name, default):
    return args[args.index(name) + 1] if name in args else default
OUT = arg('--out', '/home/user/obelisco/teo_out')
SAMPLES = int(arg('--samples', '16'))
RW, RH = map(int, arg('--res', '960x540').split('x'))
os.makedirs(OUT, exist_ok=True)
random.seed(100)
FRAMES = 192

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
col = scn.collection

# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.8):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    return m

def stone_mat(name, c_dark, c_light, scale, mortar):
    """volcanic stone set in mortar: voronoi cells, mortar at the cell edges, bump"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = scale
    ve = N.new('ShaderNodeTexVoronoi'); ve.feature = 'DISTANCE_TO_EDGE'; ve.inputs['Scale'].default_value = scale
    for v in (vo, ve): Lk(tc.outputs['Object'], v.inputs['Vector'])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.08; Lk(tc.outputs['Object'], nz.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*c_dark, 1); cr.color_ramp.elements[1].color = (*c_light, 1)
    sep = N.new('ShaderNodeSeparateColor'); Lk(vo.outputs['Color'], sep.inputs['Color'])
    mixv = N.new('ShaderNodeMath'); mixv.operation = 'MULTIPLY_ADD'
    Lk(sep.outputs[0], mixv.inputs[0]); mixv.inputs[1].default_value = 0.6; Lk(nz.outputs['Fac'], mixv.inputs[2])
    Lk(mixv.outputs[0], cr.inputs['Fac'])
    edge = N.new('ShaderNodeMapRange'); Lk(ve.outputs['Distance'], edge.inputs['Value'])
    edge.inputs['From Min'].default_value = 0.0; edge.inputs['From Max'].default_value = mortar
    mortar_mix = N.new('ShaderNodeMix'); mortar_mix.data_type = 'RGBA'
    mortar_mix.inputs['A'].default_value = (0.33, 0.31, 0.27, 1)
    Lk(edge.outputs['Result'], mortar_mix.inputs['Factor']); Lk(cr.outputs['Color'], mortar_mix.inputs['B'])
    Lk(mortar_mix.outputs['Result'], b.inputs['Base Color'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.6; bump.inputs['Distance'].default_value = 0.05
    Lk(edge.outputs['Result'], bump.inputs['Height']); Lk(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.92
    return m

M_STONE = stone_mat('tezontle_stone', (0.09, 0.085, 0.08), (0.27, 0.25, 0.22), 2.4, 0.08)
M_STONE2 = stone_mat('platform_stone', (0.11, 0.1, 0.09), (0.30, 0.27, 0.23), 3.0, 0.09)
M_PLAZA = mat('plaza_ground', (0.36, 0.34, 0.31), 0.95)
M_PATH = mat('dirt_path', (0.52, 0.42, 0.3), 0.95)
M_LEAF = mat('pirul_leaves', (0.09, 0.17, 0.05), 0.85)
M_LEAF2 = mat('tree_leaves', (0.06, 0.13, 0.05), 0.85)
M_SHRUB = mat('shrub', (0.11, 0.2, 0.06), 0.85)
M_TRUNK = mat('trunk', (0.12, 0.09, 0.07), 0.9)
M_NOPAL = mat('nopal', (0.12, 0.22, 0.1), 0.6)
M_AGAVE = mat('maguey', (0.2, 0.3, 0.24), 0.55)
M_HOUSE = mat('distant_houses', (0.75, 0.73, 0.7), 0.9)
M_FAR = mat('far_hills', (0.16, 0.18, 0.12), 0.95)

def ground_mat():
    m = bpy.data.materials.new('dry_grass_ground'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord')
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 0.02; n1.inputs['Detail'].default_value = 6
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 0.6; n2.inputs['Detail'].default_value = 8
    for n in (n1, n2): Lk(tc.outputs['Object'], n.inputs['Vector'])
    cr = N.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
    e[0].color = (0.30, 0.22, 0.12, 1); e[1].color = (0.62, 0.47, 0.22, 1); e.new(0.45).color = (0.50, 0.38, 0.18, 1); e.new(0.7).color = (0.36, 0.33, 0.15, 1)
    mix = N.new('ShaderNodeMath'); mix.operation = 'MULTIPLY_ADD'
    Lk(n2.outputs['Fac'], mix.inputs[0]); mix.inputs[1].default_value = 0.35; Lk(n1.outputs['Fac'], mix.inputs[2])
    Lk(mix.outputs[0], cr.inputs['Fac']); Lk(cr.outputs['Color'], b.inputs['Base Color'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.4; Lk(n2.outputs['Fac'], bump.inputs['Height']); Lk(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.95
    return m
M_GROUND = ground_mat()

def grass_mat():
    m = bpy.data.materials.new('grass_blades'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; b = N['Principled BSDF']
    at = N.new('ShaderNodeAttribute'); at.attribute_type = 'GEOMETRY'; at.attribute_name = 'g'
    cr = N.new('ShaderNodeValToRGB'); e = cr.color_ramp.elements
    e[0].color = (0.42, 0.31, 0.13, 1); e[1].color = (0.75, 0.6, 0.3, 1); e.new(0.5).color = (0.6, 0.46, 0.2, 1)
    nt.links.new(at.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.8
    return m
M_GRASS = grass_mat()

# ---------------------------------------------------------------- helpers
def new_obj(name, bm, material):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); col.objects.link(ob)
    for mm in (material if isinstance(material, list) else [material]): me.materials.append(mm)
    return ob

def frustum(bm, cx, cy, w0, d0, w1, d1, z0, z1):
    lo = [bm.verts.new(p) for p in [(cx - w0 / 2, cy - d0 / 2, z0), (cx + w0 / 2, cy - d0 / 2, z0), (cx + w0 / 2, cy + d0 / 2, z0), (cx - w0 / 2, cy + d0 / 2, z0)]]
    hi = [bm.verts.new(p) for p in [(cx - w1 / 2, cy - d1 / 2, z1), (cx + w1 / 2, cy - d1 / 2, z1), (cx + w1 / 2, cy + d1 / 2, z1), (cx - w1 / 2, cy + d1 / 2, z1)]]
    for i in range(4):
        j = (i + 1) % 4; bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(hi); bm.faces.new(list(reversed(lo)))

def boxc(bm, x0, y0, x1, y1, z0, z1):
    frustum(bm, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, x1 - x0, y1 - y0, z0, z1)

def slab(bm, p0, p1, z0a, z0b, z1a, z1b, half_w, side):
    """sloped bar from p0 (heights z0a..z0b) to p1 (z1a..z1b), side = unit vector across"""
    s = Vector((side[0], side[1], 0)) * half_w
    P0, P1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    v = [bm.verts.new(q) for q in [P0 - s + Vector((0, 0, z0a)), P0 + s + Vector((0, 0, z0a)), P1 + s + Vector((0, 0, z1a)), P1 - s + Vector((0, 0, z1a)),
                                    P0 - s + Vector((0, 0, z0b)), P0 + s + Vector((0, 0, z0b)), P1 + s + Vector((0, 0, z1b)), P1 - s + Vector((0, 0, z1b))]]
    for f in [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]:
        bm.faces.new([v[i] for i in f])

def stair(bm, front, direction, run, width, z0, z1, rise=0.34):
    """steps climbing from `front` (ground edge) along `direction` (unit xy) by `run`, from z0 to z1, with alfardas"""
    d = Vector((direction[0], direction[1], 0)); side = Vector((-d.y, d.x, 0)); F = Vector((front[0], front[1], 0))
    n = max(2, int((z1 - z0) / rise)); hw = width / 2
    for k in range(n):
        a = F + d * (run * k / n); b = F + d * (run + 1.0)
        c = [a - side * hw, a + side * hw, b + side * hw, b - side * hw]
        lo = [bm.verts.new((p.x, p.y, z0 + k * (z1 - z0) / n - 0.3)) for p in c]
        hi = [bm.verts.new((p.x, p.y, z0 + (k + 1) * (z1 - z0) / n)) for p in c]
        for i in range(4):
            j = (i + 1) % 4; bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        bm.faces.new(hi); bm.faces.new(list(reversed(lo)))
    for sgn in (1, -1):
        c0 = F + side * sgn * (hw + 0.8) - d * 0.6; c1 = F + side * sgn * (hw + 0.8) + d * (run + 0.4)
        slab(bm, c0, c1, z0, z0 + 1.3, z1, z1 + 1.1, 0.8, side)

def talud_tablero(bm, cx, cy, hx, hy, z0, h_talud=1.6, h_tab=2.2, inset=1.1):
    """one Teotihuacan body: sloped talud, then a framed vertical tablero"""
    frustum(bm, cx, cy, 2 * hx, 2 * hy, 2 * (hx - inset), 2 * (hy - inset), z0, z0 + h_talud)
    zt = z0 + h_talud; tx, ty = hx - inset + 0.35, hy - inset + 0.35
    boxc(bm, cx - tx, cy - ty, cx + tx, cy + ty, zt, zt + h_tab)
    boxc(bm, cx - tx - 0.25, cy - ty - 0.25, cx + tx + 0.25, cy + ty + 0.25, zt, zt + 0.3)          # lower frame
    boxc(bm, cx - tx - 0.35, cy - ty - 0.35, cx + tx + 0.35, cy + ty + 0.35, zt + h_tab - 0.45, zt + h_tab)  # upper cornice
    return hx - inset * 0.9, hy - inset * 0.9, zt + h_tab

DIRS = {'N': (0, 1), 'S': (0, -1), 'E': (1, 0), 'W': (-1, 0)}
footprints = []   # (x0, y0, x1, y1) to keep plants off the monuments
def platform(bm, cx, cy, hx, hy, bodies, face, sw=None):
    z = 0; x, y = hx, hy
    for _ in range(bodies):
        x, y, z = talud_tablero(bm, cx, cy, x, y, z)
    boxc(bm, cx - x - .2, cy - y - .2, cx + x + .2, cy + y + .2, z, z + 0.25)
    fx, fy = DIRS[face]; out = Vector((fx, fy, 0))
    reach = hx if fx else hy
    sw = sw or min(hx, hy) * 0.55
    run = z * 1.25
    front = Vector((cx, cy, 0)) + out * (reach + run * 0.55)
    stair(bm, front, -out, run, sw, 0, z)
    footprints.append((cx - hx - 4, cy - hy - 4, cx + hx + 4, cy + hy + 4))
    if fx: footprints.append((min(front.x, cx) - 4, cy - sw, max(front.x, cx) + 4, cy + sw))
    else: footprints.append((cx - sw, min(front.y, cy) - 4, cx + sw, max(front.y, cy) + 4))

# ---------------------------------------------------------------- terrain
def height(x, y):
    """flat site, natural mounds to the east, the valley falling away to the north, Cerro Gordo far north"""
    d_site = max(0.0, min(abs(x) - 25, 999)) if -1300 < y < -60 else 999
    h = 2.5 * noise.noise(Vector((x / 180, y / 180, 0.3))) + 1.2 * noise.noise(Vector((x / 40, y / 40, 1.7)))
    h += 20 * math.exp(-((x - 250) ** 2 + (y + 40) ** 2) / 140 ** 2) + 12 * math.exp(-((x + 300) ** 2 + (y - 120) ** 2) / 120 ** 2)
    h -= 6 * max(0, min(1, (y - 250) / 900))
    r = math.hypot(x, y)
    h += max(0, (r - 3500) / 6000) ** 1.5 * 900 * (0.6 + 0.4 * noise.noise(Vector((x / 2500, y / 2500, 4))))
    h += 650 * math.exp(-((x + 300) ** 2 + (y - 5200) ** 2) / 1900 ** 2)
    flat = min(1.0, d_site / 30) if d_site < 999 else 1.0
    for (cx, cy, ax, ay) in [(0, 0, 105, 110), (0, -135, 150, 95)]:
        k = ((x - cx) / ax) ** 2 + ((y - cy) / ay) ** 2
        flat = min(flat, max(0, (k - 1) / 0.6))
    return h * flat

def grid(name, half, n, material, drop=0.0, hole=0.0):
    bm = bmesh.new(); step = 2 * half / n; vs = []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            x, y = -half + i * step, -half + j * step
            z = height(x, y) - (drop if abs(x) < hole and abs(y) < hole else 0)
            row.append(bm.verts.new((x, y, z)))
        vs.append(row)
    for j in range(n):
        for i in range(n):
            bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
    ob = new_obj(name, bm, material)
    for p in ob.data.polygons: p.use_smooth = True
    return ob
grid('terrain_near', 1600, 220, M_GROUND)
grid('terrain_far', 12000, 160, M_GROUND, drop=2.0, hole=1550)

# plaza of the Moon and the Avenue of the Dead (compacted ground)
bm = bmesh.new()
n = 64
pts = [(0 + 150 * math.cos(2 * math.pi * k / n), -135 + 95 * math.sin(2 * math.pi * k / n)) for k in range(n)]
lo = [bm.verts.new((x, y, 0.04)) for x, y in pts]; bm.faces.new(lo)
boxc(bm, -21, -1300, 21, -150, 0.0, 0.05)
new_obj('plaza_and_avenue', bm, M_PLAZA)

# ---------------------------------------------------------------- Pyramid of the Moon
bm = bmesh.new()
cy = 18.0
levels = [(0, 12, 144, 154, 130, 140), (12, 22, 124, 134, 110, 120), (22, 31, 104, 114, 90, 100), (31, 38, 84, 94, 70, 80)]
for z0, z1, w0, d0, w1, d1 in levels:
    frustum(bm, 0, cy, w0, d0, w1, d1, z0, z1)
    boxc(bm, -w1 / 2 - 0.3, cy - d1 / 2 - 0.3, w1 / 2 + 0.3, cy + d1 / 2 + 0.3, z1 - 0.5, z1)   # ledge line
for z0, z1, w0, d0, w1, d1 in [(38, 40.5, 64, 74, 54, 62), (40.5, 42.5, 54, 62, 38, 44), (42.5, 43.8, 38, 44, 20, 24)]:
    frustum(bm, 0, cy, w0, d0, w1, d1, z0, z1)   # the worn, rounded summit
# main stair on the south face, above the adosada
for z0, z1, w0, d0, w1, d1 in levels[1:]:
    y0, y1 = cy - d0 / 2, cy - d1 / 2
    stair(bm, (0, y0 - 0.6), (0, 1), (y1 - y0) + 0.6, 15, z0, z1 + 0.2)
footprints.append((-76, cy - 80, 76, cy + 80))

# the adosada: five talud-tablero bodies stepping up in front, cut by a broad central stair
hx, yf, z = 50.0, -114.0, 0.0
yb = cy - 154 / 2 + 6
for i in range(5):
    hy = (yb - yf) / 2
    talud_tablero(bm, 0, (yb + yf) / 2, hx, hy, z, 1.5, 2.3, 0.9)
    z += 3.8; hx -= 3.4; yf += 5.0
boxc(bm, -hx, yf - 1, hx, yb, z, z + 0.3)
ADO_TOP = z
stair(bm, (0, -121), (0, 1), 29, 16, 0, ADO_TOP)
footprints.append((-56, -128, 56, yb))
new_obj('Pyramid_of_the_Moon', bm, M_STONE)

# ---------------------------------------------------------------- Plaza of the Moon platforms and the avenue
bm = bmesh.new()
platform(bm, -94, -86, 27, 20, 4, 'E')
platform(bm, 93, -84, 22, 18, 4, 'W')
platform(bm, 120, -24, 18, 24, 4, 'W')
platform(bm, -120, -22, 18, 24, 3, 'E')
platform(bm, 0, -150, 11, 11, 1, 'S', 8)
platform(bm, -62, -198, 21, 14, 3, 'N')
platform(bm, 52, -206, 22, 17, 3, 'N')
platform(bm, 108, -168, 18, 18, 4, 'W')
platform(bm, -108, -165, 16, 16, 3, 'E')
platform(bm, -150, -110, 14, 18, 2, 'E')
platform(bm, 150, -110, 14, 18, 2, 'W')
y = -255
while y > -1250:
    for sgn in (-1, 1):
        hx_, hy_ = random.uniform(10, 16), random.uniform(10, 18)
        platform(bm, sgn * (24 + hx_ + random.uniform(4, 10)), y + random.uniform(-6, 6), hx_, hy_, random.choice((1, 2, 2, 3)), 'E' if sgn < 0 else 'W')
    y -= random.uniform(48, 62)
# transverse walls with steps across the avenue
for yw in (-330, -560, -800, -1050):
    boxc(bm, -21, yw - 3, 21, yw + 3, 0, 2.2)
    stair(bm, (0, yw - 6.5), (0, 1), 3.5, 30, 0, 2.2)
    stair(bm, (0, yw + 6.5), (0, -1), 3.5, 30, 0, 2.2)
    boxc(bm, -21, yw - 1.5, 21, yw + 1.5, 2.2, 2.6)
# ruined residential compound walls, foreground left
for gx in range(5):
    for gy in range(4):
        x0, y0 = -185 + gx * 9, -275 + gy * 9
        if random.random() < 0.8: boxc(bm, x0, y0, x0 + 9, y0 + 0.9, 0, random.uniform(0.8, 2.4))
        if random.random() < 0.7: boxc(bm, x0, y0, x0 + 0.9, y0 + 9, 0, random.uniform(0.8, 2.4))
footprints.append((-190, -280, -136, -235))
new_obj('plaza_platforms', bm, M_STONE2)

# Pyramid of the Sun, far south-east (seen during the orbit)
bm = bmesh.new()
sx, sy = 235, -760
for z0, z1, w0, w1 in [(0, 21, 222, 186), (21, 37, 174, 146), (37, 48, 136, 112), (48, 58, 102, 80), (58, 65, 70, 44)]:
    frustum(bm, sx, sy, w0, w0, w1, w1, z0, z1)
for z0, z1, w0, w1 in [(21, 37, 174, 146), (37, 48, 136, 112), (48, 58, 102, 80), (58, 65, 70, 44)]:
    stair(bm, (sx - w0 / 2 - 0.6, sy), (1, 0), (w0 - w1) / 2 + 0.6, 16, z0, z1 + .2)
x = sx - 111; zz = 0; hx_ = 22; hy_ = 38
for i in range(4):
    talud_tablero(bm, x - hx_, sy, hx_, hy_, zz, 1.8, 3.2, 1.0); zz += 5.0; hx_ -= 1.5; hy_ -= 2
stair(bm, (x - 50, sy), (1, 0), 30, 16, 0, zz)
footprints.append((sx - 175, sy - 115, sx + 115, sy + 115))
new_obj('Pyramid_of_the_Sun', bm, M_STONE)

# winding dirt paths through the grass
bm = bmesh.new()
def path(points, w=1.6):
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1; nx, ny = -dy / L * w / 2, dx / L * w / 2
        q = [(ax - nx, ay - ny), (bx - nx, by - ny), (bx + nx, by + ny), (ax + nx, ay + ny)]
        bm.faces.new([bm.verts.new((px, py, height(px, py) + 0.06)) for px, py in q])
def wander(x, y, ang, n, step=6):
    pts = []
    for _ in range(n):
        pts.append((x, y)); ang += random.uniform(-0.25, 0.25); x += math.cos(ang) * step; y += math.sin(ang) * step
    return pts
path(wander(-140, -230, -0.6, 60)); path(wander(60, -235, -1.2, 50)); path(wander(150, -150, -0.3, 45)); path(wander(-200, -150, 3.4, 40))
path(wander(90, 40, 0.2, 40)); path(wander(-90, 70, 2.8, 40))
new_obj('dirt_paths', bm, M_PATH)

# ---------------------------------------------------------------- vegetation
def blocked(x, y):
    if -1300 < y < -40 and abs(x) < 23: return True
    if ((x / 150) ** 2 + ((y + 135) / 95) ** 2) < 1: return True
    for a, b, c, d in footprints:
        if a < x < c and b < y < d: return True
    return False

def tree_proto(name, leaf, h, r, lumps):
    bm = bmesh.new()
    for f in [None]:
        pass
    boxc(bm, -0.25, -0.25, 0.25, 0.25, 0, h * 0.55)
    nt = len(bm.faces)
    for k in range(lumps):
        a = 2 * math.pi * k / lumps; rr = r * random.uniform(0.5, 0.8)
        cx, cy, cz = math.cos(a) * r * 0.45, math.sin(a) * r * 0.45, h * random.uniform(0.6, 0.8)
        g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rr)
        for v in g['verts']:
            v.co = v.co * random.uniform(0.85, 1.15); v.co.z *= 0.7; v.co += Vector((cx, cy, cz))
    g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r * 0.75)
    for v in g['verts']: v.co = v.co * random.uniform(0.85, 1.1); v.co.z = v.co.z * 0.7 + h * 0.85
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(M_TRUNK); me.materials.append(leaf)
    for i, p in enumerate(me.polygons):
        p.material_index = 0 if i < nt else 1; p.use_smooth = True
    return me

def nopal_proto(name):
    bm = bmesh.new()
    pads = [(0, 0, 0.45, 0.0)]
    for lvl in range(3):
        new = []
        for (x, y, z, a) in pads[-3:] if lvl else pads:
            for _ in range(random.randint(1, 3)):
                na = a + random.uniform(-0.8, 0.8)
                new.append((x + math.sin(na) * 0.35, y + random.uniform(-0.1, 0.1), z + 0.65, na))
        pads += new
    for (x, y, z, a) in pads:
        g = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0)
        rot = random.uniform(0, 3.14)
        for v in g['verts']:
            px, py, pz = v.co.x * 0.28, v.co.y * 0.06, v.co.z * 0.38
            ca, sa = math.cos(rot), math.sin(rot)
            v.co = Vector((x + px * ca - py * sa, y + px * sa + py * ca, z + pz))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(M_NOPAL)
    return me

def agave_proto(name):
    bm = bmesh.new()
    n = random.randint(16, 24)
    for k in range(n):
        a = 2 * math.pi * k / n + random.uniform(-.1, .1); L = random.uniform(1.0, 1.7); up = random.uniform(0.5, 1.1)
        ca, sa = math.cos(a), math.sin(a)
        base_w = 0.12
        tip = Vector((ca * L * math.cos(up) * 0.9, sa * L * math.cos(up) * 0.9, L * math.sin(up)))
        b1 = Vector((-sa * base_w, ca * base_w, 0.05)); b2 = -b1 + Vector((0, 0, 0.1)); mid = Vector((ca * .05, sa * .05, 0.2))
        v = [bm.verts.new(p) for p in (b1, b2, tip, mid)]
        bm.faces.new((v[0], v[1], v[2])); bm.faces.new((v[1], v[3], v[2])); bm.faces.new((v[3], v[0], v[2]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(M_AGAVE)
    return me

def shrub_proto(name, r):
    bm = bmesh.new(); g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in g['verts']: v.co = v.co * random.uniform(0.8, 1.15); v.co.z = v.co.z * 0.75 + r * 0.6
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(M_SHRUB)
    for p in me.polygons: p.use_smooth = True
    return me

TREES = [tree_proto(f'pirul_{i}', M_LEAF if i % 2 else M_LEAF2, random.uniform(8, 12), random.uniform(4.2, 6.0), random.randint(4, 6)) for i in range(5)]
NOPAL = [nopal_proto(f'nopal_{i}') for i in range(4)]
AGAVE = [agave_proto(f'maguey_{i}') for i in range(3)]
SHRUB = [shrub_proto(f'shrub_{i}', r) for i, r in enumerate((0.6, 0.9, 1.3))]
veg = bpy.data.collections.new('vegetation'); col.children.link(veg)
def place(me, x, y, s=1.0):
    ob = bpy.data.objects.new(me.name, me); veg.objects.link(ob)
    ob.location = (x, y, height(x, y) - 0.05); ob.rotation_euler.z = random.uniform(0, 6.28); ob.scale = (s, s, s * random.uniform(0.9, 1.1))

def scatter(count, rmax, fn, cx=0, cy=-200):
    k = 0; tries = 0
    while k < count and tries < count * 20:
        tries += 1
        x, y = cx + random.uniform(-rmax, rmax), cy + random.uniform(-rmax, rmax)
        if blocked(x, y): continue
        fn(x, y); k += 1

# trees cluster in groves (as in the photo), shrubs and cacti scatter on the slopes
groves = [(random.uniform(-420, 420), random.uniform(-700, 350)) for _ in range(46)]
def grove_tree(x, y):
    gx, gy = random.choice(groves)
    x, y = gx + random.gauss(0, 25), gy + random.gauss(0, 25)
    if not blocked(x, y): place(random.choice(TREES), x, y, random.uniform(0.8, 1.3))
scatter(900, 800, grove_tree)
scatter(160, 700, lambda x, y: place(random.choice(TREES), x, y, random.uniform(0.7, 1.2)))
scatter(1800, 450, lambda x, y: place(random.choice(SHRUB), x, y, random.uniform(0.7, 1.8)))
scatter(500, 550, lambda x, y: place(random.choice(NOPAL), x, y, random.uniform(0.9, 1.6)))
scatter(450, 550, lambda x, y: place(random.choice(AGAVE), x, y, random.uniform(0.8, 1.3)))
# the green valley beyond, with orchards and distant houses
for _ in range(2600):
    x, y = random.uniform(-3000, 3000), random.uniform(300, 4200)
    if random.random() < 0.6 and abs(noise.noise(Vector((x / 400, y / 400, 2)))) > 0.25: continue
    place(random.choice(TREES), x, y, random.uniform(0.9, 1.5))
for _ in range(700):
    x, y = random.uniform(-3000, 3000), random.uniform(-3000, -1300)
    place(random.choice(TREES), x, y, random.uniform(0.9, 1.5))
bm = bmesh.new()
for _ in range(1800):
    x, y = random.uniform(-3200, 3200), random.uniform(900, 4500)
    if abs(x) < 400 and y < 1500: continue
    w, d, h = random.uniform(6, 14), random.uniform(6, 14), random.uniform(3, 7)
    z = height(x, y)
    boxc(bm, x, y, x + w, y + d, z - 1, z + h)
new_obj('distant_houses', bm, M_HOUSE)

# dry grass tufts as one mesh, denser near the monuments and the camera path
bm = bmesh.new(); gl = bm.faces.layers.float.new('g')
tufts = 0
while tufts < 60000:
    x, y = random.uniform(-450, 450), random.uniform(-650, 250)
    if blocked(x, y): continue
    z = height(x, y); gval = random.random(); h0 = random.uniform(0.35, 0.9)
    for b in range(3):
        a = random.uniform(0, 6.28); w = 0.08
        p0 = Vector((x + math.cos(a) * w, y + math.sin(a) * w, z)); p1 = Vector((x - math.cos(a) * w, y - math.sin(a) * w, z))
        tip = Vector((x + random.uniform(-.25, .25), y + random.uniform(-.25, .25), z + h0))
        f = bm.faces.new([bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(tip)]); f[gl] = gval
    tufts += 1
new_obj('dry_grass', bm, M_GRASS)

# ---------------------------------------------------------------- sky, sun, haze
world = bpy.data.worlds.new('afternoon'); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links; bg = wn['Background']
sky = wn.new('ShaderNodeTexGradient'); tc = wn.new('ShaderNodeTexCoord'); mp = wn.new('ShaderNodeMapping'); ramp = wn.new('ShaderNodeValToRGB')
mp.inputs['Rotation'].default_value = (0, math.radians(-90), 0)
wl.new(tc.outputs['Generated'], mp.inputs['Vector']); wl.new(mp.outputs['Vector'], sky.inputs['Vector'])
wl.new(sky.outputs['Fac'], ramp.inputs['Fac']); wl.new(ramp.outputs['Color'], bg.inputs['Color'])
e = ramp.color_ramp.elements
e[0].position = 0.5; e[0].color = (0.72, 0.76, 0.80, 1)
e[1].position = 0.72; e[1].color = (0.12, 0.28, 0.62, 1)
e.new(0.55).color = (0.48, 0.58, 0.74, 1)
bg.inputs['Strength'].default_value = 0.75
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 6.0; sun.color = (1.0, 0.88, 0.72); sun.angle = math.radians(1.2)
so = bpy.data.objects.new('sun', sun); col.objects.link(so)
direction = Vector((0.82, 0.38, -0.45)).normalized()
so.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# ---------------------------------------------------------------- camera: summit close-up, pull back south, slow orbit
cam_data = bpy.data.cameras.new('cam'); cam_data.clip_end = 30000
cam = bpy.data.objects.new('camera', cam_data); col.objects.link(cam); scn.camera = cam
target = bpy.data.objects.new('cam_target', None); col.objects.link(target)
tr = cam.constraints.new('TRACK_TO'); tr.target = target; tr.track_axis = 'TRACK_NEGATIVE_Z'; tr.up_axis = 'UP_Y'
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
def ss(v): v = min(1, max(0, v)); return v * v * (3 - 2 * v)
C = Vector((0, -30, 0))
p_close0, p_close1 = Vector((22, -150, 10)), Vector((30, -175, 22))
t_close0, t_close1 = Vector((0, -15, 30)), Vector((0, -20, 22))
r1 = (p_close1 - C).to_2d().length; a1 = math.atan2((p_close1 - C).y, (p_close1 - C).x)
for fr in range(1, FRAMES + 1):
    if fr <= 30:
        u = ss((fr - 1) / 29); cl = p_close0.lerp(p_close1, u); tl = t_close0.lerp(t_close1, u); lens = 28 + 4 * u
    else:
        u = ss((fr - 30) / (FRAMES - 30))
        rad = r1 + (480 - r1) * u ** 1.2
        ang = a1 + (math.radians(-72) - a1) * u + math.radians(-34) * ss((fr - 100) / (FRAMES - 100)) ** 1.3
        cl = Vector((C.x + rad * math.cos(ang), C.y + rad * math.sin(ang), 32 + 105 * u ** 1.2))
        tl = t_close1.lerp(Vector((0, -50, 10)), u); lens = 30 + 14 * u
    cam.location = cl; target.location = tl; cam_data.lens = lens
    cam.keyframe_insert('location', frame=fr); target.keyframe_insert('location', frame=fr); cam_data.keyframe_insert('lens', frame=fr)
scn.frame_start, scn.frame_end = 1, FRAMES
scn.render.fps = 24

r = scn.render
r.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.cycles.max_bounces = 4
scn.cycles.volume_bounces = 0
r.resolution_x, r.resolution_y = RW, RH; r.resolution_percentage = 100
scn.view_settings.view_transform = 'AgX'
scn.view_settings.exposure = float(arg('--exposure', '-0.75'))
r.image_settings.file_format = 'PNG'
r.use_overwrite = False

# atmospheric haze: camera-ray distance fog built into every material (GPU-free)
HAZE_D = float(arg('--haze', '3200'))
def add_haze(m):
    nt = m.node_tree; N = nt.nodes; out = N.get('Material Output')
    if not out or not out.inputs['Surface'].links: return
    src = out.inputs['Surface'].links[0].from_socket
    lp = N.new('ShaderNodeLightPath')
    e1 = N.new('ShaderNodeMath'); e1.operation = 'DIVIDE'; nt.links.new(lp.outputs['Ray Length'], e1.inputs[0]); e1.inputs[1].default_value = -HAZE_D
    e2 = N.new('ShaderNodeMath'); e2.operation = 'EXPONENT'; nt.links.new(e1.outputs[0], e2.inputs[0])
    e3 = N.new('ShaderNodeMath'); e3.operation = 'SUBTRACT'; e3.inputs[0].default_value = 1.0; nt.links.new(e2.outputs[0], e3.inputs[1])
    e4 = N.new('ShaderNodeMath'); e4.operation = 'MULTIPLY'; nt.links.new(e3.outputs[0], e4.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], e4.inputs[1])
    e5 = N.new('ShaderNodeMath'); e5.operation = 'MULTIPLY'; nt.links.new(e4.outputs[0], e5.inputs[0]); e5.inputs[1].default_value = 0.55
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.70, 0.75, 0.80, 1); em.inputs['Strength'].default_value = 0.85
    mx = N.new('ShaderNodeMixShader'); nt.links.new(e5.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
for m in bpy.data.materials: add_haze(m)

if '--save' in args:
    bpy.ops.wm.save_as_mainfile(filepath=arg('--save', ''))
if '--still' in args:
    for fr in arg('--still', '1').split(','):
        scn.frame_set(int(fr)); r.filepath = os.path.join(OUT, f'still_{int(fr):04d}.png')
        bpy.ops.render.render(write_still=True)
if '--anim' in args:
    r.filepath = os.path.join(OUT, 'frames', 'f_')
    bpy.ops.render.render(animation=True)
print('BUILD_DONE', len(veg.objects), 'plants')
