"""3D tools for the reels, built from rounded shapes in Blender (pip install bpy, Python 3.13): shapes, hair, face, hands, legs, stage and camera. No characters are kept here."""
import math

import bpy
import bmesh
from mathutils import Vector

M = {}


def mat(name, rgb, rough=.55, sss=0.0, metal=0.0, emit=0.0):
    if name not in M:
        m = bpy.data.materials.new(name); m.use_nodes = True; b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        lin = [((c / 255) / 12.92 if c / 255 <= .04045 else ((c / 255 + .055) / 1.055) ** 2.4) for c in rgb]
        b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
        if sss:
            b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (.12, .05, .03)
        if emit:
            b.inputs["Emission Color"].default_value = (*lin, 1); b.inputs["Emission Strength"].default_value = emit
        M[name] = m
    return M[name]


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(o); o.location = loc; o.parent = parent; return o


def _obj(name, verts, faces, m, parent, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.parent = parent; return o


def blob(name, loc, size, m, parent, e1=1.0, e2=1.0, rot=(0, 0, 0), taper=0.0, n=40):
    """Superellipsoid: e = 1 is a ball, smaller is a rounded box. taper narrows it towards the top."""
    f = lambda c, e: math.copysign(abs(c) ** e, c); vs, fs, k = [], [], n
    for i in range(k + 1):
        u = -math.pi / 2 + math.pi * i / k
        for j in range(2 * k):
            v = math.pi * j / k; z = f(math.sin(u), e1); r = f(math.cos(u), e1); t = 1 - taper * (z + 1) / 2
            vs.append((size[0] * r * f(math.cos(v), e2) * t, size[1] * r * f(math.sin(v), e2) * t, size[2] * z))
    for i in range(k):
        for j in range(2 * k):
            a = i * 2 * k + j; b = i * 2 * k + (j + 1) % (2 * k); fs.append((a, b, b + 2 * k, a + 2 * k))
    o = _obj(name, vs, fs, m, parent); o.location = loc; o.rotation_euler = rot; return o


def shell(name, size, m, parent, fn, e=.92, taper=0.0, n=210):
    """Copy of a head surface pushed out by fn(phi, z); phi = 0 at the nose, pi at the back. Below zero it hides under the skin, so the edge is sharp."""
    f = lambda c, q: math.copysign(abs(c) ** q, c); vs, fs = [], []
    for i in range(n + 1):
        u = -math.pi / 2 + math.pi * i / n
        for j in range(2 * n):
            v = math.pi * j / n; z = f(math.sin(u), e); r = f(math.cos(u), e); t = 1 - taper * (z + 1) / 2; x, y, zz = size[0] * r * f(math.cos(v), e) * t, size[1] * r * f(math.sin(v), e) * t, size[2] * z
            d = fn(abs(math.atan2(x, -y)), zz, x); q = Vector((x / size[0] ** 2, y / size[1] ** 2, zz / size[2] ** 2)).normalized() * d; vs.append((x + q.x, y + q.y, zz + q.z))
    for i in range(n):
        for j in range(2 * n):
            a = i * 2 * n + j; b = i * 2 * n + (j + 1) % (2 * n); fs.append((a, b, b + 2 * n, a + 2 * n))
    return _obj(name, vs, fs, m, parent)


def lerp(p, xs, ys):
    for i in range(1, len(xs)):
        if p <= xs[i]:
            t = max(0, (p - xs[i - 1]) / (xs[i] - xs[i - 1])); t = t * t * (3 - 2 * t); return ys[i - 1] + (ys[i] - ys[i - 1]) * t
    return ys[-1]


def tube(name, pts, r, m, parent, cyclic=False, radii=None):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 6; cu.use_fill_caps = True; cu.resolution_u = 16
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1); sp.use_cyclic_u = cyclic
    for i, (b, p) in enumerate(zip(sp.bezier_points, pts)):
        b.co = p; b.handle_left_type = b.handle_right_type = "AUTO"; b.radius = radii[i] if radii else 1
    cu.materials.append(m); o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o); o.parent = parent
    if not cyclic:
        for p, q in ((pts[0], radii[0] if radii else 1), (pts[-1], radii[-1] if radii else 1)):
            blob(name + "_cap", p, (r * q,) * 3, m, parent, n=12)
    return o


def melt(name, balls, m, parent, voxel=.035, smooth=8):
    """Many balls melted into one soft mass (hair, beard)."""
    bm = bmesh.new()
    for (x, y, z), s, rot in balls:
        t = bmesh.new(); bmesh.ops.create_icosphere(t, subdivisions=3, radius=1); s = s if isinstance(s, tuple) else (s,) * 3
        from mathutils import Euler, Matrix
        t.transform(Matrix.Translation((x, y, z)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))); me = bpy.data.meshes.new("t"); t.to_mesh(me); bm.from_mesh(me); t.free(); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.parent = parent
    q = o.modifiers.new("r", "REMESH"); q.mode = "VOXEL"; q.voxel_size = voxel; q.use_smooth_shade = True; w = o.modifiers.new("s", "SMOOTH"); w.factor = .5; w.iterations = smooth; return o


