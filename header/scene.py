"""The cell: floor, round plank wall, the chair, one lamp, and the rising camera.

Renders multilayer EXR frames (light, position, object index, normal, depth); the floor's
look is added later by post.py. args: out_dir fps t0 t1 width samples [step]
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layers as Lr  # noqa: E402

out, fps, t0, t1, width, samples = sys.argv[1:7]
fps, t0, t1, width, samples = int(fps), float(t0), float(t1), int(width), int(samples)
step = int(os.environ.get('STEP', 1))
rng = np.random.default_rng(3)

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
COL = S.collection


def material(name, col, rough=0.7, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def mesh(name, verts, faces, mat, index, bevel=0.0, loc=(0, 0, 0), rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    COL.objects.link(o)
    o.location, o.rotation_euler, o.pass_index = loc, rot, index
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width, b.segments, b.limit_method = bevel, 2, 'ANGLE'
    return o


def box(name, c, size, mat, index, bevel=0.006, rot=(0, 0, 0)):
    """Box with its centre at c."""
    hx, hy, hz = (s / 2 for s in size)
    v = [(sx * hx, sy * hy, sz * hz) for sz in (-1, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh(name, v, f, mat, index, bevel, c, rot)


# Floor: plain white, the texture comes later. Index 1.
floor_m = material('floor', (0.8, 0.8, 0.8), 0.9)
R = Lr.L
mesh('floor', [(-R, -R, 0), (R, -R, 0), (R, R, 0), (-R, R, 0)], [(0, 1, 2, 3)], floor_m, 1)

# Wall: a ring of tall, uneven planks with two iron bands, as in a round cell. Index 2.
WR = 6.3
for k in range(84):
    a = 2 * math.pi * k / 84
    shade = rng.uniform(0.10, 0.30)
    m = material(f'plank{k}', (shade, shade * 0.92, shade * 0.85), 0.8)
    w = 2 * math.pi * WR / 84 * 0.94
    h = 7.5 + rng.uniform(-0.2, 0.2)
    box(f'plank{k}', (WR * math.cos(a), WR * math.sin(a), h / 2), (0.12, w, h), m, 2,
        0.01, (0, rng.normal(0, 0.006), a))
iron = material('iron', (0.06, 0.06, 0.06), 0.5, 0.6)
for z in (0.9, 4.6):
    n = 96
    v = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z + dz)
         for dz in (0, 0.14) for r in (WR - 0.075,) for i in range(n)]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mesh('band', v, f, iron, 2)

# The chair: heavy wood, straps on the arms and legs. Back towards +y. Each part gets its own
# index (3 and up) so the print pass can outline it.
_part = [3]


def part():
    _part[0] += 1
    return _part[0]


def wood_mat(name, shade):
    """Wood with a visible grain, so the screentone picks up streaks."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes['Principled BSDF']
    wave = t.nodes.new('ShaderNodeTexWave')
    wave.wave_type, wave.bands_direction = 'BANDS', 'Y'
    wave.inputs['Scale'].default_value = 9
    wave.inputs['Distortion'].default_value = 7
    wave.inputs['Detail'].default_value = 3
    ramp = t.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (shade * 0.55, shade * 0.4, shade * 0.25, 1)
    ramp.color_ramp.elements[1].color = (shade, shade * 0.72, shade * 0.45, 1)
    t.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    t.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.6
    return m


woods = [wood_mat(f'wood{k}', rng.uniform(0.26, 0.36)) for k in range(5)]
wood = lambda: woods[rng.integers(len(woods))]
leather = material('leather', (0.03, 0.026, 0.024), 0.4)
steel = material('steel', (0.6, 0.6, 0.6), 0.3, 1.0)
cx, cy = Lr.CHAIR
W_, D_, SEAT = 0.54, 0.50, 0.47
for sx in (-1, 1):
    for sy in (-1, 1):
        h = 1.10 if sy > 0 else SEAT
        lx, ly = cx + sx * (W_ / 2 - 0.035), cy + sy * (D_ / 2 - 0.035)
        box('leg', (lx, ly, h / 2), (0.07, 0.07, h), wood(), part())
        box('plate', (lx, ly, 0.005), (0.14, 0.14, 0.01), steel, part())
# Four seat boards with gaps between them.
for k in range(4):
    bw = (D_ - 0.03) / 4
    box('board', (cx, cy - D_ / 2 + 0.015 + bw * (k + 0.5), SEAT + rng.uniform(-0.004, 0.004)),
        (W_ - 0.02, bw - (0.003 if Lr.ORBIT else 0.012), 0.045), wood(), part(), 0.004,
        (rng.normal(0, 0.003 if Lr.ORBIT else 0.01), 0, 0))
box('rail', (cx, cy + D_ / 2 - 0.035, 1.07), (W_ + 0.08, 0.09, 0.09), wood(), part(), 0.01)
box('rail2', (cx, cy + D_ / 2 - 0.035, 0.72), (W_ - 0.07, 0.06, 0.06), wood(), part())
for k in (-1, 0, 1):
    box('slat', (cx + k * 0.13, cy + D_ / 2 - 0.035, 0.885), (0.055, 0.04, 0.28), wood(), part())
