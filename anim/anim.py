# RENT - hide-under-the-bed animations, keyed in Blender on the game's own rigs (rent_rigs.blend).
#   crawlIn  (Dylan, 1 s)  turn your back to the bed, drop down, tip onto your side and scoot back under
#   crawlOut (Dylan, 1 s)  shuffle out on your side, push up, stand
#   pullOut  (Dylan + Tim, 3 s)  he steps along to your feet, kneels, peers under, grabs your ankle and drags you out
# Poses are given in the CLIP FRAME (game axes): origin on the floor at the bed's open edge, halfway along it;
# +x out into the room, +y up, +z along the bed towards the foot end. Hands and feet are placed with IK, the spine,
# neck and head with rotations. Blender interpolates between the keys; every frame is then baked out for the game.
import bpy, sys, json, math
from mathutils import Vector, Matrix, Quaternion

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['pullOut']
CLIP = argv[0]
bpy.ops.wm.open_mainfile(filepath='/home/claude/anim/rent_rigs.blend')
sc = bpy.context.scene
DY, TM = bpy.data.objects['dylan'], bpy.data.objects['tim']
G2B = lambda v: Vector((v[0], -v[2], v[1]))
B2G = lambda v: [v[0], v[2], -v[1]]
def q_g2b(q): return Quaternion((q[0], q[1], -q[3], q[2]))  # (w, x, y, z) game -> blender
def q_b2g(q): return [q.x, q.z, -q.y, q.w]                    # blender -> three.js (x, y, z, w)
def V(*a): return Vector(a)

# ---------------- the bed and floor, for reference in the renders ----------------
def box(name, cx, cy, cz, sx, sy, sz, col):
    me = bpy.data.meshes.new(name); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    import bmesh; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob.location = G2B((cx, cy, cz)); ob.scale = (sx, sz, sy)
    m = bpy.data.materials.new(name); m.diffuse_color = col; me.materials.append(m); return ob
W, L = 1.45, 2.05
box('floor', 0.5, -0.01, 0, 6, 0.02, 6, (0.35, 0.25, 0.18, 1))
box('frame', -W / 2, 0.52, 0, W, 0.1, L, (0.3, 0.2, 0.12, 1))
box('mattress', -W / 2, 0.68, 0, W - 0.1, 0.22, L - 0.1, (0.7, 0.68, 0.6, 1))
box('headboard', -W / 2, 0.55, -L / 2, W, 1.1, 0.1, (0.3, 0.2, 0.12, 1))
for a in (-1, 1):
    for b in (-1, 1): box('leg', -W / 2 + a * (W / 2 - 0.05), 0.275, b * (L / 2 - 0.05), 0.1, 0.55, 0.1, (0.3, 0.2, 0.12, 1))

# ---------------- pose helpers ----------------
def orient(fwd, up, ob):
    """game-axes rotation taking the rig's rest frame to one facing fwd with its head along up"""
    u = Vector(up).normalized(); f = Vector(fwd); f = (f - u * f.dot(u)).normalized()
    z = -f if ob is DY else f          # Dylan's scan faces -z, Tim's +z
    x = u.cross(z)
    return Matrix((x, u, z)).transposed().to_quaternion()

def rest_rot(ob, b): return ob.data.bones[b].matrix_local.to_quaternion()
def set_local(ob, b, q_game):
    pb = ob.pose.bones[b]; pb.rotation_mode = 'QUATERNION'
    R = rest_rot(ob, b); pb.rotation_quaternion = R.inverted() @ q_g2b(q_game) @ R
def eul(x=0, y=0, z=0):  # game-axes local rotation, XYZ order like three.js
    e = Matrix.Rotation(x, 3, 'X') @ Matrix.Rotation(y, 3, 'Y') @ Matrix.Rotation(z, 3, 'Z')
    q = e.to_quaternion(); return (q.w, q.x, q.y, q.z)
def set_hips(ob, pos, fwd, up):
    pb = ob.pose.bones['hips']; pb.rotation_mode = 'QUATERNION'
    Rg = orient(fwd, up, ob); Rb = q_g2b((Rg.w, Rg.x, Rg.y, Rg.z))
    loc = (G2B(pos) - ob.location) / ob.scale[0]
    pb.matrix = Matrix.LocRotScale(loc, Rb @ rest_rot(ob, 'hips'), (1, 1, 1))
    bpy.context.view_layer.update()
    return Rg