def hand(name, loc, skin, parent, side, open_=True):
    h = empty(name, loc, parent); blob(name + "_palm", (0, 0, .07), (.105, .06, .11), skin, h, .8, .8)
    if open_:
        for i, (a, l) in enumerate(((-.34, .13), (-.10, .16), (.14, .15), (.38, .12))):
            x = math.sin(a) * .14; tube(f"{name}_f{i}", [(x, 0, .13), (x + math.sin(a) * l * .6, -.012, .15 + l * .55), (x + math.sin(a) * l, -.02, .15 + l)], .036, skin, h)
        tube(name + "_thumb", [(-side * .08, -.01, .04), (-side * .15, -.02, .10), (-side * .18, -.03, .17)], .038, skin, h)
    return h


def face(head, skin, skin2, hair, look=(0, 0), mouth="smile", brow=0.0, eye=.155, thick=1.0, flat=0.0):
    """Eyes, brows, nose, ears and mouth on the front (-y) of a head of radius ~0.78."""
    white, iris, black, hi = mat("eyewhite", (250, 248, 244), .18), mat("iris", (74, 44, 28), .2), mat("pupil", (14, 10, 10), .1), mat("shine", (255, 255, 255), .1, emit=1.5)
    for s in (-1, 1):
        e = empty(f"eye_{'l' if s < 0 else 'r'}", (s * .265, -.665, .03), head); blob("white", (0, 0, 0), (eye, .085, eye * 1.12), white, e)
        lx, lz = look; blob("iris", (lx * .06, -.056, lz * .06), (eye * .60, .042, eye * .62), iris, e); blob("pupil", (lx * .062, -.072, lz * .062), (eye * .40, .036, eye * .42), black, e); blob("shine", (lx * .06 + .035, -.108, lz * .06 + .045), (.022, .01, .024), hi, e, n=10)
        b = brow * s; tube(f"brow_{s}", [(s * .13, -.755, .285 + brow * .07), (s * .27, -.735, .33 + abs(brow) * .02 - flat * .03), (s * .41, -.655, .275 - brow * .06 + flat * .015)], .032 * thick, hair, head, radii=[.8, 1.1, .6])
        blob("ear", (s * .80, .02, -.02), (.10, .13, .17), skin, head); blob("ear2", (s * .845, -.03, -.02), (.05, .075, .10), skin2, head)
    blob("nose", (0, -.795, -.13), (.075, .07, .065), skin2, head)
    dark, tooth, tongue = mat("mouth", (92, 20, 24), .5), mat("tooth", (252, 250, 244), .3), mat("tongue", (222, 96, 96), .5); mo = empty("mouth", (0, -.715, -.35), head)
    if mouth == "smile":
        blob("m", (0, 0, 0), (.175, .06, .105), dark, mo, .8, 1); blob("t", (0, -.03, .058), (.13, .045, .034), tooth, mo, .5, .8); blob("g", (0, -.028, -.055), (.095, .045, .04), tongue, mo)
    else:
        blob("m", (0, 0, 0), (.095, .07, .115), dark, mo); blob("g", (0, -.03, -.06), (.06, .045, .035), tongue, mo)
    return mo


def legs(body, m, shoe, sole, dot, z=.0):
    for s in (-1, 1):
        tube(f"leg_{s}", [(s * .24, .02, -.02), (s * .25, 0, -.38), (s * .25, .01, -.72)], .175, m, body, radii=[1.05, 1, .92])
        blob("shoe", (s * .26, -.075, -.875), (.185, .28, .125), shoe, body, .7, .75); blob("sole", (s * .26, -.085, -.965), (.20, .30, .05), sole, body, .4, .7)
        blob("toe", (s * .26, -.345, -.94), (.075, .035, .022), dot, body)


def stage(w=540, h=960, samples=24):
    """Warm studio, soft light, portrait camera."""
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4; sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100; sc.view_settings.view_transform = "Standard"; sc.render.use_persistent_data = True
    wd = sc.world or bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (1, .93, .80, 1); bg.inputs[1].default_value = .50
    c = mat("room", (240, 220, 180), .9); r = 3.0; pr = [(-9, 0)] + [(6 - r + r * math.sin(a), r - r * math.cos(a)) for a in [i * math.pi / 2 / 16 for i in range(17)]] + [(6, 14)]
    _obj("room", [(x, y, z) for y, z in pr for x in (-16, 16)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pr) - 1)], c, None)
    for n, loc, e, s, col in (("key", (-4, -6, 7.5), 430, 5, (1, .95, .86)), ("fill", (5, -6, 4), 130, 5, (1, .9, .78)), ("rim", (3.5, 4.2, 6), 260, 3, (1, .97, .9))):
        l = bpy.data.lights.new(n, "AREA"); l.energy = e; l.size = s; l.color = col; o = bpy.data.objects.new(n, l); bpy.context.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector((0, 0, 1.6)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.cameras.new("cam"); cam.lens = 58; o = bpy.data.objects.new("cam", cam); bpy.context.collection.objects.link(o); sc.camera = o; return o


def aim(cam, loc, to):
    cam.location = loc; cam.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True); M.clear()
