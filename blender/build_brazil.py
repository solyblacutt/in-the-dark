"""Rio de Janeiro: the statue on Corcovado, the Tijuca forest, Botafogo cove with the city, favelas on the hills,
Sugarloaf and Urca, Guanabara Bay, Niteroi and the ocean. Sunny day. Camera pull-back with a short orbit around the statue.
The statue is a simplified figure (robe, outstretched arms, pedestal), part of the landscape.

Run:  python build_brazil.py [--still N,M] [--samples S] [--res WxH] [--out DIR] [--anim] [--save FILE]
Units are meters. X = east, Y = north. Statue at the origin on the Corcovado summit (710 m).
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, noise

args = sys.argv[1:]
def arg(name, default):
    return args[args.index(name) + 1] if name in args else default
OUT = arg('--out', '/home/user/obelisco/rio_out')
SAMPLES = int(arg('--samples', '10'))
RW, RH = map(int, arg('--res', '960x540').split('x'))
os.makedirs(OUT, exist_ok=True)
random.seed(1931)
FRAMES = 192

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene; col = scn.collection

def mat(name, color, rough=0.7, metallic=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metallic
    return m
M_SOAP = mat('soapstone', (0.74, 0.74, 0.68), 0.6)
M_CONC = mat('platform_concrete', (0.62, 0.6, 0.56), 0.85)
M_RAIL = mat('railing', (0.2, 0.2, 0.2), 0.5, 0.6)
M_BOAT = mat('boats', (0.92, 0.92, 0.9), 0.4)

def land_mat():
    """sand at the shore, city ground in the lowlands, forest on the slopes, bare granite where it is steep"""
    m = bpy.data.materials.new('land'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    geo = N.new('ShaderNodeNewGeometry'); sep = N.new('ShaderNodeSeparateXYZ'); Lk(geo.outputs['Position'], sep.inputs[0])
    nsep = N.new('ShaderNodeSeparateXYZ'); Lk(geo.outputs['Normal'], nsep.inputs[0])
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.006; nz.inputs['Detail'].default_value = 10
    Lk(tc.outputs['Object'], nz.inputs['Vector'])
    forest = N.new('ShaderNodeValToRGB'); fe = forest.color_ramp.elements
    fe[0].color = (0.015, 0.05, 0.015, 1); fe[1].color = (0.06, 0.15, 0.03, 1); Lk(nz.outputs['Fac'], forest.inputs['Fac'])
    steep = N.new('ShaderNodeMapRange'); Lk(nsep.outputs['Z'], steep.inputs['Value'])
    steep.inputs['From Min'].default_value = 0.55; steep.inputs['From Max'].default_value = 0.75; steep.inputs['To Min'].default_value = 1; steep.inputs['To Max'].default_value = 0
    rock = N.new('ShaderNodeMix'); rock.data_type = 'RGBA'; rock.inputs['B'].default_value = (0.32, 0.30, 0.28, 1)
    Lk(steep.outputs['Result'], rock.inputs['Factor']); Lk(forest.outputs['Color'], rock.inputs['A'])
    low = N.new('ShaderNodeMapRange'); Lk(sep.outputs['Z'], low.inputs['Value'])
    low.inputs['From Min'].default_value = 18; low.inputs['From Max'].default_value = 32; low.inputs['To Min'].default_value = 1; low.inputs['To Max'].default_value = 0
    city = N.new('ShaderNodeMix'); city.data_type = 'RGBA'; city.inputs['B'].default_value = (0.36, 0.35, 0.33, 1)
    Lk(low.outputs['Result'], city.inputs['Factor']); Lk(rock.outputs['Result'], city.inputs['A'])
    sand_f = N.new('ShaderNodeMapRange'); Lk(sep.outputs['Z'], sand_f.inputs['Value'])
    sand_f.inputs['From Min'].default_value = 2.5; sand_f.inputs['From Max'].default_value = 4.0; sand_f.inputs['To Min'].default_value = 1; sand_f.inputs['To Max'].default_value = 0
    sand = N.new('ShaderNodeMix'); sand.data_type = 'RGBA'; sand.inputs['B'].default_value = (0.86, 0.79, 0.62, 1)
    Lk(sand_f.outputs['Result'], sand.inputs['Factor']); Lk(city.outputs['Result'], sand.inputs['A'])
    Lk(sand.outputs['Result'], b.inputs['Base Color'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.4; Lk(nz.outputs['Fac'], bp.inputs['Height']); Lk(bp.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.9
    return m
M_LAND = land_mat()
def water_mat():
    m = bpy.data.materials.new('sea'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.005, 0.04, 0.14, 1); b.inputs['Roughness'].default_value = 0.1
    tc = N.new('ShaderNodeTexCoord'); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.08; nz.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.1
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_SEA = water_mat()
def blocks_mat(name, colors):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; b = N['Principled BSDF']
    at = N.new('ShaderNodeAttribute'); at.attribute_type = 'GEOMETRY'; at.attribute_name = 'seed'
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.interpolation = 'CONSTANT'; e = cr.color_ramp.elements
    e[0].color = (*colors[0], 1); e[1].position = 1.0; e[1].color = (*colors[-1], 1)
    for i, c in enumerate(colors[1:-1]): e.new((i + 1) / (len(colors) - 1)).color = (*c, 1)
    nt.links.new(at.outputs['Fac'], cr.inputs['Fac']); nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.8
    return m
M_CITY = blocks_mat('city_buildings', [(0.62, 0.6, 0.56), (0.45, 0.44, 0.42), (0.75, 0.72, 0.66), (0.35, 0.37, 0.4), (0.6, 0.52, 0.42), (0.52, 0.5, 0.47)])
M_FAVELA = blocks_mat('favela_houses', [(0.62, 0.33, 0.2), (0.82, 0.72, 0.55), (0.55, 0.6, 0.65), (0.75, 0.45, 0.3), (0.9, 0.85, 0.7), (0.5, 0.28, 0.18)])

def new_obj(name, bm, material):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); col.objects.link(ob)
    for mm in (material if isinstance(material, list) else [material]): me.materials.append(mm)
    return ob
def boxc(bm, x0, y0, x1, y1, z0, z1):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]; hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    fs = []
    for i in range(4):
        j = (i + 1) % 4; fs.append(bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    fs.append(bm.faces.new(hi)); fs.append(bm.faces.new(list(reversed(lo))))
    return fs

# ---------------------------------------------------------------- terrain
def g2(x, y, cx, cy, rx, ry, p=1.0):
    return math.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) ** p)
def sea_mask(x, y):
    x += 110 * noise.noise(Vector((x / 500, y / 500, 7))); y += 110 * noise.noise(Vector((x / 500, y / 500, 9)))
    m = 0.0
    m = max(m, 1 - min(1, (((x - 3150) / 720) ** 2 + ((y - 950) / 520) ** 2)))                 # Botafogo cove
    m = max(m, min(1, max(0, (y - 1700) / 500)) * min(1, max(0, (x - 1800) / 500)) * (1 - min(1, max(0, (x - 7600) / 400))))  # Guanabara Bay
    m = max(m, min(1, max(0, (x - 3800) / 400)) * min(1, max(0, (y - 1200) / 300)))           # bay mouth
    m = max(m, min(1, max(0, (-y - 900) / 400)) * min(1, max(0, (x - 2600) / 500)))           # Atlantic, south-east
    m = max(m, min(1, max(0, (-y - 5200) / 600)))                                              # Atlantic, south
    m = max(m, 1 - min(1, (((x - 1800) / 900) ** 2 + ((y + 2700) / 650) ** 2)))                # Lagoa Rodrigo de Freitas
    nit = min(1, max(0, (x - 8200) / 600)) * min(1, max(0, (y - 900 - 0.35 * (x - 8200)) / 500))  # Niteroi shore across the bay
    m = max(m, min(1, max(0, (x - 5200) / 500)) * (1 - nit))                                  # open water east of Sugarloaf
    return min(1.0, m)
def height(x, y):
    h = 6 + 4 * noise.noise(Vector((x / 400, y / 400, 0.2)))
    h += 705 * g2(x, y, 0, 0, 520, 420, 0.65)                                     # Corcovado spike
    h += 480 * g2(x, y, -2600, -300, 2600, 1500, 1.0) * (1 + 0.25 * noise.noise(Vector((x / 700, y / 700, 1))))   # Tijuca massif
    h += 330 * g2(x, y, 2150, 250, 420, 330, 0.8)                                 # Dona Marta
    h += 260 * g2(x, y, 1400, -1500, 600, 500, 0.9)
    h += 225 * g2(x, y, 4150, 1000, 260, 220, 0.7)                                # Urca
    h += 396 * g2(x, y, 4650, 1180, 200, 180, 0.55)                               # Sugarloaf
    h += 230 * g2(x, y, 3600, -1500, 500, 380, 0.8)                               # hills behind Botafogo
    h += 420 * g2(x, y, 10500, 5200, 2600, 1800, 1.0) * (1 + 0.3 * noise.noise(Vector((x / 900, y / 900, 3))))   # Niteroi hills
    h += 380 * g2(x, y, 9800, -600, 900, 700, 0.8)
    h += 1700 * g2(x, y, 6000, 42000, 30000, 9000, 1.0) * (0.7 + 0.3 * noise.noise(Vector((x / 4000, y / 4000, 5))))   # Serra dos Orgaos
    m = sea_mask(x, y)
    return h * (1 - m) - 25 * m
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
grid('rio_near', -1500, 7500, -3800, 4500, 300, 280, M_LAND)
grid('rio_far', -40000, 50000, -40000, 60000, 180, 200, M_LAND, 6, (-1480, 7480, -3780, 4480))
bm = bmesh.new(); boxc(bm, -60000, -60000, 70000, 80000, -0.6, 0.0); new_obj('sea', bm, M_SEA)

# ---------------------------------------------------------------- the statue and its platform
TOP = height(0, 0)
bm = bmesh.new()
boxc(bm, -10, -15, 10, 15, TOP - 6, TOP)                       # summit platform
boxc(bm, -9, -9, 9, 9, TOP, TOP + 1.5); boxc(bm, -6, -6, 6, 6, TOP + 1.5, TOP + 3)
boxc(bm, -4.5, -4.5, 4.5, 4.5, TOP + 3, TOP + 9.0)              # pedestal with the chapel
boxc(bm, -4.9, -4.9, 4.9, 4.9, TOP + 9.0, TOP + 9.5)            # cornice
boxc(bm, -2.1, -2.7, 2.1, 2.7, TOP + 9.5, TOP + 10.1)           # plinth under the feet
for k in range(-3, 4):                                           # art deco pilasters on the four faces
    q = k * 1.25
    boxc(bm, 4.5, q - 0.22, 4.62, q + 0.22, TOP + 3, TOP + 9.0); boxc(bm, -4.62, q - 0.22, -4.5, q + 0.22, TOP + 3, TOP + 9.0)
    boxc(bm, q - 0.22, 4.5, q + 0.22, 4.62, TOP + 3, TOP + 9.0); boxc(bm, q - 0.22, -4.62, q + 0.22, -4.5, TOP + 3, TOP + 9.0)
new_obj('platform_and_pedestal', bm, M_CONC)
bm = bmesh.new(); boxc(bm, 4.45, -1.0, 4.56, 1.0, TOP + 3, TOP + 5.8); new_obj('chapel_door', bm, mat('door', (0.03, 0.025, 0.02), 0.8))
bm = bmesh.new(); boxc(bm, -9, -14, 9, 14, TOP - 70, TOP - 5.5); new_obj('summit_rock', bm, M_LAND)
bm = bmesh.new()
for x0, y0, x1, y1 in [(-10, -15, 10, -14.7), (-10, 14.7, 10, 15), (-10, -15, -9.7, 15), (9.7, -15, 10, 15)]:
    boxc(bm, x0, y0, x1, y1, TOP, TOP + 1.1)
new_obj('railing', bm, M_RAIL)

# the statue: 30 m figure facing east (+X), arms spanning 28 m north-south, smooth surfaces via subdivision
def soap_mat():
    m = bpy.data.materials.new('soapstone'); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N['Principled BSDF']
    tc = N.new('ShaderNodeTexCoord'); vo = N.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 9.0
    Lk(tc.outputs['Object'], vo.inputs['Vector'])
    ramp = N.new('ShaderNodeValToRGB'); e = ramp.color_ramp.elements
    e[0].color = (0.46, 0.48, 0.43, 1); e[1].color = (0.64, 0.65, 0.59, 1)
    Lk(vo.outputs['Color'], ramp.inputs['Fac'])
    Lk(ramp.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.55
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.08; bp.inputs['Distance'].default_value = 0.02
    Lk(vo.outputs['Distance'], bp.inputs['Height']); Lk(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_SOAP = soap_mat()
def lerp_tab(tab, z):
    for (z0, v0), (z1, v1) in zip(tab, tab[1:]):
        if z <= z1: return v0 + (v1 - v0) * (z - z0) / (z1 - z0)
    return tab[-1][1]
def loft(bm, rings, cap0=True, cap1=True):
    vs = [[bm.verts.new(p) for p in r] for r in rings]; n = len(rings[0])
    for a, b_ in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n; bm.faces.new((a[i], a[j], b_[j], b_[i]))
    if cap0: bm.faces.new(list(reversed(vs[0])))
    if cap1: bm.faces.new(vs[-1])
def ellipsoid(bm, c, r, tilt=0.0, seg=(20, 12)):
    g = bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=1.0)
    ct, st = math.cos(tilt), math.sin(tilt)
    for v in g['verts']:
        x, y, z = v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]
        x, z = x * ct + z * st, -x * st + z * ct          # lean forward
        v.co = Vector((c[0] + x, c[1] + y, c[2] + z))
ZB = TOP + 10.1
bm = bmesh.new()
# robe and body: elliptical rings with folds, flared hem, belt, broad chest and shoulders
WT = [(0, 2.35), (1, 2.2), (3, 1.95), (6, 1.76), (9, 1.7), (12, 1.72), (13, 1.8), (16, 2.05), (19, 2.4), (21, 2.75), (22, 2.85), (22.6, 2.2), (23.0, 1.0)]
DT = [(0, 1.6), (3, 1.38), (6, 1.22), (9, 1.16), (12, 1.2), (16, 1.36), (19, 1.46), (21, 1.36), (22, 1.15), (22.6, 0.9), (23.0, 0.65)]
rings = []
NS = 56
for k in range(47):
    z = min(23.0, k * 0.5)
    W, D = lerp_tab(WT, z), lerp_tab(DT, z)
    amp = max(0.03, 0.17 * (1 - z / 14.0)) if z < 21.5 else 0.0
    belt = 0.07 if 12.5 < z < 13.3 else 0.0
    ring = []
    for i in range(NS):
        a = 2 * math.pi * i / NS
        ca, sa = math.cos(a), math.sin(a)
        cr = 1 - abs(math.sin(4.5 * a + 0.3 + 0.02 * z))           # sharp creases between soft folds
        fold = amp * (0.6 * math.sin(7 * a + 0.4) + 0.5 * math.sin(13 * a + z * 0.15) - 0.8 * cr ** 3) * (1.3 if ca > 0 else 1.0)
        tunic = -0.07 if (ca > 0.93 and z < 19.5) else 0.0          # the mantle opens in front over the tunic
        rr = 1 + fold + belt + tunic
        ring.append((D * ca * rr, W * sa * rr, ZB + z))
    rings.append(ring)
loft(bm, rings)
# arms with the hanging sleeves, nearly level, then wrists
SEC = [(1.6, 22.6, 17.6, 1.2), (4.0, 22.55, 18.8, 1.1), (6.5, 22.45, 19.85, 1.0), (8.8, 22.35, 20.55, 0.9),
       (10.8, 22.3, 20.95, 0.82), (11.0, 22.1, 21.35, 0.46), (12.0, 22.0, 21.45, 0.41)]
for s in (1, -1):
    rings = []
    for y, top, bot, dx in SEC:
        zc, dz = (top + bot) / 2, (top - bot) / 2
        ring = []
        for i in range(24):
            a = 2 * math.pi * i / 24
            ca, sa = math.cos(a), math.sin(a)
            taper = 1 - 0.45 * max(0.0, -sa)                  # fabric narrows toward its hanging edge
            rip = 1 + 0.07 * math.sin(5 * a + 0.8 * y) * (1 - y / 13)
            ring.append((dx * ca * taper * rip, s * y, ZB + zc + dz * sa * rip))
        rings.append(ring)
    if s < 0: rings = [list(reversed(r)) for r in rings]
    loft(bm, rings)
    # open hands, palms facing forward, thumbs up
    ellipsoid(bm, (0.05, s * 12.55, ZB + 21.7), (0.17, 0.5, 0.42), seg=(14, 8))
    for kf in range(4):
        ellipsoid(bm, (0.05, s * 13.3, ZB + 21.98 - kf * 0.19), (0.09, 0.42, 0.085), seg=(10, 6))
    ellipsoid(bm, (0.12, s * 12.3, ZB + 22.25), (0.1, 0.11, 0.32), seg=(10, 6))
# neck, head bowed slightly forward, hair to the shoulders, beard
loft(bm, [[(0.58 * math.cos(2 * math.pi * i / 16), 0.55 * math.sin(2 * math.pi * i / 16), ZB + z) for i in range(16)] for z in (22.7, 23.3, 23.7)])
ellipsoid(bm, (0.15, 0.0, ZB + 24.55), (0.9, 0.8, 1.18), tilt=math.radians(10))
ellipsoid(bm, (-0.38, 0.0, ZB + 24.15), (0.8, 0.84, 1.35), tilt=math.radians(6))
ellipsoid(bm, (0.5, 0.0, ZB + 23.95), (0.42, 0.64, 0.62), tilt=math.radians(18), seg=(14, 8))
ellipsoid(bm, (1.02, 0.0, ZB + 24.45), (0.14, 0.11, 0.3), tilt=math.radians(15), seg=(8, 6))
# the sacred heart on the chest
ellipsoid(bm, (1.42, 0.55, ZB + 18.6), (0.12, 0.28, 0.26), seg=(10, 6))
# locks of hair framing the face, brow, feet under the hem, the belt cord with its hanging ends
for s_ in (1, -1):
    ellipsoid(bm, (0.12, s_ * 0.7, ZB + 23.85), (0.34, 0.24, 0.95), tilt=math.radians(8), seg=(12, 8))
    ellipsoid(bm, (1.62, s_ * 0.5, ZB + 0.22), (0.42, 0.27, 0.22), seg=(12, 6))
ellipsoid(bm, (0.86, 0.0, ZB + 24.9), (0.16, 0.56, 0.12), tilt=math.radians(12), seg=(12, 6))
cord = []
for i in range(48):
    a_ = 2 * math.pi * i / 48
    W_, D_ = lerp_tab(WT, 12.9) + 0.1, lerp_tab(DT, 12.9) + 0.1
    cx_, cy_ = D_ * math.cos(a_), W_ * math.sin(a_)
    cord.append([(cx_ * (1 + 0.09 * math.cos(b) / D_ * D_ / max(D_, 1)) + 0.09 * math.cos(b) * math.cos(a_), cy_ + 0.09 * math.cos(b) * math.sin(a_), ZB + 12.9 + 0.09 * math.sin(b)) for b in [2 * math.pi * j / 8 for j in range(8)]])
cv = [[bm.verts.new(p_) for p_ in r] for r in cord]
for i in range(48):
    A_, B_ = cv[i], cv[(i + 1) % 48]
    for j in range(8): bm.faces.new((A_[j], A_[(j + 1) % 8], B_[(j + 1) % 8], B_[j]))
for s_ in (1, -1):
    y_ = s_ * 0.3; x_ = lerp_tab(DT, 12.9) + 0.12
    loft(bm, [[(x_ + 0.07 * math.cos(2 * math.pi * j / 8), y_ + 0.07 * math.sin(2 * math.pi * j / 8), ZB + z_) for j in range(8)] for z_ in (12.9, 11.0, 9.4)])
    ellipsoid(bm, (x_, y_, ZB + 9.3), (0.12, 0.12, 0.22), seg=(8, 6))
for f in bm.faces: f.smooth = True
st = new_obj('statue', bm, M_SOAP)
sub = st.modifiers.new('smooth', 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
# the mantle over the robe: hangs from the shoulders down the back and sides, open over the tunic in front
bm = bmesh.new(); mrings = []
NA = 60
for k in range(31):
    t = k / 30
    ring = []
    for i in range(NA + 1):
        a_ = math.radians(38) + (math.radians(284)) * i / NA           # from the front-left edge round the back to the front-right edge
        ca, sa = math.cos(a_), math.sin(a_)
        hem = 4.2 + 3.2 * max(0.0, ca) ** 0.7                          # lower at the back, rising toward the open front
        z = 21.7 - t * (21.7 - hem)
        W_, D_ = lerp_tab(WT, z), lerp_tab(DT, z)
        drape = 0.05 + 0.16 * t * (0.5 + 0.5 * math.sin(6 * a_ + 1.3)) ** 2
        r_ = 1.05 + drape
        ring.append((D_ * ca * r_ + 0.08 * ca, W_ * sa * r_ + 0.08 * sa, ZB + z))
    mrings.append(ring)
mv = [[bm.verts.new(p_) for p_ in r] for r in mrings]
for A_, B_ in zip(mv, mv[1:]):
    for i in range(NA): bm.faces.new((A_[i], A_[i + 1], B_[i + 1], B_[i]))
for f in bm.faces: f.smooth = True
mo = new_obj('mantle', bm, M_SOAP)
sol = mo.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = 0.14; sol.offset = 1.0
sub2 = mo.modifiers.new('smooth', 'SUBSURF'); sub2.levels = 1; sub2.render_levels = 2
zs = ZB + 21.0

# ---------------------------------------------------------------- the city along the cove and the favelas on the slopes
bmc = bmesh.new(); sl = bmc.faces.layers.float.new('seed')
n = 0
while n < 9000:
    x, y = random.uniform(-500, 8500), random.uniform(-5200, 5200)
    h = height(x, y)
    if h < 3.5 or h > 18: continue
    near_coast = sea_mask(x + 120, y) > 0.2 or sea_mask(x, y + 120) > 0.2 or sea_mask(x, y - 120) > 0.2
    tall = random.random() < (0.55 if near_coast else 0.25)
    w, d = random.uniform(12, 24), random.uniform(12, 24); hh = random.uniform(25, 60) if tall else random.uniform(8, 22)
    s = random.random()
    for f in boxc(bmc, x, y, x + w, y + d, h - 2, h + hh): f[sl] = s
    n += 1
new_obj('city', bmc, M_CITY)
bmf = bmesh.new(); sl = bmf.faces.layers.float.new('seed')
favelas = [(1900, 450), (2450, 0), (1100, -1300), (3500, -1250), (-600, 1400), (900, 1600), (4200, -900), (1600, 900)]
for cx, cy in favelas:
    for _ in range(700):
        x, y = cx + random.gauss(0, 140), cy + random.gauss(0, 110)
        h = height(x, y)
        if h < 25 or h > 260 or sea_mask(x, y) > 0: continue
        w, d = random.uniform(4, 7), random.uniform(4, 7); hh = random.uniform(3, 9); s = random.random()
        for f in boxc(bmf, x, y, x + w, y + d, h - 3, h + hh): f[sl] = s
new_obj('favelas', bmf, M_FAVELA)

# ---------------------------------------------------------------- forest canopy on the slopes and boats in the cove
def canopy(name, color, r):
    bm = bmesh.new(); g = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    for v in g['verts']: v.co = v.co * random.uniform(0.8, 1.2); v.co.z = v.co.z * 0.7 + r * 0.5
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat(name, color, 0.85))
    for p in me.polygons: p.use_smooth = True
    return me
CAN = [canopy(f'canopy_{i}', c, r) for i, (c, r) in enumerate([((0.05, 0.16, 0.04), 7), ((0.08, 0.2, 0.05), 9), ((0.04, 0.12, 0.03), 6), ((0.12, 0.24, 0.06), 8)])]
veg = bpy.data.collections.new('forest'); col.children.link(veg)
k = 0
while k < 9000:
    x, y = random.uniform(-1400, 2600), random.uniform(-2500, 2200)
    h = height(x, y)
    if h < 40 or sea_mask(x, y) > 0 or abs(x) < 30 and abs(y) < 35: continue
    if h > TOP - 40 and math.hypot(x, y) < 120: continue
    ob = bpy.data.objects.new('tree', random.choice(CAN)); veg.objects.link(ob)
    ob.location = (x, y, h - 2); s = random.uniform(0.7, 1.4); ob.scale = (s, s, s)
    k += 1
bm = bmesh.new()
for _ in range(160):
    x, y = 3150 + random.gauss(0, 230), 950 + random.gauss(0, 170)
    if sea_mask(x, y) < 0.6: continue
    a = random.uniform(0, 6.3); L = random.uniform(8, 16)
    boxc(bm, x, y, x + L * 0.3 + 2, y + L * 0.3 + 2, -0.3, 1.2)
new_obj('boats', bm, M_BOAT)

# ---------------------------------------------------------------- sky, sun, haze
world = bpy.data.worlds.new('rio_day'); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes; wl = world.node_tree.links; bg = wn['Background']
sky = wn.new('ShaderNodeTexGradient'); tc = wn.new('ShaderNodeTexCoord'); mp = wn.new('ShaderNodeMapping'); ramp = wn.new('ShaderNodeValToRGB')
mp.inputs['Rotation'].default_value = (0, math.radians(-90), 0)
sepz = wn.new('ShaderNodeSeparateXYZ'); wl.new(tc.outputs['Generated'], sepz.inputs[0]); wl.new(sepz.outputs['Z'], ramp.inputs['Fac']); wl.new(ramp.outputs['Color'], bg.inputs['Color'])
e = ramp.color_ramp.elements
e[0].position = 0.0; e[0].color = (0.72, 0.84, 0.95, 1); e[1].position = 0.3; e[1].color = (0.03, 0.22, 0.72, 1)
e.new(0.06).color = (0.42, 0.64, 0.92, 1)
bg.inputs['Strength'].default_value = 0.85
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 5.5; sun.color = (1.0, 0.95, 0.88); sun.angle = math.radians(1)
so = bpy.data.objects.new('sun', sun); col.objects.link(so)
so.rotation_euler = Vector((0.35, -0.6, -0.72)).normalized().to_track_quat('-Z', 'Y').to_euler()
HAZE_D = float(arg('--haze', '24000'))
def add_haze(m):
    nt = m.node_tree; N = nt.nodes; out = N.get('Material Output')
    if not out or not out.inputs['Surface'].links: return
    src = out.inputs['Surface'].links[0].from_socket
    lp = N.new('ShaderNodeLightPath')
    e1 = N.new('ShaderNodeMath'); e1.operation = 'DIVIDE'; nt.links.new(lp.outputs['Ray Length'], e1.inputs[0]); e1.inputs[1].default_value = -HAZE_D
    e2 = N.new('ShaderNodeMath'); e2.operation = 'EXPONENT'; nt.links.new(e1.outputs[0], e2.inputs[0])
    e3 = N.new('ShaderNodeMath'); e3.operation = 'SUBTRACT'; e3.inputs[0].default_value = 1.0; nt.links.new(e2.outputs[0], e3.inputs[1])
    e4 = N.new('ShaderNodeMath'); e4.operation = 'MULTIPLY'; nt.links.new(e3.outputs[0], e4.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], e4.inputs[1])
    e5 = N.new('ShaderNodeMath'); e5.operation = 'MULTIPLY'; nt.links.new(e4.outputs[0], e5.inputs[0]); e5.inputs[1].default_value = 0.5
    em = N.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.62, 0.74, 0.9, 1); em.inputs['Strength'].default_value = 0.9
    mx = N.new('ShaderNodeMixShader'); nt.links.new(e5.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
for m in bpy.data.materials: add_haze(m)

# ---------------------------------------------------------------- camera: near the statue, pull back to the view over Sugarloaf, short orbit
cam_data = bpy.data.cameras.new('cam'); cam_data.clip_end = 150000
cam = bpy.data.objects.new('camera', cam_data); col.objects.link(cam); scn.camera = cam
target = bpy.data.objects.new('cam_target', None); col.objects.link(target)
tr = cam.constraints.new('TRACK_TO'); tr.target = target; tr.track_axis = 'TRACK_NEGATIVE_Z'; tr.up_axis = 'UP_Y'
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
def ss(v): v = min(1, max(0, v)); return v * v * (3 - 2 * v)
ZH = zs
for fr in range(1, FRAMES + 1):
    u = ss((fr - 1) / (FRAMES - 1))
    rad = 26 + (210 - 26) * u ** 1.3
    ang = math.radians(25) + math.radians(150) * ss((fr - 1) / 120) + math.radians(20) * ss((fr - 120) / (FRAMES - 120)) ** 1.3
    cl = Vector((rad * math.cos(ang), rad * math.sin(ang), ZH + 2 + 40 * u ** 1.2))
    tl = Vector((0, 0, ZH - 2)).lerp(Vector((3200, 300, 120)), ss((fr - 40) / (FRAMES - 40)) ** 1.1 * 0.55)
    cam.location = cl; target.location = tl; cam_data.lens = 26 + 10 * u
    cam.keyframe_insert('location', frame=fr); target.keyframe_insert('location', frame=fr); cam_data.keyframe_insert('lens', frame=fr)
scn.frame_start, scn.frame_end = 1, FRAMES; scn.render.fps = 24

r = scn.render
r.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True; scn.cycles.max_bounces = 4
r.resolution_x, r.resolution_y = RW, RH; r.resolution_percentage = 100
scn.view_settings.view_transform = 'AgX'; scn.view_settings.exposure = float(arg('--exposure', '-1.4'))
r.image_settings.file_format = 'PNG'
r.use_overwrite = False
if '--save' in args: bpy.ops.wm.save_as_mainfile(filepath=arg('--save', ''))
if '--still' in args:
    for fr in arg('--still', '1').split(','):
        scn.frame_set(int(fr)); r.filepath = os.path.join(OUT, f'still_{int(fr):04d}.png'); bpy.ops.render.render(write_still=True)
if '--anim' in args:
    r.filepath = os.path.join(OUT, 'frames', 'f_'); bpy.ops.render.render(animation=True)
print('BUILD_DONE', len(veg.objects), 'trees')
