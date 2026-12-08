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
    for sd, k in (('L', 0), ('R', 1)):
        if hands: bpy.data.objects['%s_hand%s' % (nm, sd)].location = G2B(hands[k])
        if feet: bpy.data.objects['%s_foot%s' % (nm, sd)].location = G2B(feet[k])
        if elbows: bpy.data.objects['%s_elbow%s' % (nm, sd)].location = G2B(elbows[k])
        if knees: bpy.data.objects['%s_knee%s' % (nm, sd)].location = G2B(knees[k])
    ob['curlL'], ob['curlR'] = curl
    # keys
    for pb in ob.pose.bones:
        if pb.name == 'hips': pb.keyframe_insert('location', frame=frame)
        if pb.rotation_mode == 'QUATERNION': pb.keyframe_insert('rotation_quaternion', frame=frame)
    for sd in 'LR':
        for kind in ('hand', 'foot', 'elbow', 'knee'): bpy.data.objects['%s_%s%s' % (nm, kind, sd)].keyframe_insert('location', frame=frame)
    ob.keyframe_insert('["curlL"]', frame=frame); ob.keyframe_insert('["curlR"]', frame=frame)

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

# the hidden pose: on your left side under the bed, curled a little, facing out into the room
HID = dict(hips=(-0.45, 0.17, 0.15), fwd=(1, 0, 0), up=(0, 0.12, -1))
def dy_hidden(frame, breathe=0.0, look=0.0, nod=-0.35):
    hx, hy, hz = HID['hips']
    pose(DY, frame, (hx, hy + breathe, hz), HID['fwd'], HID['up'], bend=0.35, head=(nod, look, 0.15),
         hands=[V(-0.16, 0.05, -0.62), V(-0.08, 0.13, -0.38)],
         feet=[V(-0.36, 0.07, 0.62), V(-0.3, 0.2, 0.58)],
         knees=[V(0.4, 0.05, 0.25), V(0.4, 0.3, 0.25)],
         elbows=[V(-0.4, -0.2, -0.3), V(-0.3, 0.6, -0.2)], curl=(0.5, 0.45))

def clear_anim():
    for ob in bpy.data.objects:
        ob.animation_data_clear()

clear_anim(); ik_on(DY); ik_on(TM)
END = 30
if CLIP == 'crawlIn':
    TM.location = G2B((6, 0, 6))  # out of the way
    dy_stand(0, 0.8, 0.0, (-1, 0, 0))
    dy_stand(6, 0.8, 0.02, (0, 0, 1), crouch=0.22, bend=0.2, head=(0.2, 0, 0))
    dy_stand(11, 0.75, 0.0, (1, 0, 0), crouch=0.38, bend=0.45, head=(0.1, 0, 0), hands=[V(0.55, 0.05, -0.28), V(0.55, 0.05, 0.28)], curl=(0.1, 0.1))
    # sitting down on the floor, leaning back on your hands, knees up
    pose(DY, 15, (0.6, 0.14, 0.0), (1, 0, 0), (-0.35, 1, 0), bend=0.3, head=(0.35, 0, 0),
         hands=[V(0.36, 0.04, -0.27), V(0.36, 0.04, 0.27)], feet=[V(1.08, 0.1, -0.14), V(1.08, 0.1, 0.14)],
         knees=[V(1.2, 1.0, -0.2), V(1.2, 1.0, 0.2)], elbows=[V(0.0, 0.6, -0.6), V(0.0, 0.6, 0.6)], curl=(0.1, 0.1))
    # tipping over onto your left side, right hand pushing on the floor
    pose(DY, 20, (0.42, 0.16, 0.08), (1, 0, 0), (-0.1, 0.7, -0.72), bend=0.35, head=(0.0, 0, 0.3),
         hands=[V(0.2, 0.05, -0.5), V(0.62, 0.05, -0.1)], feet=[V(0.75, 0.08, 0.45), V(0.8, 0.18, 0.4)],
         knees=[V(1.2, 0.2, 0.2), V(1.2, 0.6, 0.2)], elbows=[V(0.0, -0.3, -0.4), V(0.4, 0.9, -0.1)], curl=(0.2, 0.1))
    # scooting back under, pushing off with the right hand
    pose(DY, 25, (-0.15, 0.17, 0.12), (1, 0, 0), (0, 0.2, -1), bend=0.35, head=(-0.2, 0, 0.2),
         hands=[V(0.05, 0.05, -0.6), V(0.25, 0.06, -0.3)], feet=[V(-0.05, 0.07, 0.6), V(0.0, 0.2, 0.55)],
         knees=[V(0.8, 0.05, 0.25), V(0.8, 0.3, 0.25)], elbows=[V(-0.4, -0.2, -0.3), V(0.0, 0.6, -0.2)], curl=(0.3, 0.2))
    dy_hidden(30)