KEYS = {}  # object -> list of (frame, setter) applied in order
def frame_basis(fwd, up, ob):
    u = Vector(up).normalized(); f = Vector(fwd); f = (f - u * f.dot(u)).normalized(); r = f.cross(u)
    return f, u, r
def at(base, f, u, r, rr=0, uu=0, ff=0): return Vector(base) + r * rr + u * uu + f * ff

SPINE = {DY: ['spine', 'spine2', 'chest', 'upperChest'], TM: ['spine1', 'spine2', 'spine3', 'chest', 'upperChest']}
NECK = {DY: ['neck', 'neck2', 'head'], TM: ['neck1', 'neck2', 'head']}
FWDSIGN = {DY: -1, TM: 1}  # + x-rotation bends Tim forward, Dylan back

def pose(ob, frame, hips, fwd, up, bend=0.0, twist=0.0, side=0.0, head=(0, 0, 0), hands=None, feet=None, elbows=None, knees=None, curl=(0.2, 0.2), jaw=0.0, wrist=None):
    """one key: hips position + facing, spine bend (forward +), twist, side lean, head (pitch down +, yaw left +, roll),
       hand / foot targets and elbow / knee pole points (all in the clip frame, game axes)"""
    sc.frame_set(frame)
    set_hips(ob, hips, fwd, up)
    s = FWDSIGN[ob]
    sp = SPINE[ob]; n = len(sp)
    for b in sp: set_local(ob, b, eul(s * bend / n, twist / n, side / n))
    hp, hy, hr = head
    nk = NECK[ob]
    set_local(ob, nk[0], eul(s * hp * 0.3, hy * 0.3, hr * 0.3)); set_local(ob, nk[1], eul(s * hp * 0.3, hy * 0.3, hr * 0.3)); set_local(ob, nk[2], eul(s * hp * 0.4, hy * 0.4, hr * 0.4))
    if ob is TM: set_local(ob, 'jaw', eul(jaw))
    for sd in 'LR':
        set_local(ob, 'hand' + sd, eul(*(wrist[sd] if wrist and sd in wrist else (0, 0, 0))))
    bpy.context.view_layer.update()
    nm = ob.name
    # Tim's rig names its sides as they sit in his rest pose (facing +z), so once he turns round to face the bed his
    # 'R' bones are on his anatomical left: give each target to the limb that is actually on that side
    for sd, k in ((('L', 1), ('R', 0)) if ob is TM else (('L', 0), ('R', 1))):
        if hands: bpy.data.objects['%s_hand%s' % (nm, sd)].location = G2B(hands[k])
        if feet: bpy.data.objects['%s_foot%s' % (nm, sd)].location = G2B(feet[k])
        if elbows: bpy.data.objects['%s_elbow%s' % (nm, sd)].location = G2B(elbows[k])
        if knees: bpy.data.objects['%s_knee%s' % (nm, sd)].location = G2B(knees[k])
    ob['curlL'], ob['curlR'] = (curl[::-1] if ob is TM else curl)
    if ob is DY: point_feet(ob)
    # keys
    for pb in ob.pose.bones:
        if pb.name == 'hips': pb.keyframe_insert('location', frame=frame)
        if pb.rotation_mode == 'QUATERNION': pb.keyframe_insert('rotation_quaternion', frame=frame)
    for sd in 'LR':
        for kind in ('hand', 'foot', 'elbow', 'knee'): bpy.data.objects['%s_%s%s' % (nm, kind, sd)].keyframe_insert('location', frame=frame)
    ob.keyframe_insert('["curlL"]', frame=frame); ob.keyframe_insert('["curlR"]', frame=frame)

def point_feet(ob):
    """ankles: keep the shoes on top of the floor. Standing they stay flat; kneeling or lying on your front the foot points
       its toes back along the floor (plantar flex) just as far as it needs to, never through it"""
    W = ob.matrix_world
    for sd in 'LR':
        best = 0.0
        for k in range(0, 17):
            th = -0.1 * k
            set_local(ob, 'foot' + sd, eul(th, 0, 0)); bpy.context.view_layer.update()
            pb = ob.pose.bones
            low = min((W @ pb['toeTip' + sd].head).z, (W @ pb['ball' + sd].head).z)
            if low >= 0.012: best = th; break
            best = th
        set_local(ob, 'foot' + sd, eul(best, 0, 0))
    bpy.context.view_layer.update()

