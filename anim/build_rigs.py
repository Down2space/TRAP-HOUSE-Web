import math
import re
# Build the game's two rigged scans (Dylan = you, Tim) in Blender, exactly as the game skins them:
# same joint positions, same skin weights, same textures. Game coords (x, y up, z) -> Blender (x, -z, y).
import bpy, json, base64, os, math
from mathutils import Vector, Matrix, Quaternion

D = json.load(open('/home/claude/anim/rigs.json'))
OUT = '/home/claude/anim'
G2B = lambda v: Vector((v[0], -v[2], v[1]))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30

def build(key, names, obj_scale=1.0, obj_loc=(0, 0, 0)):
    d = D[key]
    n = len(d['names'])
    par = d['par']
    # world (armature-space) rest head of each bone, game coords
    head = [None] * n
    def hw(i):
        if head[i] is None:
            p = d['pos'][i]
            head[i] = Vector(p) if par[i] < 0 else hw(par[i]) + Vector(p)
        return head[i]
    for i in range(n): hw(i)
    kids = [[] for _ in range(n)]
    for i, p in enumerate(par):
        if p >= 0: kids[p].append(i)
    arm = bpy.data.armatures.new(key + '_arm'); arm.display_type = 'STICK'
    ob = bpy.data.objects.new(key, arm); sc.collection.objects.link(ob)
    ob.scale = (obj_scale,) * 3; ob.location = G2B(obj_loc)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = []
    for i in range(n):
        b = arm.edit_bones.new(names[i]); eb.append(b)
        b.head = G2B(head[i])
    for i in range(n):
        b = eb[i]
        # tail: towards the child that continues the limb (the one furthest away), or on along the parent's line
        ch = [c for c in kids[i] if (head[c] - head[i]).length > 0.02]
        if ch:
            c = max(ch, key=lambda c: (head[c] - head[i]).length)
            t = head[c]
        else:
            dv = (head[i] - head[par[i]]) if par[i] >= 0 else Vector((0, 0.1, 0))
            if dv.length < 1e-4: dv = Vector((0, 0.05, 0))
            t = head[i] + dv.normalized() * 0.05
        if (t - head[i]).length < 0.01: t = head[i] + Vector((0, 0.03, 0))
        b.tail = G2B(t)
        b.roll = 0
        # limb bones: roll them so their local Z points the way the body faces and X is the joint's hinge, so the knee and
        # elbow IK bends the joint without twisting the whole limb (a twisted shin carries the foot round backwards)
        nm = names[i]
        if re.match(r'^(thigh|shin|foot|up|upper|fore|hand)[LR]$', nm): b.align_roll(Vector((0, 1, 0)) if key == 'dylan' else Vector((0, -1, 0)))
    for i in range(n):
        if par[i] >= 0: eb[i].parent = eb[par[i]]; eb[i].use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    # mesh, weights, texture
    P = d['position']; nv = len(P) // 3
    verts = [G2B(P[3 * i:3 * i + 3]) for i in range(nv)]
    I = d['index'] or list(range(nv))
    faces = [tuple(I[3 * k:3 * k + 3]) for k in range(len(I) // 3)]
    me = bpy.data.meshes.new(key + '_mesh'); me.from_pydata(verts, [], faces); me.update()
    if d['uv']:
        uvl = me.uv_layers.new(name='uv'); U = d['uv']
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index; uvl.data[li].uv = (U[2 * vi], 1 - U[2 * vi + 1])
    mo = bpy.data.objects.new(key + '_body', me); sc.collection.objects.link(mo); mo.parent = ob
    vg = [mo.vertex_groups.new(name=names[i]) for i in range(n)]
    SI, SW = d['skinIndex'], d['skinWeight']
    for v in range(nv):
        for k in range(4):
            w = SW[4 * v + k]
            if w > 0: vg[int(SI[4 * v + k])].add([v], w, 'ADD')
    md = mo.modifiers.new('arm', 'ARMATURE'); md.object = ob
    if d['tex']:
        p = os.path.join(OUT, key + '_tex.jpg'); open(p, 'wb').write(base64.b64decode(d['tex'].split(',')[1]))
        mat = bpy.data.materials.new(key + '_mat'); mat.use_nodes = True
        nt = mat.node_tree; tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(p)
        nt.links.new(tx.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
        nt.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.9
        me.materials.append(mat)
    for poly in me.polygons: poly.use_smooth = True
    return ob

DN = ['hips', 'spine', 'chest', 'neck', 'head', 'clavL', 'clavR', 'upL', 'upR', 'foreL', 'foreR', 'handL', 'handR', 'thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR', 'toeTipL', 'toeTipR',
      'kneeHL', 'kneeHR', 'elbowHL', 'elbowHR']
for R, side in ((0, 'L'), (1, 'R')):
    for f in range(5):
        for s in range(3): DN.append('f%s%d%d' % (side, f, s))
DN += ['spine2', 'upperChest', 'neck2', 'ballL', 'ballR', 'ribs', 'twistL', 'twistR']
assert len(DN) == 63
dy = build('dylan', DN)
tim = build('tim', D['tim']['names'], 1.053, (0, 0, 0.1053))
tim.location.x = 0  # placed per clip later

# helper bones follow their joints (same as the game does)
def follow(ob, bone, src, infl):
    c = ob.pose.bones[bone].constraints.new('COPY_ROTATION'); c.target = ob; c.subtarget = src
    c.owner_space = c.target_space = 'LOCAL'; c.mix_mode = 'REPLACE'; c.influence = infl
for s in 'LR':
    follow(dy, 'kneeH' + s, 'shin' + s, 0.5)
    follow(dy, 'elbowH' + s, 'fore' + s, 0.5)
    follow(dy, 'twist' + s, 'hand' + s, 0.5)

# IK: hands and feet go where their targets are; knees and elbows point at poles
def ik(ob, tip, chain, tgt_name, pole_name, at, pole_at, pole_angle=0.0):
    t = bpy.data.objects.new(tgt_name, None); t.empty_display_type = 'SPHERE'; t.empty_display_size = 0.04; sc.collection.objects.link(t)
    t.location = at
    p = bpy.data.objects.new(pole_name, None); p.empty_display_type = 'CONE'; p.empty_display_size = 0.05; sc.collection.objects.link(p)
    p.location = pole_at
    c = ob.pose.bones[tip].constraints.new('IK'); c.target = t; c.pole_target = p; c.chain_count = chain; c.pole_angle = pole_angle; c.use_tail = True
    return t, p

bpy.context.view_layer.update()
def bw(ob, b, end='head'):
    pb = ob.pose.bones[b]; return ob.matrix_world @ (pb.head if end == 'head' else pb.tail)
for ob, U, F, H, T in ((dy, 'fore', 'shin', 'hand', 'foot'), (tim, 'fore', 'shin', 'hand', 'foot')):
    nm = ob.name
    for s in 'LR':
        # the IK goes on the forearm / shin (chain of 2), its tail = the wrist / ankle
        ik(ob, ('fore' if nm == 'dylan' else 'fore') + s, 2, '%s_hand%s' % (nm, s), '%s_elbow%s' % (nm, s), bw(ob, U + s, 'tail'), bw(ob, U + s, 'head') + Vector((0, 0.4, 0)))
        ik(ob, 'shin' + s, 2, '%s_foot%s' % (nm, s), '%s_knee%s' % (nm, s), bw(ob, 'shin' + s, 'tail'), bw(ob, 'shin' + s, 'head') + Vector((0, -0.5, 0)))
        # knees and elbows are hinges: bend only around their own side-to-side axis, and only the natural way
        for jb, lo, hi in (('shin' + s, -150, 0), ('fore' + s, 0, 150)):
            pb = ob.pose.bones[jb]; pb.lock_ik_y = pb.lock_ik_z = True; pb.use_ik_limit_x = True
            pb.ik_min_x, pb.ik_max_x = math.radians(lo), math.radians(hi)
            # start slightly bent the right way (a dead-straight hinge can't decide which way to fold)
            pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(-12 if lo < 0 else 12))
        for rb in ('thigh' + s, ('up' if nm == 'dylan' else 'upper') + s): ob.pose.bones[rb].lock_ik_y = True  # no spinning the whole limb round its own length
        for c in ob.pose.bones['fore' + s].constraints: c.influence = 0.0
        for c in ob.pose.bones['shin' + s].constraints: c.influence = 0.0

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'rent_rigs.blend'))
# report rest positions of key bones for authoring
rep = {}
for ob in (dy, tim):
    rep[ob.name] = {b.name: [round(v, 3) for v in (ob.matrix_world @ b.head_local)] for b in ob.data.bones if b.name in ('hips', 'head', 'handL', 'handR', 'footL', 'footR', 'shinL', 'foreL', 'upL', 'thighL', 'neck', 'upperL', 'neck2')}