for sx in (-1, 1):
    ax = cx + sx * (W_ / 2 + 0.015)
    box('arm', (ax, cy - 0.015, 0.70), (0.09, D_ + 0.05, 0.05), wood(), part(), 0.008)
    box('post', (ax, cy - D_ / 2 + 0.04, 0.585), (0.055, 0.055, 0.23), wood(), part())
    # A strap and buckle around each arm and each front leg.
    box('strap', (ax, cy - 0.03, 0.70), (0.115, 0.07, 0.07), leather, part(), 0.004)
    box('buckle', (ax, cy - 0.03, 0.74), (0.07, 0.05, 0.014), steel, part(), 0.002)
    box('strap', (cx + sx * (W_ / 2 - 0.035), cy - D_ / 2 + 0.035, 0.17), (0.095, 0.095, 0.05),
        leather, part(), 0.004)
box('strap', (cx, cy + D_ / 2 - 0.035, 0.885), (W_ - 0.03, 0.065, 0.065), leather, part(), 0.004)
box('buckle', (cx - 0.12, cy + D_ / 2 - 0.08, 0.885), (0.06, 0.012, 0.05), steel, part(), 0.002)
# Loose strap ends hang off the arms.
for sx in (-1, 1):
    box('end', (cx + sx * (W_ / 2 + 0.075), cy + 0.03, 0.56), (0.012, 0.055, 0.28), leather, part(),
        0.002, (0, sx * 0.25, 0))

# One lamp high above, aimed between the chair and the writing, and faint bounce.
lamp = bpy.data.lights.new('lamp', 'SPOT')
lamp.energy, lamp.spot_size, lamp.spot_blend, lamp.shadow_soft_size = 9000, math.radians(78), 0.65, 0.12
lo = bpy.data.objects.new('lamp', lamp)
COL.objects.link(lo)
lo.location = (cx - 1.1, cy + 0.9, 9.5)
lo.rotation_euler = (Vector((cx - 1.0, cy + 0.2, 0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
w = bpy.data.worlds.new('w')
S.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = 0.025

# Camera: from just above the chair, tilted, wide; up to the final framing, straight down.
cd = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cd)
COL.objects.link(cam)
S.camera = cam
cd.sensor_fit = 'HORIZONTAL'
H_END = 6.2
FOV_END = 2 * math.atan(Lr.FW / 2 / H_END)
T_CAM0, T_CAM1 = 0.3, Lr.T_NUM[-1] + 0.05


def ease(a):
    a = min(1.0, max(0.0, a))
    return a * a * a * (a * (a * 6 - 15) + 10)


def pose(T):
    k = ease((T - T_CAM0) / (T_CAM1 - T_CAM0))
    lerp = lambda a, b: a + (b - a) * k
    # A slow drift while the count is slow, so the opening shot breathes.
    drift = 0.05 * math.sin(T * 0.9) * (1 - k)
    cam.location = (lerp(cx + 0.05, Lr.CX) + drift, lerp(cy - 0.12, Lr.CY), lerp(2.05, H_END))
    cam.rotation_euler = Euler((0, 0, lerp(0.42, 0.0)))
    cd.angle = lerp(math.radians(92), FOV_END)


if Lr.ORBIT:
    T_CAM1 = Lr.T_CAM1

    def pose(T):
        """Orbit: looking at the chair from an azimuth, the image's up set by an angle."""
        phi, d, h, up, roll, fov = Lr.cam_path(T)
        p = math.radians(phi)
        loc = Vector((cx + d * math.cos(p), cy + d * math.sin(p), h))
        target = Vector((cx, cy, 0.3 if d > 0.02 else 0.0))
        f = (target - loc).normalized()
        if d <= 0.02:
            f = Vector((0, 0, -1))
        u = math.radians(up)
        uh = Vector((math.cos(u), math.sin(u), 0))
        y = (uh - uh.dot(f) * f).normalized()
        z = -f
        x = y.cross(z)
        # Extra roll about the view axis.
        cr, sr = math.cos(roll), math.sin(roll)
        x, y = x * cr + y * sr, -x * sr + y * cr
        from mathutils import Matrix
        cam.matrix_world = Matrix((
            (x.x, y.x, z.x, loc.x), (x.y, y.y, z.y, loc.y), (x.z, y.z, z.z, loc.z), (0, 0, 0, 1)))
        cd.angle = math.radians(fov)


S.render.engine = 'CYCLES'
c = S.cycles
c.samples, c.use_adaptive_sampling, c.use_denoising = samples, True, True
c.max_bounces, c.diffuse_bounces = 3, 2
S.render.threads_mode, S.render.threads = 'FIXED', int(os.environ.get('THREADS', 6))
S.render.resolution_x, S.render.resolution_y = width, round(width / 1.6)
S.render.use_persistent_data = True
S.view_settings.view_transform = 'Standard'
vl = S.view_layers[0]
vl.use_pass_position = vl.use_pass_object_index = vl.use_pass_normal = vl.use_pass_z = True
S.render.image_settings.media_type = 'MULTI_LAYER_IMAGE'
S.render.image_settings.color_depth = '32'
os.makedirs(out, exist_ok=True)
for i in range(round(t0 * fps), round(t1 * fps) + 1, step):
    T = i / fps
    pose(T)
    S.render.filepath = f'{out}/{i:03d}.exr'
    a = time.time()
    bpy.ops.render.render(write_still=True)
    print(f'FRAME {i} {time.time() - a:.1f}s', flush=True)