def ik_on(ob):
    for sd in 'LR':
        for b in ('fore' + sd, 'shin' + sd):
            for c in ob.pose.bones[b].constraints: c.influence = 1.0

# Dylan's proportions: hips 0.78 up standing; ankle 0.15 up; legs 0.63; arms ~0.45 shoulder to wrist
def dy_stand(frame, x, z, fwd, crouch=0.0, bend=0.0, head=(0, 0, 0), hands=None, curl=(0.2, 0.2)):
    f, u, r = frame_basis(fwd, (0, 1, 0), DY)
    hy = 0.78 - crouch
    base = V(x, 0, z)
    feet = [at(base, f, u, r, -0.11, 0.1, -0.02 * crouch), at(base, f, u, r, 0.11, 0.1, -0.02 * crouch)]
    knees = [at(base, f, u, r, -0.15, 0.5, 0.8), at(base, f, u, r, 0.15, 0.5, 0.8)]
    if hands is None: hands = [at(base, f, u, r, -0.24, hy + 0.08 + crouch * 0.3, 0.05), at(base, f, u, r, 0.24, hy + 0.08 + crouch * 0.3, 0.05)]
    elbows = [at(base, f, u, r, -0.6, hy + 0.4, -0.5), at(base, f, u, r, 0.6, hy + 0.4, -0.5)]
    pose(DY, frame, (x, hy, z), fwd, (0, 1, 0), bend=bend, head=head, hands=hands, feet=feet, knees=knees, elbows=elbows, curl=curl)

# the hidden pose: flat on your belly along the bed (head towards the headboard, feet at the foot end), up on your
# forearms with your head turned to the open side, watching the room
def dy_hidden(frame, breathe=0.0, turn=-1.25, lift=0.35):
    pose(DY, frame, (-0.45, 0.13 + breathe, 0.25), (0, -1, 0), (0, 0.1, -1), bend=-lift, head=(-0.25, turn, 0.0),
         hands=[V(-0.68, 0.04, -0.6), V(-0.25, 0.04, -0.62)], feet=[V(-0.56, 0.1, 0.92), V(-0.34, 0.1, 0.92)],
         knees=[V(-0.6, -0.8, 0.5), V(-0.3, -0.8, 0.5)], elbows=[V(-0.9, -0.4, -0.2), V(0.0, -0.4, -0.2)], curl=(0.4, 0.4))

def prone(frame, hips, head_dir, lift=0.2, head=(-0.3, 0, 0), hands=None, feet=None, knees=None, elbows=None, curl=(0.4, 0.4)):
    """flat on your belly, head pointing along head_dir"""
    pose(DY, frame, hips, (0, -1, 0), head_dir, bend=-lift, head=head, hands=hands, feet=feet, knees=knees, elbows=elbows, curl=curl)

def clear_anim():
    for ob in bpy.data.objects: ob.animation_data_clear()