print(json.dumps(rep))

# calibrate each IK pole angle: with the target on the rest wrist/ankle and the pole straight out in front of the
# rest elbow/knee (knees forward, elbows back), the joint must stay exactly where it is at rest
import math
def calib(ob, bone, tgt, pole, out_dir):
    pb = ob.pose.bones[bone]; c = [c for c in pb.constraints if c.type == 'IK'][0]
    for cc in pb.constraints: cc.influence = 1.0
    t = bpy.data.objects[tgt]; p = bpy.data.objects[pole]
    root = ob.matrix_world @ ob.data.bones[bone].parent.head_local; tail = ob.matrix_world @ ob.data.bones[bone].tail_local
    t.location = root.lerp(tail, 0.7); p.location = root.lerp(tail, 0.5) + out_dir * 0.8   # bent: the joint has to pick a side
    best = None
    for a in range(-180, 180, 5):
        c.pole_angle = math.radians(a); bpy.context.view_layer.update()
        mid = ob.matrix_world @ ob.pose.bones[bone].head
        sc_ = (mid - root.lerp(t.location, 0.5)).normalized().dot(out_dir)
        if best is None or sc_ > best[0]: best = (sc_, a)
    c.pole_angle = math.radians(best[1]); bpy.context.view_layer.update()
    print('calib', ob.name, bone, best)
    for cc in pb.constraints: cc.influence = 0.0
for ob in (dy, tim):
    fw = Vector((0, 1, 0)) if ob is dy else Vector((0, -1, 0))  # Blender: Dylan faces +Y, Tim -Y
    for s in 'LR':
        calib(ob, 'fore' + s, '%s_hand%s' % (ob.name, s), '%s_elbow%s' % (ob.name, s), -fw)
        calib(ob, 'shin' + s, '%s_foot%s' % (ob.name, s), '%s_knee%s' % (ob.name, s), fw)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'rent_rigs.blend'))