elif CLIP == 'crawlOut':
    TM.location = G2B((6, 0, 6))
    dy_hidden(0)
    # hands out from under the bed, pulling
    pose(DY, 7, (-0.35, 0.17, 0.15), (1, 0, 0), (0, 0.15, -1), bend=0.3, head=(-0.3, 0, 0.15),
         hands=[V(0.2, 0.05, -0.62), V(0.35, 0.06, -0.3)], feet=[V(-0.3, 0.07, 0.62), V(-0.25, 0.2, 0.58)],
         knees=[V(0.4, 0.05, 0.25), V(0.4, 0.3, 0.25)], elbows=[V(-0.2, -0.2, -0.3), V(0.0, 0.6, -0.2)], curl=(0.5, 0.5))
    pose(DY, 14, (0.25, 0.17, 0.12), (1, 0, 0), (0, 0.3, -1), bend=0.3, head=(-0.2, 0, 0.2),
         hands=[V(0.55, 0.05, -0.55), V(0.75, 0.06, -0.2)], feet=[V(0.4, 0.07, 0.55), V(0.45, 0.2, 0.5)],
         knees=[V(1.1, 0.05, 0.25), V(1.1, 0.3, 0.25)], elbows=[V(0.3, -0.2, -0.3), V(0.6, 0.6, -0.2)], curl=(0.5, 0.5))
    # pushing up onto your hands and knees
    pose(DY, 20, (0.55, 0.42, 0.05), (1, 0, 0), (0.35, 1, -0.1), bend=0.35, head=(-0.3, 0, 0),
         hands=[V(0.95, 0.04, -0.22), V(0.95, 0.04, 0.22)], feet=[V(0.15, 0.1, -0.14), V(0.15, 0.1, 0.14)],
         knees=[V(1.0, 0.0, -0.15), V(1.0, 0.0, 0.15)], elbows=[V(0.5, 0.8, -0.6), V(0.5, 0.8, 0.6)], curl=(0.2, 0.2))
    dy_stand(25, 0.72, 0.0, (1, 0, 0), crouch=0.32, bend=0.4, head=(-0.1, 0, 0), hands=[V(0.98, 0.5, -0.15), V(0.98, 0.5, 0.15)])
    dy_stand(30, 0.8, 0.0, (1, 0, 0))