clear_anim(); ik_on(DY); ik_on(TM)
END = 30
if CLIP == 'crawlIn':
    END = 45
    TM.location = G2B((6, 0, 6))  # out of the way
    dy_stand(0, 0.8, 0.0, (-1, 0, 0))
    # down onto your hands and knees, facing the bed
    pose(DY, 9, (0.86, 0.35, 0.0), (-1, 0, 0), (-0.95, 0.3, 0), bend=0.1, head=(-0.6, 0, 0),
         hands=[V(0.34, 0.04, 0.2), V(0.34, 0.04, -0.2)], feet=[V(1.22, 0.08, 0.13), V(1.22, 0.08, -0.13)],
         knees=[V(0.6, -1.0, 0.15), V(0.6, -1.0, -0.15)], elbows=[V(0.9, 0.6, 0.5), V(0.9, 0.6, -0.5)], curl=(0.1, 0.1))
    # flat on your belly, reaching in under the frame
    prone(15, (0.55, 0.14, 0.0), (-1, 0.12, 0), lift=0.15, head=(-0.4, 0, 0),
          hands=[V(-0.15, 0.04, 0.24), V(0.0, 0.04, -0.24)], feet=[V(1.2, 0.1, 0.13), V(1.2, 0.1, -0.13)],
          knees=[V(0.9, -1.0, 0.15), V(0.9, -1.0, -0.15)], elbows=[V(0.4, -0.3, 0.7), V(0.4, -0.3, -0.7)])
    # army crawl: elbows pull, a knee comes up
    prone(21, (0.25, 0.13, -0.06), (-1, 0.08, -0.12), lift=0.1, head=(-0.25, 0, 0),
          hands=[V(-0.55, 0.04, 0.1), V(-0.3, 0.04, -0.35)], feet=[V(0.82, 0.1, 0.32), V(0.9, 0.1, -0.12)],
          knees=[V(0.5, -1.0, 0.8), V(0.6, -1.0, -0.15)], elbows=[V(0.0, -0.3, 0.7), V(0.0, -0.3, -0.7)])
    prone(27, (-0.02, 0.13, -0.12), (-1, 0.08, -0.25), lift=0.1, head=(-0.25, 0, 0),
          hands=[V(-0.7, 0.04, -0.05), V(-0.85, 0.04, -0.45)], feet=[V(0.62, 0.1, 0.08), V(0.55, 0.1, -0.35)],
          knees=[V(0.3, -1.0, 0.15), V(0.3, -1.0, -0.8)], elbows=[V(-0.3, -0.3, 0.6), V(-0.3, -0.3, -0.8)])
    # swing your legs round under the bed so you lie along it
    prone(34, (-0.3, 0.13, 0.05), (-0.6, 0.08, -0.8), lift=0.2, head=(-0.25, -0.5, 0),
          hands=[V(-0.75, 0.04, -0.45), V(-0.45, 0.04, -0.65)], feet=[V(0.05, 0.1, 0.75), V(0.2, 0.1, 0.5)],
          knees=[V(-0.2, -1.0, 0.6), V(0.0, -1.0, 0.4)], elbows=[V(-0.9, -0.3, 0.0), V(-0.1, -0.3, -0.5)])
    prone(40, (-0.42, 0.13, 0.2), (-0.15, 0.1, -1), lift=0.3, head=(-0.25, -1.0, 0),
          hands=[V(-0.7, 0.04, -0.58), V(-0.3, 0.04, -0.62)], feet=[V(-0.5, 0.1, 0.9), V(-0.28, 0.1, 0.88)],
          knees=[V(-0.55, -0.8, 0.5), V(-0.25, -0.8, 0.5)], elbows=[V(-0.9, -0.4, -0.2), V(0.0, -0.4, -0.2)])
    dy_hidden(45)
elif CLIP == 'crawlOut':
    TM.location = G2B((6, 0, 6))
    dy_hidden(0)
    # swing round to face the open side
    prone(9, (-0.38, 0.13, 0.12), (0.7, 0.1, -0.7), lift=0.2, head=(-0.3, -0.3, 0),
          hands=[V(-0.05, 0.04, -0.45), V(0.05, 0.04, -0.15)], feet=[V(-0.75, 0.1, 0.65), V(-0.6, 0.1, 0.75)],
          knees=[V(-0.7, -1.0, 0.5), V(-0.5, -1.0, 0.5)], elbows=[V(-0.4, -0.3, -0.6), V(0.2, -0.3, 0.2)])
    # crawl out head first
    prone(16, (-0.05, 0.13, 0.02), (1, 0.1, -0.1), lift=0.15, head=(-0.3, 0, 0),
          hands=[V(0.55, 0.04, -0.25), V(0.45, 0.04, 0.22)], feet=[V(-0.68, 0.1, 0.15), V(-0.66, 0.1, -0.12)],
          knees=[V(-0.4, -1.0, 0.15), V(-0.4, -1.0, -0.15)], elbows=[V(0.2, -0.3, -0.7), V(0.2, -0.3, 0.7)])
    # up onto your hands and knees outside the bed
    pose(DY, 22, (0.36, 0.35, 0.0), (1, 0, 0), (0.95, 0.3, 0), bend=0.1, head=(-0.6, 0, 0),
         hands=[V(0.88, 0.04, -0.2), V(0.88, 0.04, 0.2)], feet=[V(-0.0, 0.08, -0.13), V(-0.0, 0.08, 0.13)],
         knees=[V(0.6, -1.0, -0.15), V(0.6, -1.0, 0.15)], elbows=[V(0.3, 0.6, -0.5), V(0.3, 0.6, 0.5)], curl=(0.1, 0.1))
    dy_stand(26, 0.68, 0.0, (1, 0, 0), crouch=0.3, bend=0.35, head=(-0.1, 0, 0), hands=[V(0.95, 0.5, -0.15), V(0.95, 0.5, 0.15)])
    dy_stand(30, 0.8, 0.0, (1, 0, 0))
elif CLIP == 'pullOut':
    END = 90
    # ---- the ankle he drags you by (your right), shared by his hand and your foot
    ANK = [(0, (-0.34, 0.1, 0.92)), (34, (-0.34, 0.1, 0.92)), (44, (-0.34, 0.16, 1.05)), (52, (-0.34, 0.25, 1.45)), (64, (-0.34, 0.55, 1.85)), (76, (-0.34, 0.8, 2.05)), (90, (-0.34, 0.95, 1.95))]
    def ank(fr):
        for (a, pa), (b, pb) in zip(ANK, ANK[1:]):
            if a <= fr <= b: u = (fr - a) / max(1, b - a); u = u * u * (3 - 2 * u); return V(*pa).lerp(V(*pb), u)
        return V(*ANK[-1][1])
    # ---- you
    dy_hidden(0); dy_hidden(16, 0.005); dy_hidden(30)
    # the grab: you jerk, claw at the floor
    prone(38, (-0.45, 0.13, 0.27), (0, 0.15, -1), lift=0.45, head=(-0.4, -0.6, 0), hands=[V(-0.75, 0.04, -0.7), V(-0.2, 0.04, -0.72)],
          feet=[V(-0.56, 0.1, 0.92), ank(38)], knees=[V(-0.6, -0.8, 0.5), V(-0.3, -0.8, 0.5)], elbows=[V(-0.9, -0.4, -0.2), V(0.0, -0.4, -0.2)], curl=(1, 1))
    # dragged out feet first, hands raking the floor
    prone(52, (-0.45, 0.13, 0.85), (0, 0.1, -1), lift=0.15, head=(-0.35, -0.3, 0), hands=[V(-0.7, 0.04, -0.15), V(-0.22, 0.04, -0.05)],
          feet=[V(-0.6, 0.1, 1.4), ank(52)], knees=[V(-0.6, -0.8, 1.1), V(-0.3, -0.5, 1.2)], elbows=[V(-0.9, -0.3, 0.6), V(0.0, -0.3, 0.6)], curl=(1, 1))
    prone(64, (-0.45, 0.14, 1.3), (0, 0.1, -1), lift=0.1, head=(-0.3, 0.0, 0), hands=[V(-0.72, 0.04, 0.35), V(-0.2, 0.04, 0.4)],
          feet=[V(-0.62, 0.1, 1.85), ank(64)], knees=[V(-0.6, -0.8, 1.6), V(-0.3, -0.2, 1.7)], elbows=[V(-0.9, -0.3, 1.0), V(0.0, -0.3, 1.0)], curl=(1, 1))
    # rolling onto your side, then your back, to face him
    pose(DY, 72, (-0.45, 0.18, 1.55), (1, 0.2, 0), (0, 0.15, -1), bend=0.1, head=(0.2, 0.5, 0), hands=[V(-0.3, 0.06, 1.05), V(-0.15, 0.3, 1.2)],
         feet=[V(-0.62, 0.1, 2.05), ank(72)], knees=[V(0.0, 0.3, 1.9), V(0.0, 0.8, 1.9)], elbows=[V(-0.3, -0.3, 1.1), V(0.2, 0.5, 1.2)], curl=(0.8, 0.8))
    pose(DY, 80, (-0.45, 0.28, 1.62), (0, 1, 0), (0, 0.25, -1), bend=0.4, head=(0.5, 0.0, 0), hands=[V(-0.6, 0.45, 1.25), V(-0.3, 0.5, 1.3)],
         feet=[V(-0.68, 0.1, 2.1), ank(80)], knees=[V(-0.7, 1.0, 1.9), V(-0.3, 1.0, 2.0)], elbows=[V(-1.0, 0.2, 1.3), V(0.2, 0.2, 1.3)], curl=(0.4, 0.4))
    # on your back, your leg up in his fist, arms up over your face
    pose(DY, 90, (-0.45, 0.34, 1.65), (0, 1, 0), (0, 0.3, -1), bend=0.55, head=(0.6, 0.1, 0), hands=[V(-0.6, 0.62, 1.35), V(-0.32, 0.66, 1.38)],
         feet=[V(-0.7, 0.1, 2.15), ank(90)], knees=[V(-0.7, 1.0, 1.9), V(-0.3, 1.0, 2.0)], elbows=[V(-1.0, 0.2, 1.4), V(0.2, 0.2, 1.4)], curl=(0.3, 0.3))
    # ---- him: comes round to the foot of the bed, kneels, peers under, grabs your ankle and drags you out
    TH = 1.05   # the new Tim (MakeHuman body): hips 1.05 m standing, arms 0.56 m
    def tim(frame, hips, tilt=0.1, bend=0.3, head=(0, 0, 0.16), hands=None, feet=None, elbows=None, knees=None, curl=(0.25, 0.25), jaw=0.06):
        fwd = V(0, 0, -1); up = V(0, 1, 0) * math.cos(tilt) + fwd * math.sin(tilt)
        f, u, r = frame_basis(fwd, (0, 1, 0), TM); base = V(hips[0], 0, hips[2])
        if hands is None: hands = [at(base, f, u, r, -0.3, hips[1] - 0.4, 0.15 + tilt * 0.4), at(base, f, u, r, 0.3, hips[1] - 0.4, 0.15 + tilt * 0.4)]
        if elbows is None: elbows = [at(base, f, u, r, -0.6, hips[1], -0.6), at(base, f, u, r, 0.6, hips[1], -0.6)]
        if knees is None: knees = [at(base, f, u, r, -0.2, 0.6, 1.0), at(base, f, u, r, 0.2, 0.6, 1.0)]
        pose(TM, frame, hips, tuple(fwd), tuple(up), bend=bend, head=head, hands=hands, feet=feet, knees=knees, elbows=elbows, curl=curl, jaw=jaw)
    X = -0.45
    tim(0, (X, TH, 1.85), feet=[V(X - 0.13, 0.13, 1.9), V(X + 0.13, 0.13, 1.9)])
    tim(8, (X, TH - 0.1, 1.85), tilt=0.3, bend=0.4, feet=[V(X - 0.15, 0.13, 1.75), V(X + 0.15, 0.13, 1.95)], head=(0.4, 0.0, 0.2))
    kneel_feet = [V(X - 0.2, 0.13, 1.22), V(X + 0.15, 0.12, 2.12)]
    kneel_knees = [V(X - 0.3, 1.2, 0.4), V(X + 0.15, -1.5, 1.5)]
    tim(18, (X, 0.55, 1.66), tilt=0.9, bend=0.8, feet=kneel_feet, knees=kneel_knees, head=(-0.6, 0.0, 0.7), jaw=0.3,
        hands=[V(X - 0.35, 0.06, 1.2), V(X + 0.3, 0.15, 1.2)], elbows=[V(X - 1.0, 0.8, 1.5), V(X + 1.0, 0.8, 1.5)])
    tim(26, (X, 0.5, 1.62), tilt=1.15, bend=1.0, feet=kneel_feet, knees=kneel_knees, head=(-1.05, 0.0, 0.85), jaw=0.42,
        hands=[V(X - 0.35, 0.06, 1.15), V(X + 0.2, 0.08, 1.0)], elbows=[V(X - 1.0, 0.8, 1.5), V(X + 0.8, 1.0, 1.3)], curl=(0.25, 0.0))
    tim(32, (X, 0.5, 1.6), tilt=1.15, bend=1.0, feet=kneel_feet, knees=kneel_knees, head=(-1.05, 0.0, 0.85), jaw=0.5,
        hands=[V(X - 0.35, 0.06, 1.15), ank(32) + V(0.0, 0.04, 0.03)], elbows=[V(X - 1.0, 0.8, 1.5), V(X + 0.6, 1.2, 1.2)], curl=(0.25, 0.0))
    tim(35, (X, 0.5, 1.6), tilt=1.15, bend=1.0, feet=kneel_feet, knees=kneel_knees, head=(-1.0, 0.0, 0.8), jaw=0.5,
        hands=[V(X - 0.35, 0.06, 1.15), ank(35) + V(0.0, 0.04, 0.03)], elbows=[V(X - 1.0, 0.8, 1.5), V(X + 0.6, 1.2, 1.2)], curl=(0.25, 1.0))
    tim(52, (X, 0.6, 2.05), tilt=0.85, bend=0.6, feet=[V(X - 0.2, 0.13, 1.7), V(X + 0.15, 0.13, 2.45)], knees=[V(X - 0.3, 1.0, 1.1), V(X + 0.2, 0.6, 3.0)], head=(-0.2, 0.0, 0.4), jaw=0.45,
        hands=[V(X - 0.4, 0.3, 1.75), ank(52) + V(0.0, 0.05, 0.03)], elbows=[V(X - 1.0, 0.8, 2.2), V(X + 1.0, 0.6, 2.2)], curl=(0.4, 1.0))
    tim(64, (X, 0.65, 2.55), tilt=0.75, bend=0.45, feet=[V(X - 0.2, 0.13, 2.2), V(X + 0.18, 0.13, 2.9)], knees=[V(X - 0.3, 1.0, 1.6), V(X + 0.3, 0.8, 3.3)], head=(0.1, 0.0, 0.3), jaw=0.45,
        hands=[V(X - 0.4, 0.45, 2.05), ank(64) + V(0.0, 0.05, 0.03)], elbows=[V(X - 1.0, 0.8, 2.6), V(X + 1.0, 0.6, 2.6)], curl=(0.45, 1.0))
    tim(76, (X, 0.85, 2.75), tilt=0.65, bend=0.45, feet=[V(X - 0.2, 0.13, 2.5), V(X + 0.18, 0.13, 3.0)], knees=[V(X - 0.3, 1.0, 1.9), V(X + 0.3, 1.0, 3.4)], head=(0.3, 0.0, 0.35), jaw=0.5,
        hands=[V(X - 0.4, 0.6, 2.15), ank(76) + V(0.0, 0.05, 0.03)], elbows=[V(X - 1.0, 0.8, 2.8), V(X + 1.0, 0.6, 2.8)], curl=(0.6, 1.0))
    tim(90, (X, 0.95, 2.72), tilt=0.6, bend=0.55, feet=[V(X - 0.2, 0.13, 2.5), V(X + 0.18, 0.13, 3.0)], knees=[V(X - 0.3, 1.0, 1.9), V(X + 0.3, 1.0, 3.4)], head=(0.55, 0.0, 0.45), jaw=0.55,
        hands=[V(X - 0.3, 0.8, 1.75), ank(90) + V(0.0, 0.05, 0.03)], elbows=[V(X - 1.0, 1.2, 2.4), V(X + 1.0, 0.8, 2.6)], curl=(0.15, 1.0))
    for fr in range(34, 91, 2):
        sc.frame_set(fr); bpy.data.objects['tim_handL'].location = G2B(ank(fr) + V(0.0, 0.05, 0.03)); bpy.data.objects['tim_handL'].keyframe_insert('location', frame=fr)
        bpy.data.objects['dylan_footR'].location = G2B(ank(fr)); bpy.data.objects['dylan_footR'].keyframe_insert('location', frame=fr)