elif CLIP == 'pullOut':
    END = 90
    # ---- the ankle he drags you by (your right, the top one), shared by his hand and your foot
    ANK = [(0, (-0.3, 0.2, 0.58)), (38, (-0.3, 0.2, 0.58)), (44, (-0.26, 0.22, 0.6)), (52, (0.22, 0.28, 0.62)), (64, (0.85, 0.45, 0.66)), (76, (1.3, 0.65, 0.72)), (90, (1.5, 0.85, 0.72))]
    def ank(fr):
        for (a, pa), (b, pb) in zip(ANK, ANK[1:]):
            if a <= fr <= b: u = (fr - a) / max(1, b - a); u = u * u * (3 - 2 * u); return V(*pa).lerp(V(*pb), u)
        return V(*ANK[-1][1])
    # ---- you
    dy_hidden(0); dy_hidden(18, 0.006); dy_hidden(30, 0.0, 0.0)
    dy_hidden(36, 0.0, 0.0, 0.55)  # your eyes go down to your feet, where he's dropped down to peer in at you
    # the grab: you jerk, kick, claw at the floor
    pose(DY, 40, (-0.45, 0.17, 0.15), (1, 0, 0), (0, 0.12, -1), bend=0.15, head=(0.6, 0.1, 0.15),
         hands=[V(-0.05, 0.05, -0.65), V(0.0, 0.12, -0.45)], feet=[V(-0.36, 0.07, 0.62), ank(40)],
         knees=[V(0.4, 0.05, 0.25), V(0.5, 0.4, 0.35)], elbows=[V(-0.4, -0.2, -0.3), V(-0.3, 0.6, -0.2)], curl=(1, 1))
    pose(DY, 46, (-0.4, 0.16, 0.2), (0.95, 0, 0.3), (-0.15, 0.2, -1), bend=0.05, head=(-0.4, 0.3, 0.1),
         hands=[V(-0.2, 0.04, -0.6), V(-0.1, 0.05, -0.55)], feet=[V(-0.38, 0.07, 0.5), ank(46)],
         knees=[V(0.4, 0.05, 0.4), V(0.4, 0.4, 0.6)], elbows=[V(-0.5, 0.0, -0.2), V(-0.5, 0.4, -0.2)], curl=(1, 1))
    # dragged: you swing round feet-first and roll onto your back, hands raking the floor
    pose(DY, 56, (0.0, 0.15, 0.3), (0.55, 0.75, 0.2), (-0.75, 0.05, -0.65), bend=-0.05, head=(-0.5, 0.0, 0.2),
         hands=[V(-0.6, 0.04, -0.15), V(-0.4, 0.04, 0.25)], feet=[V(0.1, 0.08, 0.2), ank(56)],
         knees=[V(0.5, 0.6, 0.0), V(0.6, 0.8, 0.8)], elbows=[V(-0.3, 0.3, -0.6), V(-0.2, 0.3, 0.8)], curl=(1, 1))
    pose(DY, 66, (0.5, 0.15, 0.36), (0.1, 1, 0), (-1, 0.05, -0.15), bend=0.0, head=(-0.4, 0.0, 0.0),
         hands=[V(-0.15, 0.04, 0.0), V(-0.05, 0.04, 0.55)], feet=[V(0.8, 0.08, 0.1), ank(66)],
         knees=[V(1.0, 0.8, 0.0), V(1.0, 0.8, 0.9)], elbows=[V(0.3, 0.3, -0.5), V(0.3, 0.3, 1.0)], curl=(1, 1))
    pose(DY, 76, (1.05, 0.2, 0.42), (0, 1, 0), (-1, 0.15, 0), bend=0.25, head=(0.45, 0.0, 0.0),
         hands=[V(0.6, 0.2, 0.15), V(0.65, 0.25, 0.6)], feet=[V(1.45, 0.08, 0.15), ank(76)],
         knees=[V(1.3, 0.9, 0.0), V(1.3, 0.9, 0.9)], elbows=[V(0.8, 0.2, -0.4), V(0.8, 0.2, 1.0)], curl=(0.6, 0.6))
    # on your back, your leg up in his fist, arms up over your face
    pose(DY, 90, (1.2, 0.33, 0.5), (0, 1, 0), (-1, 0.35, 0), bend=0.55, head=(0.6, 0.15, 0.0),
         hands=[V(0.9, 0.62, 0.32), V(0.95, 0.66, 0.6)], feet=[V(1.55, 0.12, 0.2), ank(90)],
         knees=[V(1.5, 1.0, 0.0), V(1.5, 1.0, 0.9)], elbows=[V(1.2, 0.3, -0.2), V(1.2, 0.3, 1.1)], curl=(0.3, 0.3))
    # ---- him: arrives at the side of the bed, steps along to your feet, kneels, peers under, reaches in, grabs, drags
    TH = 1.075  # his hip height standing
    def tim(frame, hips, tilt=0.1, bend=0.3, head=(0, 0, 0.16), hands=None, feet=None, elbows=None, knees=None, curl=(0.25, 0.25), jaw=0.06):
        fwd = V(-1, 0, 0); up = V(0, 1, 0) * math.cos(tilt) + fwd * math.sin(tilt)
        f, u, r = frame_basis(fwd, (0, 1, 0), TM); base = V(hips[0], 0, hips[2])
        if hands is None: hands = [at(base, f, u, r, -0.3, hips[1] - 0.4, 0.15 + tilt * 0.4), at(base, f, u, r, 0.3, hips[1] - 0.4, 0.15 + tilt * 0.4)]
        if elbows is None: elbows = [at(base, f, u, r, -0.6, hips[1], -0.6), at(base, f, u, r, 0.6, hips[1], -0.6)]
        if knees is None: knees = [at(base, f, u, r, -0.2, 0.6, 1.0), at(base, f, u, r, 0.2, 0.6, 1.0)]
        pose(TM, frame, hips, tuple(fwd), tuple(up), bend=bend, head=head, hands=hands, feet=feet, knees=knees, elbows=elbows, curl=curl, jaw=jaw)
    tim(0, (0.85, TH, 0.0), feet=[V(0.9, 0.13, 0.13), V(0.9, 0.13, -0.13)])
    tim(8, (0.9, TH - 0.04, 0.22), tilt=0.15, feet=[V(0.92, 0.13, 0.4), V(0.95, 0.16, 0.05)], head=(0.25, 0.3, 0.2))
    tim(16, (0.95, 0.72, 0.48), tilt=0.5, bend=0.5, feet=[V(0.8, 0.13, 0.72), V(1.1, 0.13, 0.35)], head=(0.1, 0.2, 0.3), jaw=0.2)
    # down on his right knee, folded right over, head down by the floor, cocked sideways to look under
    kneel_feet = [V(0.62, 0.13, 0.85), V(1.72, 0.12, 0.42)]
    kneel_knees = [V(0.0, 1.2, 1.2), V(1.1, -1.5, 0.4)]
    tim(26, (1.05, 0.4, 0.58), tilt=0.8, bend=0.8, feet=kneel_feet, knees=kneel_knees, head=(-0.75, 0.0, 0.75), jaw=0.32,
        hands=[V(0.45, 0.06, 0.95), V(0.5, 0.15, 0.4)], elbows=[V(0.8, 0.8, 1.3), V(0.9, 0.8, -0.2)])
    tim(32, (1.1, 0.36, 0.58), tilt=1.15, bend=1.0, feet=kneel_feet, knees=kneel_knees, head=(-1.05, 0.0, 0.85), jaw=0.4,
        hands=[V(0.4, 0.06, 0.95), V(0.3, 0.1, 0.6)], elbows=[V(0.8, 0.8, 1.3), V(0.9, 1.0, 0.3)], curl=(0.25, 0.0))
    # his arm shoots in under the bed
    tim(37, (1.06, 0.35, 0.6), tilt=1.15, bend=1.0, feet=kneel_feet, knees=kneel_knees, head=(-1.05, 0.0, 0.85), jaw=0.45,
        hands=[V(0.4, 0.06, 0.95), ank(37) + V(0.03, 0.03, 0.0)], elbows=[V(0.8, 0.8, 1.3), V(0.4, 1.2, 0.6)], curl=(0.25, 0.0))
    tim(40, (1.06, 0.35, 0.6), tilt=1.15, bend=1.0, feet=kneel_feet, knees=kneel_knees, head=(-1.0, 0.0, 0.8), jaw=0.5,
        hands=[V(0.4, 0.06, 0.95), ank(40) + V(0.03, 0.03, 0.0)], elbows=[V(0.8, 0.8, 1.3), V(0.4, 1.2, 0.6)], curl=(0.25, 1.0))
    # the drag: he sits back, rises and backs off, hauling you out by the leg
    tim(52, (1.0, 0.48, 0.62), tilt=0.9, bend=0.6, feet=[V(0.75, 0.13, 0.88), V(1.5, 0.13, 0.5)], knees=[V(0.4, 1.0, 1.3), V(2.0, 0.6, 0.5)], head=(-0.2, 0.0, 0.4), jaw=0.45,
        hands=[V(0.6, 0.3, 1.0), ank(52) + V(0.04, 0.04, 0)], elbows=[V(1.2, 0.8, 1.4), V(1.4, 0.6, 0.6)], curl=(0.4, 1.0))
    tim(64, (1.4, 0.62, 0.7), tilt=0.75, bend=0.45, feet=[V(1.2, 0.13, 0.95), V(1.8, 0.13, 0.5)], knees=[V(0.8, 1.0, 1.3), V(2.2, 0.8, 0.5)], head=(0.1, 0.0, 0.3), jaw=0.45,
        hands=[V(1.0, 0.45, 1.05), ank(64) + V(0.05, 0.05, 0)], elbows=[V(1.8, 0.8, 1.4), V(1.9, 0.6, 0.6)], curl=(0.45, 1.0))
    tim(76, (1.85, 0.75, 0.78), tilt=0.65, bend=0.45, feet=[V(1.7, 0.13, 1.0), V(2.2, 0.13, 0.55)], knees=[V(1.2, 1.0, 1.3), V(2.6, 0.8, 0.5)], head=(0.3, 0.0, 0.35), jaw=0.5,
        hands=[V(1.4, 0.55, 1.05), ank(76) + V(0.05, 0.05, 0)], elbows=[V(2.3, 0.8, 1.4), V(2.4, 0.6, 0.6)], curl=(0.6, 1.0))
    # bent over you, holding your leg up, the other hand clawing down at your face
    tim(90, (1.92, 0.95, 0.78), tilt=0.6, bend=0.5, feet=[V(1.75, 0.13, 1.0), V(2.25, 0.13, 0.58)], knees=[V(1.2, 1.0, 1.3), V(2.6, 0.8, 0.5)], head=(0.55, 0.0, 0.45), jaw=0.55,
        hands=[V(1.25, 0.8, 0.6), ank(90) + V(0.05, 0.05, 0)], elbows=[V(2.2, 1.2, 1.2), V(2.4, 0.8, 0.6)], curl=(0.15, 1.0))
    # between the keys, his hand rides the shared ankle path exactly
    for fr in range(38, 91, 2):
        sc.frame_set(fr); bpy.data.objects['tim_handR'].location = G2B(ank(fr) + V(0.04, 0.04, 0)); bpy.data.objects['tim_handR'].keyframe_insert('location', frame=fr)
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