sc.frame_start, sc.frame_end = 0, END
# smooth (eased) interpolation everywhere
for ob in bpy.data.objects:
    ad = ob.animation_data
    if ad and ad.action:
        try: curves = ad.action.fcurves
        except AttributeError: curves = [fc for l in ad.action.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
        for fc in curves:
            for kp in fc.keyframe_points: kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'

# ---------------- bake every frame out for the game ----------------
out = {'fps': 30, 'frames': END + 1}
for ob in ([DY] if CLIP != 'pullOut' else [DY, TM]):
    names = [b.name for b in ob.data.bones]
    par = [names.index(b.parent.name) if b.parent else -1 for b in ob.data.bones]
    rest = {b.name: b.matrix_local.to_quaternion() for b in ob.data.bones}
    Q, H, C = [], [], []
    for fr in range(0, END + 1):
        sc.frame_set(fr); dg = bpy.context.evaluated_depsgraph_get(); oe = ob.evaluated_get(dg)
        Qm = [oe.pose.bones[n].matrix.to_quaternion() @ rest[n].inverted() for n in names]
        row = []
        for i, n in enumerate(names):
            q = Qm[i] if par[i] < 0 else Qm[par[i]].inverted() @ Qm[i]
            row.append([round(v, 5) for v in q_b2g(q)])
        Q.append(row)
        H.append([round(v, 5) for v in B2G(oe.pose.bones['hips'].head)])
        C.append([round(float(oe.get('curlL', 0.2)), 3), round(float(oe.get('curlR', 0.2)), 3)])
    out[ob.name] = {'bones': names, 'q': Q, 'hips': H, 'curl': C}
json.dump(out, open('/home/claude/anim/clip_%s.json' % CLIP, 'w'))
bpy.ops.wm.save_as_mainfile(filepath='/home/claude/anim/rent_%s.blend' % CLIP)
print('baked', CLIP, END + 1, 'frames')
