"""RENT - the new Tim: the user's head (Tripo scan, decimated in Blender) on a MakeHuman body (CC0 hm08 base mesh,
adult male, average build), dressed in a stained undershirt, suspenders, work slacks and boots. Rigged to the game's
58-bone Tim skeleton (same names / order as before) with MakeHuman's own default skin weights mapped onto those bones.
Writes: models/tim.js + models/tim.json (glTF), models/tim_rig.json, and anim/rigs.json['tim'] for the Blender clips.
Game units here are the raw ones inside timscan's group (the game scales them by 1.053)."""
import sys, json, base64, io, numpy as np
from PIL import Image, ImageFilter
from scipy.spatial.transform import Rotation as Rr
from scipy.spatial import cKDTree
sys.path.insert(0, '/home/claude/mh'); from mhload import build, joints

import os; TINTK = float(os.environ.get("TINTK", "1"))
GS = 1.053; HEIGHT = 1.98 / GS                    # 6'6" in the game
LIFT = 0.035   # a longer neck than MakeHuman's: the body is scaled so the head on top still comes to HEIGHT
rng = np.random.default_rng(7)
def nz(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

# ------------------------------------------------------------------ body
V, VT, F, FT, G = build([('/home/claude/mh/caucasian-male-young.target', 0.7), ('/home/claude/mh/caucasian-male-old.target', 0.3)])
JM = joints(V)
V = V * 0.1
floor = V[[i for k, g in enumerate(G) if g == 'body' for i in F[k]]][:, 1].min()
top = V[[i for k, g in enumerate(G) if g == 'body' for i in F[k]]][:, 1].max()
k = (HEIGHT - LIFT) / (top - floor)
V[:, 1] -= floor; V *= k
JM = {b: ((h * 0.1 - [0, floor, 0]) * k, (t * 0.1 - [0, floor, 0]) * k, p) for b, (h, t, p) in JM.items()}
zc = JM['spine05'][0][2]; V[:, 2] -= zc; JM = {b: (h - [0, 0, zc], t - [0, 0, zc], p) for b, (h, t, p) in JM.items()}
J = lambda b, e=0: np.array(JM[b][e])

# the MakeHuman head is replaced: drop the body above the base of the neck (the new head's neck reaches down into the shirt collar)
neck_lo, neck_hi = J('neck01')[1], J('head')[1]
CUT = neck_lo + (neck_hi - neck_lo) * 0.66
def cut_y(z): return np.interp(z, [-0.06, 0.0, 0.09], [neck_hi - 0.01, neck_lo + 0.045, neck_lo + 0.008])   # under the chin at the front, up the nape at the back
bodyF = [kk for kk, g in enumerate(G) if g == 'body' and np.all(V[F[kk]][:, 1] < cut_y(V[F[kk]][:, 2]) + 0.004)]
# a clean cut edge: wherever the edge would pass through the same vertex twice (a pinch), put the faces round it back
_allbody = [kk for kk, g in enumerate(G) if g == 'body']
_byv = {}
for kk in _allbody:
    for v_ in F[kk]: _byv.setdefault(v_, []).append(kk)
for _it in range(10):
    _set = set(bodyF); _out = {}
    for kk in bodyF:
        q = F[kk]
        for i_ in range(len(q)): _out.setdefault((q[i_], q[(i_ + 1) % len(q)]), 0)
    _bd = [(u_, v_) for (u_, v_) in _out if (v_, u_) not in _out]
    from collections import Counter as _Cc
    _cnt = _Cc(u_ for u_, _ in _bd); _pin = [v_ for v_, c_ in _cnt.items() if c_ > 1]
    if not _pin: break
    for v_ in _pin:
        for kk in _byv[v_]:
            if kk not in _set and V[F[kk]][:, 1].min() < cut_y(V[F[kk]][:, 2]).max() + 0.03: bodyF.append(kk); _set.add(kk)
print('cut pinches fixed after', _it, 'passes')

# ------------------------------------------------------------------ head (aligned + placed)
hd = np.load('/home/claude/timhead/head_dec.npz'); HP = hd['P']; Htri = hd['tri']; Htl = hd['tl']; HUV = hd['UV']
R = (Rr.from_euler('x', -0.15) * Rr.from_euler('z', -0.25) * Rr.from_euler('y', -1.45)).as_matrix()
HP = (HP - [-0.017353, 0.07111, 0.035379]) @ R.T   # same centre the landmarks were measured with
CROWN, CHIN, MOUTH, COLLAR = 0.456, -0.40, -0.218, -0.415
XC = -0.028   # face centre (nose tip); the scan's neck sits off to one side
TILT = 0.09   # nod the head down a touch
mh_chin, mh_top = J('jaw', 1)[1], HEIGHT - LIFT
s_h = (mh_top - mh_chin) / (CROWN - CHIN)
# neck centre of the scan just under the chin vs the body's neck
nm = (HP[:, 1] > -0.43) & (HP[:, 1] < -0.39); ncen = HP[nm].mean(0)
_bv = V[[i for kk in bodyF for i in F[kk]]]; _ny = neck_lo - 0.005
bodyneck = _bv[(np.abs(_bv[:, 1] - _ny) < 0.012) & (np.abs(_bv[:, 0]) < 0.09)].mean(0)
print('neck lo/hi', round(neck_lo, 3), round(neck_hi, 3), 'CUT', round(CUT, 3), 'mh chin', round(float(J('jaw', 1)[1]), 3), 'bodyneck', bodyneck.round(3), 'neck03', J('neck03').round(3))
XSKULL = 0.012   # midway between his ears / jaw angles: the skull's centre line (his nose sits a little to one side of it)
PIV = np.array([XSKULL, CHIN + 0.05, ncen[2]])        # roughly the top of the neck, in scan units: the skull centred over the neck
RT = (Rr.from_euler('x', TILT) * Rr.from_euler('y', 0.045)).as_matrix()   # and square to the body (the scan is turned ~2.6 deg)
def headT(p):  # aligned scan units -> raw game units on the body
    q = (np.atleast_2d(p) - PIV) @ RT.T * s_h
    return q + [bodyneck[0], mh_top - (CROWN - PIV[1]) * s_h + LIFT, bodyneck[2]]
HPw = headT(HP)
Hloc = HP  # aligned scan units, for landmark tests
# keep the head down to just above the collar; below that the shirt (body) takes over
keepT = np.all(Hloc[Htri][:, :, 1] > COLLAR, axis=1)
# the mouth: open a slit between the lips so the jaw can part them
def mline(x): return MOUTH - 0.6 * (x / 0.09) ** 2 * 0.02
tc = Hloc[Htri].mean(1); tx = np.abs(tc[:, 0] - XC)
slit = (tx < 0.08) & (np.abs(tc[:, 1] - mline(tx)) < 0.0045) & (tc[:, 2] > 0.33)
keepT &= ~slit
_vuv = np.zeros((len(HP), 2)); _vuv[Htri.ravel()] = HUV[Htl.ravel()]
_img = np.asarray(Image.open('/home/claude/timhead/head_color_2k.png').convert('RGB')).astype(float) / 255
_C = _img[((1 - np.clip(_vuv[:, 1], 0, 1)) * 2047).astype(int), (np.clip(_vuv[:, 0], 0, 1) * 2047).astype(int)]
pale = (_C.min(1) > 0.45) & (_C.max(1) - _C.min(1) < 0.12)
keepT &= ~np.any((pale & (Hloc[:, 1] < -0.37) & (Hloc[:, 2] < 0.2))[Htri], axis=1)
def head_cut(z): return -0.352 - 0.19 * np.clip(z, -0.35, 0.32)      # under the chin at the front, up the nape at the back
keepT &= np.all((Hloc[:, 1] > head_cut(Hloc[:, 2]))[Htri], axis=1)
# fill any small holes the scan / decimation left (not the mouth slit, not the open neck)
from collections import Counter as _C
_E = _C()
for a_, b_, c_ in Htri[keepT]:
    for u_, v_ in ((a_, b_), (b_, c_), (c_, a_)): _E[(u_, v_)] += 1
_bd = {u_: v_ for (u_, v_) in _E if (v_, u_) not in _E}
_seen = set(); _newT = []; _newL = []
_vuv0 = {}
for t_, l_ in zip(Htri[keepT], Htl[keepT]):
    for c_ in range(3): _vuv0.setdefault(t_[c_], l_[c_])
for s0 in list(_bd):
    if s0 in _seen: continue
    lp = [s0]; _seen.add(s0); cur = _bd.get(s0)
    while cur is not None and cur != s0 and len(lp) < 40: lp.append(cur); _seen.add(cur); cur = _bd.get(cur)
    if cur != s0 or len(lp) > 14: continue
    if np.abs(Hloc[lp, 0] - XC).max() < 0.1 and np.abs(Hloc[lp, 1] - MOUTH).max() < 0.03: continue   # the mouth
    for k_ in range(1, len(lp) - 1): _newT.append((lp[0], lp[k_ + 1], lp[k_])); _newL.append((_vuv0[lp[0]], _vuv0[lp[k_ + 1]], _vuv0[lp[k_]]))
if _newT:
    Htri = np.vstack([Htri, np.array(_newT)]); Htl = np.vstack([Htl, np.array(_newL)]); keepT = np.concatenate([keepT, np.ones(len(_newT), bool)])
print('filled small holes with', len(_newT), 'triangles')
print('head scale', round(s_h, 4), 'slit faces', int(slit.sum()))

# ------------------------------------------------------------------ eyes (dark iris spots in the scan texture)
himg = Image.open('/home/claude/timhead/head_color_2k.png').convert('RGB')
HA = np.asarray(himg).astype(float) / 255
vuv = np.zeros((len(HP), 2)); vuv[Htri.ravel()] = HUV[Htl.ravel()]
Cv = HA[((1 - np.clip(vuv[:, 1], 0, 1)) * 2047).astype(int), (np.clip(vuv[:, 0], 0, 1) * 2047).astype(int)]
eyes = [headT([XC + sd * 0.095, 0.016, 0.285])[0] for sd in (-1, 1)]   # just behind the iris surface
print('eyes', np.round(eyes, 3))

# ------------------------------------------------------------------ skeleton (same 58 bones, names and order as before)
OLD = json.load(open('/home/claude/anim/rigs.json'))['tim']['names']
SIDE = {'R': 'L', 'L': 'R'}  # MakeHuman .L is at +x, which the game has always called R
P = {}
P['hips'] = J('spine05'); P['spine1'] = J('spine04'); P['spine2'] = J('spine03'); P['spine3'] = J('spine02'); P['chest'] = J('spine01')
P['upperChest'] = J('spine01') * 0.45 + J('neck01') * 0.55; P['neck1'] = J('neck01'); P['neck2'] = J('neck03')
P['head'] = headT([XSKULL, CHIN + 0.12, ncen[2] - 0.02])[0]
P['jaw'] = headT([XSKULL, MOUTH + 0.06, 0.05])[0]
P['ribs'] = J('spine01') * 0.6 + J('spine02') * 0.4 + [0, 0, 0.03]; P['belly'] = J('spine03') + [0, 0, 0.03]
FN = ['thumb', 'index', 'middle', 'ring', 'pinky']
for s in 'RL':
    m = SIDE[s]
    P['clav' + s] = J('clavicle.' + m); P['upper' + s] = J('upperarm01.' + m); P['fore' + s] = J('lowerarm01.' + m); P['hand' + s] = J('wrist.' + m)
    for f in range(5):
        for j in range(3): P[f'{FN[f]}{j + 1}{s}'] = J(f'finger{f + 1}-{j + 1}.' + m)
    P['thigh' + s] = J('upperleg01.' + m); P['shin' + s] = J('lowerleg01.' + m); P['foot' + s] = J('foot.' + m)
    P['toe' + s] = np.mean([J(f'toe{t}-1.' + m) for t in range(1, 6)], 0)
PAR = {'hips': None, 'spine1': 'hips', 'spine2': 'spine1', 'spine3': 'spine2', 'chest': 'spine3', 'upperChest': 'chest', 'neck1': 'upperChest',
       'neck2': 'neck1', 'head': 'neck2', 'jaw': 'head', 'ribs': 'chest', 'belly': 'spine2'}
for s in 'RL':
    PAR.update({'clav' + s: 'upperChest', 'upper' + s: 'clav' + s, 'fore' + s: 'upper' + s, 'hand' + s: 'fore' + s,
                'thigh' + s: 'hips', 'shin' + s: 'thigh' + s, 'foot' + s: 'shin' + s, 'toe' + s: 'foot' + s})
    for f in FN: PAR.update({f'{f}1{s}': 'hand' + s, f'{f}2{s}': f'{f}1{s}', f'{f}3{s}': f'{f}2{s}'})
assert set(OLD) == set(P), set(OLD) ^ set(P)
NAMES = OLD; BI = {n: i for i, n in enumerate(NAMES)}
bones = [[n, -1 if PAR[n] is None else BI[PAR[n]], [round(float(x), 4) for x in P[n]]] for n in NAMES]
for n, p, _ in bones: assert p < BI[n], n

# MakeHuman bones -> ours
def mh2ours(b):
    base, _, side = b.partition('.')
    s = SIDE.get(side.upper()[:1], '') if side else ''
    if base in ('spine05', 'root'): return 'hips'
    if base.startswith('pelvis'): return 'hips'
    if base == 'spine04': return 'spine1'
    if base == 'spine03': return 'spine2'
    if base == 'spine02': return 'spine3'
    if base in ('spine01', 'breast'): return 'chest'
    if base == 'neck01': return 'neck1'
    if base in ('neck02', 'neck03'): return 'neck2'
    if base in ('clavicle', 'shoulder01'): return 'clav' + s
    if base.startswith('upperarm'): return 'upper' + s
    if base.startswith('lowerarm'): return 'fore' + s
    if base in ('wrist',) or base.startswith('metacarpal'): return 'hand' + s
    if base.startswith('finger'):
        f, j = base[6:].split('-'); return f'{FN[int(f) - 1]}{j}{s}'
    if base.startswith('upperleg'): return 'thigh' + s
    if base.startswith('lowerleg'): return 'shin' + s
    if base == 'foot': return 'foot' + s
    if base.startswith('toe'): return 'toe' + s
    if base in ('jaw',) or base.startswith('tongue'): return 'jaw'
    return 'head'
WMH = json.load(open('/home/claude/mh/weights.json'))['weights']
NV0 = len(V); Wb = np.zeros((NV0, len(NAMES)))
for b, lst in WMH.items():
    o = BI[mh2ours(b)]
    for vi, w in lst: Wb[vi, o] += w

# ------------------------------------------------------------------ body vertices: classify (clothes) and shape
bv = sorted(set(i for kk in bodyF for i in F[kk])); bmap = {v: i for i, v in enumerate(bv)}
BP = V[bv].copy(); BW = Wb[bv]
def segd(p, a, b):
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1); return np.linalg.norm(p - (a + np.outer(t, ab)), axis=1), t
armw = sum(BW[:, BI[n + s]] for s in 'RL' for n in ('upper', 'fore', 'hand')) + sum(BW[:, BI[f'{f}{j}{s}']] for s in 'RL' for f in FN for j in (1, 2, 3))
foot_w = sum(BW[:, BI[n + s]] for s in 'RL' for n in ('foot', 'toe'))
ank_y = (P['footR'][1] + P['footL'][1]) / 2
waist_y = P['spine3'][1] * 0.15 + P['spine2'][1] * 0.85
sleeve = np.zeros(len(BP))   # 0..1 along the upper arm, from the shoulder
for s in 'RL':
    d_, t_ = segd(BP, P['upper' + s], P['fore' + s]); upw = BW[:, BI['upper' + s]] + BW[:, BI['clav' + s]]
    sleeve = np.maximum(sleeve, np.where((d_ < 0.10) & (upw > 0.05), 1 - t_, 0))
FIELDS = np.stack([armw, foot_w, sleeve], 1)
def classify(p, fl):
    """0 skin, 1 undershirt (crew neck, short sleeves), 2 slacks, 3 boots; from a point on the bare body and its weights"""
    y = p[:, 1]; aw, fw, sv = fl[:, 0], fl[:, 1], fl[:, 2]
    zf = p[:, 2] - P['neck1'][2]
    # a round crew neck hugging the base of his neck (a little lower at the front): only the neck itself is bare
    rn = np.hypot(p[:, 0] - bodyneck[0], (p[:, 2] - bodyneck[2]) * 1.15)
    bare = (y > P['neck1'][1] - 0.052 + 0.02 * sm(-0.02, -0.06, zf)) & (rn < 0.072 + 0.006 * sm(0.0, 0.06, zf))
    bare |= (y > P['neck1'][1] + 0.01) | ((y > P['neck1'][1] - 0.025) & (rn < 0.088))
    shirt = ((y > waist_y - 0.06) & (aw < 0.5) & ~bare) | (sv > 0.62)
    boots = (((fw > 0.45) & (y < ank_y + 0.02)) | (y < ank_y + 0.025)) & (aw < 0.3)
    pants = (y <= waist_y - 0.06 + 0.0001) & (aw < 0.3) & ~boots
    shirt &= ~boots
    return np.where(boots, 3, np.where(shirt, 1, np.where(pants, 2, 0)))
REGV = classify(BP, FIELDS); BP0 = BP.copy()
shirt, pants, boots = REGV == 1, REGV == 2, REGV == 3
# neighbours, for smoothing the clothed parts
tris_b = []
for kk in bodyF:
    q = [bmap[i] for i in F[kk]]; tris_b += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
tris_b = np.array(tris_b)
nb = [set() for _ in range(len(BP))]
for a, b, c in tris_b:
    nb[a] |= {b, c}; nb[b] |= {a, c}; nb[c] |= {a, b}
nbl = [np.array(sorted(x)) for x in nb]
def smooth(mask, it, lam, mu=None):
    ids = np.where(mask)[0]
    for _ in range(it):
        for f_ in ((lam,) if mu is None else (lam, mu)):
            avg = np.array([BP[nbl[i]].mean(0) for i in ids]); BP[ids] += (avg - BP[ids]) * f_
def normals():
    n = np.zeros_like(BP); fn = np.cross(BP[tris_b[:, 1]] - BP[tris_b[:, 0]], BP[tris_b[:, 2]] - BP[tris_b[:, 0]])
    for c in range(3): np.add.at(n, tris_b[:, c], fn)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
# boots: melt the toes into a boot shape, then puff it out; flat sole
bootzone = boots | ((foot_w > 0.2) & (armw < 0.3))
from scipy.spatial import ConvexHull
for s_ in 'RL':   # a boot: wrap each foot in its convex hull (no toes), keeping the sole flat
    sd = 1 if s_ == 'R' else -1
    ids = np.where(bootzone & (BP[:, 1] < ank_y + 0.035) & (BP[:, 0] * sd > 0))[0]
    hull = ConvexHull(BP[ids]); eq = hull.equations   # n.x + d <= 0 inside
    dist = BP[ids] @ eq[:, :3].T + eq[:, 3]; k_ = np.argmax(dist, 1)
    n_ = eq[k_, :3]; mvd = dist[np.arange(len(ids)), k_]; BP[ids] -= n_ * mvd[:, None]; print('boot', s_, len(ids), 'moved max', round(float(-mvd.min()), 4), 'ank_y', round(float(ank_y), 3))
    # rounded toe box: the front of the foot goes onto an ellipsoid cap
    Lf = J('foot.' + SIDE[s_]); tipf = J('toe3-1.' + SIDE[s_], 1)
    fd = nz([tipf[0] - Lf[0], 0, tipf[2] - Lf[2]]); lat = np.cross([0, 1, 0], fd)
    q = BP[ids]; uu = (q - Lf) @ fd; Lmax = uu.max(); vv = (q - Lf) @ lat
    c0 = Lf + fd * (Lmax - 0.085) + lat * np.median(vv); c0[1] = 0.0
    ax_ = np.array([0.085, 0.075, 0.052])   # along, up, across
    fr = uu > Lmax - 0.085
    d = q[fr] - c0; lu, ly, lv = d @ fd, d[:, 1], d @ lat
    r = np.sqrt((lu / ax_[0]) ** 2 + (np.maximum(ly, 0) / ax_[1]) ** 2 + (lv / ax_[2]) ** 2) + 1e-9
    lu, ly, lv = lu / r, np.where(ly > 0, ly / r, ly), lv / r
    BP[ids[fr]] = c0 + np.outer(lu, fd) + np.outer(ly, [0, 1, 0]) + np.outer(lv, lat)
    tm = np.zeros(len(BP), bool); tm[ids[uu > Lmax - 0.12]] = True; smooth(tm, 25, 0.5)
smooth(bootzone & (BP[:, 1] < ank_y + 0.05), 12, 0.6, -0.62)
BP += normals() * np.where(bootzone, 0.013, 0)[:, None]
BP[bootzone, 1] = np.maximum(BP[bootzone, 1], 0.0) ; BP[bootzone & (BP[:, 1] < 0.018), 1] = 0.0
# slacks: soften the muscle shapes and let them hang loose
smooth(pants, 6, 0.5, -0.52)
for s_ in 'RL':   # hang straight: push each trouser leg out towards a cylinder round the leg
    a_, b_ = P['thigh' + s_], P['foot' + s_]; side = (BP[:, 0] * (1 if s_ == 'R' else -1) > 0) & pants & (BP[:, 1] < P['thigh' + s_][1] - 0.04)
    d_, t_ = segd(BP[side], a_, b_); ax = a_ + np.outer(t_, b_ - a_); rv = BP[side] - ax
    rt = 0.088 - 0.03 * t_; want = np.maximum(d_, rt * 0.97 + d_ * 0.03)
    BP[side] = ax + rv * ((d_ + (want - d_) * 0.8) / np.maximum(d_, 1e-6))[:, None]
smooth(pants, 3, 0.5, -0.52)
BP += normals() * np.where(pants, 0.008, 0)[:, None]
# shirt: a little proud, softened
smooth(shirt & (sleeve < 0.5), 2, 0.4)
BP += normals() * np.where(shirt, 0.007, 0)[:, None]
print('regions: shirt', shirt.sum(), 'pants', pants.sum(), 'boots', boots.sum(), 'skin', (REGV == 0).sum())

# ------------------------------------------------------------------ head weights
hv = sorted(set(Htri[keepT].ravel())); hmap = {v: i for i, v in enumerate(hv)}
Hp = HPw[hv].copy(); Hl = Hloc[hv]; HW = np.zeros((len(hv), len(NAMES)))
# a real neck: thicken the top of the body's neck (sides and back most) so it isn't a thin stalk under the skull
_ny0 = neck_lo - 0.10
_dx = BP[:, 0] - bodyneck[0]; _dz = BP[:, 2] - bodyneck[2]; _rn = np.hypot(_dx, _dz)
_nm = (BP[:, 1] > _ny0) & (_rn < 0.13) & (armw < 0.2)
_back = sm(0.02, -0.06, _dz)                       # 1 behind the neck's centre, 0 in front
_k = sm(_ny0, neck_lo + 0.02, BP[:, 1]) * (1 - sm(0.07, 0.13, _rn))
_f = 1 + (0.02 + 0.16 * _back) * _k * sm(0.06, -0.01, _dz)
BP[_nm, 0] = bodyneck[0] + _dx[_nm] * _f[_nm]; BP[_nm, 2] = bodyneck[2] + _dz[_nm] * _f[_nm]
# and the back of the neck comes out to meet the base of his skull, instead of leaving a deep scoop under it
_kb = sm(_ny0 + 0.02, neck_lo + 0.05, BP[:, 1]) * sm(0.0, -0.05, _dz) * (1 - sm(0.08, 0.14, _rn))
BP[_nm, 2] -= 0.04 * _kb[_nm]
# ---- clean side profile of the neck: no double chin under the jaw, no lump at the back
def _profile(Pts, side, ys):
    m = np.abs(Pts[:, 0] - bodyneck[0]) < 0.025; out = []
    for y_ in ys:
        s_ = m & (np.abs(Pts[:, 1] - y_) < 0.008)
        out.append((Pts[s_, 2].max() if side > 0 else Pts[s_, 2].min()) if s_.sum() else np.nan)
    return np.array(out)
_ys = np.arange(1.50, 1.80, 0.01); _all = np.vstack([Hp, BP[(REGV == 0) | (BP[:, 1] > 1.5)]])
_fr = _profile(_all, 1, _ys); _bk = _profile(_all, -1, _ys)
_ok = ~np.isnan(_fr); _fr = np.interp(_ys, _ys[_ok], _fr[_ok]); _ok = ~np.isnan(_bk); _bk = np.interp(_ys, _ys[_ok], _bk[_ok])
_cz = bodyneck[2]
# targets: chin bottom -> a short receding under-chin plane -> a straight throat to the collar; a smooth, slightly hollow back of the neck
_ych = 1.69
_fz_t = np.interp(_ys, [1.50, 1.57, 1.655, _ych, 1.80], [9, 0.086, 0.095, np.interp(_ych, _ys, _fr), 9])
_bz_t = np.interp(_ys, [1.50, 1.56, 1.63, 1.70, 1.74, 1.80], [-9, np.interp(1.56, _ys, _bk), -0.064, -0.068, np.interp(1.74, _ys, _bk), -9])
def _reshape(Pts, mask):
    y_ = Pts[:, 1]; dz = Pts[:, 2] - _cz
    fcur = np.interp(y_, _ys, _fr) - _cz; ftar = np.interp(y_, _ys, _fz_t) - _cz
    bcur = np.interp(y_, _ys, _bk) - _cz; btar = np.interp(y_, _ys, _bz_t) - _cz
    kf = np.where((dz > 0) & (fcur > 0.01), np.clip(ftar / np.maximum(fcur, 1e-3), 0.55, 1.0), 1.0)
    kb = np.where((dz < 0) & (bcur < -0.01), np.clip(btar / np.minimum(bcur, -1e-3), 0.8, 1.25), 1.0)
    wy = sm(1.52, 1.56, y_) * (1 - sm(1.72, 1.75, y_))
    k = 1 + (np.where(dz > 0, kf, kb) - 1) * wy * mask
    Pts[:, 2] = _cz + dz * k
_hm = sm(head_cut(Hl[:, 2]) + 0.10, head_cut(Hl[:, 2]) + 0.04, Hl[:, 1]) * (1 - sm(0.36, 0.42, Hl[:, 2]))   # the head's lower edge all round (nape too), never the chin's front face        # head: only below the jaw line, never the chin's front face
_reshape(Hp, _hm)
_bm = (((REGV == 0) | (BP[:, 1] > neck_lo - 0.1)) & (armw < 0.2) & (np.hypot(BP[:, 0] - bodyneck[0], BP[:, 2] - bodyneck[2]) < 0.13)).astype(float)
_reshape(BP, _bm)
# ---- the seam: find the open edge round the bottom of his neck (head) and round the top of the body's neck
def loops_of(tri_):
    from collections import Counter, defaultdict
    E = Counter()
    for a, b, c in tri_:
        for u, v in ((a, b), (b, c), (c, a)): E[(u, v)] += 1
    bd = [(u, v) for (u, v) in E if (v, u) not in E]          # directed boundary edges
    nxt = defaultdict(list)
    for u, v in bd: nxt[u].append(v)
    used = set(); out = []
    for u0, v0 in bd:
        if (u0, v0) in used: continue
        loop = [u0]; used.add((u0, v0)); cur = v0
        while cur != u0 and len(loop) < 5000:
            loop.append(cur); cands = [w for w in nxt[cur] if (cur, w) not in used]
            if not cands: break
            used.add((cur, cands[0])); cur = cands[0]
        out.append(loop)
    return out
hloc_tri = np.vectorize(hmap.get)(Htri[keepT])
# smooth the scan's lumpy, stepped surface under the jaw and down the neck (keeps the face itself untouched)
_nbh = [set() for _ in range(len(hv))]
for a_, b_, c_ in hloc_tri: _nbh[a_] |= {b_, c_}; _nbh[b_] |= {a_, c_}; _nbh[c_] |= {a_, b_}
_nbh = [np.array(sorted(x)) for x in _nbh]
_top_ = np.interp(Hl[:, 2], [-0.4, 0.05, 0.2, 0.27, 0.32, 0.5], [-0.2, -0.205, -0.25, -0.325, -0.338, -0.338])
_wz = sm(_top_ + 0.07, _top_ - 0.01, Hl[:, 1])          # 1 in the smooth zone, fading to 0 well above it: no crease where it stops
_ids = np.where(_wz > 0)[0]; _wi = _wz[_ids][:, None]
for _ in range(20):
    for f_ in (0.55, -0.57):
        avg = np.array([Hp[_nbh[i]].mean(0) if len(_nbh[i]) else Hp[i] for i in _ids]); Hp[_ids] += (avg - Hp[_ids]) * f_ * _wi
hl_loops = [l for l in loops_of(hloc_tri) if Hl[l, 1].mean() < -0.3]
HLOOP = max(hl_loops, key=len)
bl_loops = [l for l in loops_of(tris_b) if BP[l, 1].mean() > neck_lo - 0.06 and np.abs(BP[l, 0]).mean() < 0.12]
BLOOP = max(bl_loops, key=len)
print('seam loops: head', len(HLOOP), 'body', len(BLOOP))
# even out the body's cut edge (MakeHuman's quads leave it saw-toothed) and the skin just under it
_bl = np.array(BLOOP)
for _ in range(25):
    BP[_bl] = BP[_bl] * 0.5 + (np.roll(BP[_bl], 1, 0) + np.roll(BP[_bl], -1, 0)) * 0.25
_band = np.zeros(len(BP), bool); _band[_bl] = True
for _ in range(3):
    _nx = _band.copy()
    for i in np.where(_band)[0]: _nx[nbl[i]] = True
    _band = _nx & (REGV == 0)
_band[_bl] = False
smooth(_band, 10, 0.5, -0.52)
NCX, NCZ = BP[BLOOP][:, 0].mean(), BP[BLOOP][:, 2].mean()
def ang(p): return np.arctan2(-(p[:, 0] - NCX), -(p[:, 2] - NCZ))   # 0 at the back of the neck, so the wrap-round is out of sight
def ordered(loop, pos):
    loop = list(loop); th = np.unwrap(ang(pos[loop]))
    if th[-1] < th[0]: loop = loop[::-1]; th = np.unwrap(ang(pos[loop]))
    k = int(np.argmin(np.mod(ang(pos[loop]), 2 * np.pi))); loop = loop[k:] + loop[:k]
    th = np.unwrap(ang(pos[loop])); th = th - th[0] + np.mod(ang(pos[loop[:1]]), 2 * np.pi)[0]
    th = np.maximum.accumulate(th)                       # never step backwards
    return loop, th
HLOOP, HTH = ordered(HLOOP, Hp); BLOOP, BTH = ordered(BLOOP, BP)
th0 = min(HTH[0], BTH[0])
print('seam spans', round(HTH[-1] - HTH[0], 2), round(BTH[-1] - BTH[0], 2))
# the under-jaw / neck part of the head gets a smooth tone instead of the patchy scan; its top edge takes the scan's own colour
_hl = Hloc[hv][hloc_tri]
def under_top(z): return np.interp(z, [-0.4, 0.05, 0.2, 0.27, 0.32, 0.5], [-0.2, -0.205, -0.25, -0.325, -0.338, -0.338])   # top edge of the smooth neck zone
UNDER_T = np.all(_hl[:, :, 1] < under_top(_hl[:, :, 2]), axis=1)
_in_u = np.zeros(len(hv), bool); _in_u[hloc_tri[UNDER_T].ravel()] = True
_in_n = np.zeros(len(hv), bool); _in_n[hloc_tri[~UNDER_T].ravel()] = True
EDGE = np.where(_in_u & _in_n)[0]
_hc = np.array([Cv[hv[i]] for i in EDGE]); _eth = np.mod(ang(Hp[EDGE]) - th0, 2 * np.pi)
NB = 64; bins = (_eth / (2 * np.pi) * NB).astype(int) % NB
ring = np.zeros((NB, 3)); cnt = np.zeros(NB)
for b_, c_ in zip(bins, _hc): ring[b_] += c_; cnt[b_] += 1
okb = cnt > 0
for b_ in np.where(okb)[0]: ring[b_] = np.median(_hc[bins == b_], 0)
ring[okb] = ring[okb] * 0.55 + np.median(_hc, 0) * 0.45     # tame the scan's highlights and shadows
for c in range(3): ring[:, c] = np.interp(np.arange(NB), np.where(okb)[0], ring[okb, c], period=NB)
for _ in range(6): ring = (np.roll(ring, 1, 0) + 2 * ring + np.roll(ring, -1, 0)) / 4
RING0 = ring.copy()
RING_AVG = np.median(_hc, 0)
print('ring avg', (RING_AVG*255).astype(int), 'ring min/max lum', (_hc.mean(1).min()*255).astype(int), (_hc.mean(1).max()*255).astype(int))
# neck: blend down into neck2 / neck1 below the chin
yb = Hl[:, 1]; tneck = sm(-0.43, -0.33, yb)
HW[:, BI['head']] = tneck; HW[:, BI['neck2']] = (1 - tneck) * 0.75; HW[:, BI['neck1']] = (1 - tneck) * 0.25
# lower jaw: below the mouth line, in front of the hinge, above the throat
xr = np.abs(Hl[:, 0] - XC)
jw = (1 - sm(mline(xr) - 0.004, mline(xr) + 0.004, yb)) * sm(-0.06, 0.12, Hl[:, 2]) * (1 - sm(0.22, 0.27, xr)) * sm(-0.47, -0.38, yb)
jw *= (Hl[:, 2] > 0.05) | (yb > -0.3)
mv = np.minimum(jw, HW[:, BI['head']] + HW[:, BI['neck2']] * 0.5)
take_h = np.minimum(mv, HW[:, BI['head']]); HW[:, BI['head']] -= take_h; HW[:, BI['neck2']] -= np.minimum(mv - take_h, HW[:, BI['neck2']]); HW[:, BI['jaw']] += mv
print('jaw verts', int((HW[:, BI['jaw']] > 0.5).sum()))

# ------------------------------------------------------------------ mouth bag (dark, behind the lips, half on the jaw)
u, v_ = np.meshgrid(np.linspace(0, 2 * np.pi, 18), np.linspace(0.15, np.pi - 0.15, 10))
bx = np.sin(v_) * np.cos(u) * 0.052; by = np.cos(v_) * 0.045; bz = np.sin(v_) * np.sin(u) * 0.05
BG = headT(np.stack([bx, by, bz], -1).reshape(-1, 3) + [XC, MOUTH, 0.33])
nu, nvv = 18, 10; bag_tri = []
for i in range(nvv - 1):
    for j in range(nu - 1):
        a = i * nu + j; bag_tri += [(a, a + nu, a + 1), (a + 1, a + nu, a + nu + 1)]
bag_tri = np.array(bag_tri); bag_lower = by.ravel() < 0
BGW = np.zeros((len(BG), len(NAMES))); BGW[:, BI['head']] = np.where(bag_lower, 0, 1); BGW[:, BI['jaw']] = np.where(bag_lower, 1, 0)

# ------------------------------------------------------------------ texture atlas: [ head 1024 | body 1024 ] x 1024
TW = 1024
atlas = Image.new('RGB', (2 * TW, TW))
HEADTEX = np.asarray(himg.resize((TW, TW), Image.LANCZOS)).astype(float) / 255
# skin tone sampled from his neck in the scan
nk = (Hl[:, 1] > -0.16) & (Hl[:, 1] < -0.04) & (np.abs(Hl[:, 0] - XC) > 0.10) & (np.abs(Hl[:, 0] - XC) < 0.18) & (Hl[:, 2] > 0.2)   # his cheeks
HAIR = np.array([33, 32, 30]) / 255; _cheek = np.median(Cv[np.array(hv)[nk]], 0); skin_rgb = _cheek * 0.9; ring[:] = skin_rgb * 0.95; print('skin', (skin_rgb * 255).astype(int))   # the skin at the edge of his neck in the scan: neck, arms and hands all match it
RING_AVG = skin_rgb * 0.95   # the neck below the seam (a touch of shade under the jaw)
# body UVs (MakeHuman's own layout), per corner -> raster each triangle, colour each texel from its 3D spot
body_tri_corners = []
for kk in bodyF:
    q = F[kk]; t = FT[kk]
    for a, b, c in ((0, 1, 2), (0, 2, 3)): body_tri_corners.append(((q[a], t[a]), (q[b], t[b]), (q[c], t[c])))
VTb = VT.copy()
buf = np.zeros((TW, TW, 3)); cov = np.zeros((TW, TW), bool); pos3 = np.zeros((TW, TW, 3)); reg = np.zeros((TW, TW), int)
for (va, ta), (vb, tb), (vc, tc_) in body_tri_corners:
    A, B_, C_ = VTb[ta] * TW, VTb[tb] * TW, VTb[tc_] * TW
    xs = [A[0], B_[0], C_[0]]; ys = [A[1], B_[1], C_[1]]
    x0, x1 = int(np.floor(min(xs))), int(np.ceil(max(xs))); y0, y1 = int(np.floor(min(ys))), int(np.ceil(max(ys)))
    X, Y = np.meshgrid(np.arange(max(0, x0), min(TW, x1 + 1)) + 0.5, np.arange(max(0, y0), min(TW, y1 + 1)) + 0.5)
    det = (B_[1] - C_[1]) * (A[0] - C_[0]) + (C_[0] - B_[0]) * (A[1] - C_[1])
    if abs(det) < 1e-9: continue
    l1 = ((B_[1] - C_[1]) * (X - C_[0]) + (C_[0] - B_[0]) * (Y - C_[1])) / det; l2 = ((C_[1] - A[1]) * (X - C_[0]) + (A[0] - C_[0]) * (Y - C_[1])) / det; l3 = 1 - l1 - l2
    ins = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
    if not ins.any(): continue
    ia, ib, ic = bmap[va], bmap[vb], bmap[vc]
    L = np.stack([l1[ins], l2[ins], l3[ins]], 1)
    pp0 = L @ np.stack([BP0[ia], BP0[ib], BP0[ic]]); pp = L @ np.stack([BP[ia], BP[ib], BP[ic]])
    rr = classify(pp0, L @ np.stack([FIELDS[ia], FIELDS[ib], FIELDS[ic]]))
    py_ = (TW - 1 - (Y[ins] - 0.5)).astype(int); px_ = (X[ins] - 0.5).astype(int)
    pos3[py_, px_] = pp; reg[py_, px_] = rr; cov[py_, px_] = True
# colours
def noise(p, f, seed):
    g = np.random.default_rng(seed); out = np.zeros(len(p))
    for k_ in range(4):
        d = nz(g.normal(size=3)); ph = g.uniform(0, 6.28, 3); fr = f * (1.9 ** k_)
        out += np.sin(p @ d * fr + ph[0]) * np.sin(p @ nz(g.normal(size=3)) * fr * 1.3 + ph[1]) / (1.6 ** k_)
    return out
idx = np.where(cov); p = pos3[idx]; r = reg[idx]; col = np.zeros((len(p), 3))
n1 = noise(p, 18, 1); n2 = noise(p, 55, 2); n3 = noise(p, 9, 3)
# skin
_n4 = noise(p[r == 0], 140, 9)
col[r == 0] = skin_rgb * (0.92 + 0.07 * n2[r == 0, None] + 0.035 * _n4[:, None]) + np.array([0.035, -0.008, -0.015]) * n1[r == 0, None]
_ps = p[r == 0]; _tn = sm(neck_lo - 0.16, neck_lo - 0.02, _ps[:, 1]) * (1 - sm(0.10, 0.16, np.abs(_ps[:, 0])))
col[r == 0] = col[r == 0] * (1 - _tn[:, None]) + (RING_AVG * (0.97 + 0.04 * n2[r == 0, None])) * _tn[:, None]
# undershirt: dingy white, sweat-yellow under the arms and round the collar, grime and old stains
sh = r == 1; ps = p[sh]
base = np.array([0.80, 0.77, 0.69]) * (0.95 + 0.04 * n2[sh, None])
stain = np.clip(n1[sh] * 0.7 + n3[sh] * 0.6 - 0.35, 0, 1)[:, None]
pit = np.zeros(sh.sum())
for s_, sd in (('R', 1), ('L', -1)): pit = np.maximum(pit, np.exp(-np.sum((ps - (P['upper' + s_] + [-0.05 * sd, -0.08, 0])) ** 2, 1) / 0.004))
coll = np.exp(-((ps[:, 1] - (P['neck1'][1] - 0.03)) ** 2) / 0.0012)
c = base * (1 - stain * 0.35) + stain * np.array([0.55, 0.45, 0.30]) * 0.35
c = c * (1 - pit[:, None] * 0.25) + pit[:, None] * np.array([0.62, 0.55, 0.30]) * 0.25
c = c * (1 - coll[:, None] * 0.2) + coll[:, None] * np.array([0.55, 0.48, 0.36]) * 0.2
# grease smears on the belly
belly = np.exp(-np.sum(((ps - P['spine2']) * [1, 1.4, 0]) ** 2, 1) / 0.01) * (ps[:, 2] > P['spine2'][2])
c *= (1 - 0.25 * belly[:, None] * np.clip(n3[sh, None] + 0.4, 0, 1))
# suspenders: two dark straps, front: shoulder -> waistband over the chest; back: crossing in an X between the shoulder blades
sx = np.abs(ps[:, 0]); frontside = ps[:, 2] > P['spine2'][2] - 0.02
yt = (ps[:, 1] - waist_y) / (P['clavR'][1] - waist_y)
cx_front = 0.085 + 0.025 * yt; cx_back = 0.015 + 0.11 * np.clip(yt, 0, 1)
strap = np.where(frontside, np.abs(sx - cx_front) < 0.019, np.abs(sx - cx_back) < 0.017) & (ps[:, 1] > waist_y) & (ps[:, 1] < P['clavR'][1] + 0.06)
over = (np.abs(sx - 0.12) < 0.02) & (ps[:, 1] > P['clavR'][1] - 0.04)
strap |= over & (sx < 0.16)
sc_ = np.array([0.10, 0.09, 0.09]) * (0.9 + 0.1 * n2[sh, None])
c = np.where(strap[:, None], sc_, c)
# buttons / clips where the straps meet the waistband
col[sh] = c
# slacks: dark worn grey-brown, dusty at the knees and cuffs, a belt-line band
pa_ = r == 2; pp_ = p[pa_]
c = np.array([0.20, 0.18, 0.16]) * (0.9 + 0.08 * n2[pa_, None] + 0.05 * n1[pa_, None])
for s_ in 'RL':
    kd = np.exp(-np.sum((pp_ - P['shin' + s_] - [0, 0, 0.05]) ** 2, 1) / 0.006)
    c = c * (1 - kd[:, None] * 0.4) + kd[:, None] * np.array([0.38, 0.33, 0.26]) * 0.4
cuff = sm(ank_y + 0.18, ank_y + 0.08, pp_[:, 1]); c = c * (1 - cuff[:, None] * 0.3) + cuff[:, None] * np.array([0.32, 0.28, 0.22]) * 0.3
band = np.abs(pp_[:, 1] - (waist_y - 0.02)) < 0.022; c = np.where(band[:, None], np.array([0.12, 0.08, 0.05]), c)
col[pa_] = c
# boots: scuffed brown leather, black sole
bo = r == 3; pb_ = p[bo]
c = np.array([0.24, 0.15, 0.08]) * (0.85 + 0.15 * n2[bo, None]) + np.clip(n1[bo, None] - 0.5, 0, 1) * 0.15
c = np.where((pb_[:, 1] < 0.022)[:, None], np.array([0.05, 0.045, 0.04]), c)
col[bo] = c
buf[idx] = np.clip(col, 0, 1)
bimg = Image.fromarray((buf * 255).astype(np.uint8))
# bleed the colours past the UV island edges
m = Image.fromarray((cov * 255).astype(np.uint8))
for _ in range(6):
    g = bimg.filter(ImageFilter.MaxFilter(3)); bimg = Image.composite(bimg, g, m); m = m.filter(ImageFilter.MaxFilter(3))
free = None
for yy in range(0, TW - 24, 8):
    for xx in range(0, TW - 48, 8):
        if not cov[yy:yy + 24, xx:xx + 48].any(): free = (yy, xx); break
    if free: break
SW_ = {'teeth': (0.78, 0.72, 0.58), 'mouth': (0.36, 0.11, 0.10), 'gum': (0.50, 0.18, 0.17)}
bimg_a = np.asarray(bimg).copy(); SWUV = {}
for k_, (nm_, colr) in enumerate(SW_.items()):
    yy, xx = free[0], free[1] + k_ * 16; bimg_a[yy:yy + 16, xx:xx + 16] = (np.array(colr) * 255).astype(np.uint8)
    SWUV[nm_] = [0.5 + (xx + 8) / TW * 0.5, 1 - (yy + 8) / TW]
free2 = None
for yy in range(0, TW - 24, 8):
    for xx in range(0, TW - NB - 4, 8):
        if not cov[yy:yy + 20, xx:xx + NB + 4].any() and not (free and yy < free[0] + 24 + 48 and yy + 20 + 48 > free[0] and xx < free[1] + 56 + 64 and xx + NB + 4 + 64 > free[1]) and not cov[max(0, yy - 16):yy + 36, max(0, xx - 16):xx + NB + 20].any(): free2 = (yy, xx); break
    if free2: break
GY, GX = free2
print('swatches: mouth at', free, 'seam at', free2)
for rr in range(16):
    t_ = sm(0, 15, rr)
    for cc in range(NB + 2):
        _cs = ring[cc % NB] * (1 - t_) + RING_AVG * t_
        _th_ = (cc % NB) / NB * 2 * np.pi; _ad = min(_th_, 2 * np.pi - _th_)          # angle from the back of the neck
        _row = (rr - 1.5) / 13.0
        _edge = 0.74 + 0.05 * np.sin(cc * 2.3) + 0.03 * np.sin(cc * 5.7)              # a ragged, natural hairline
        _hw = (1 - sm(0.75, 1.35, _ad)) * (1 - sm(_edge - 0.1, _edge, _row))
        _cs = _cs * (1 - _hw) + HAIR * _hw
        bimg_a[GY + rr, GX + cc] = (np.clip(_cs, 0, 1) * 255).astype(np.uint8)
        if os.environ.get('DBG') and rr >= 8: bimg_a[GY + rr, GX + cc] = (0, 255, 0)
        if os.environ.get('DBG') and rr < 8: bimg_a[GY + rr, GX + cc] = (255, 0, 255)
def seam_uv(theta, row):   # theta unwrapped (0 .. 2pi + a bit), row 0 head .. 1 body
    u = GX + 1.0 + np.clip((theta - 0) / (2 * np.pi), 0, 1.0) * (NB - 0.5); v = GY + 1.5 + row * 13
    return [0.5 + u / TW * 0.5, 1 - v / TW]
bimg = Image.fromarray(bimg_a)
atlas.paste(bimg, (TW, 0))
# head texels near the bottom of the neck ease toward the seam colour
_ht = Htri[keepT]; _htl = Htl[keepT]; _lowm = np.ones(len(_ht), bool); hcov = np.zeros((TW, TW), bool)
HT2 = HEADTEX.copy(); wsum = np.zeros((TW, TW)); tgt = np.zeros((TW, TW, 3))
for t_, tl_ in zip(_ht[_lowm], _htl[_lowm]):
    A, B_, C_ = HUV[tl_[0]] * TW, HUV[tl_[1]] * TW, HUV[tl_[2]] * TW
    x0, x1 = int(np.floor(min(A[0], B_[0], C_[0]))), int(np.ceil(max(A[0], B_[0], C_[0]))); y0, y1 = int(np.floor(min(A[1], B_[1], C_[1]))), int(np.ceil(max(A[1], B_[1], C_[1])))
    X, Y = np.meshgrid(np.arange(max(0, x0), min(TW, x1 + 1)) + 0.5, np.arange(max(0, y0), min(TW, y1 + 1)) + 0.5)
    det = (B_[1] - C_[1]) * (A[0] - C_[0]) + (C_[0] - B_[0]) * (A[1] - C_[1])
    if abs(det) < 1e-9: continue
    l1 = ((B_[1] - C_[1]) * (X - C_[0]) + (C_[0] - B_[0]) * (Y - C_[1])) / det; l2 = ((C_[1] - A[1]) * (X - C_[0]) + (A[0] - C_[0]) * (Y - C_[1])) / det; l3 = 1 - l1 - l2
    ins = (l1 >= -0.05) & (l2 >= -0.05) & (l3 >= -0.05)
    if not ins.any(): continue
    yv = l1[ins] * Hloc[t_[0], 1] + l2[ins] * Hloc[t_[1], 1] + l3[ins] * Hloc[t_[2], 1]
    zv = l1[ins] * Hloc[t_[0], 2] + l2[ins] * Hloc[t_[1], 2] + l3[ins] * Hloc[t_[2], 2]
    # under the jaw (behind the chin) the whole neck eases to one even tone; the chin and face keep the scan
    # a band just above the smooth neck zone fades into the neck colour at that angle
    w_ = sm(under_top(zv) + 0.07, under_top(zv) - 0.01, yv)
    xw = l1[ins] * Hp[hmap[t_[0]], 0] + l2[ins] * Hp[hmap[t_[1]], 0] + l3[ins] * Hp[hmap[t_[2]], 0]
    zw = l1[ins] * Hp[hmap[t_[0]], 2] + l2[ins] * Hp[hmap[t_[1]], 2] + l3[ins] * Hp[hmap[t_[2]], 2]
    thv = np.mod(np.arctan2(-(xw - NCX), -(zw - NCZ)) - th0, 2 * np.pi) / (2 * np.pi) * NB
    py_ = (TW - 1 - (Y[ins] - 0.5)).astype(int); px_ = (X[ins] - 0.5).astype(int); hcov[py_, px_] = True
    i0_ = np.floor(thv).astype(int) % NB; f_ = (thv - np.floor(thv))[:, None]; _tc = ring[i0_] * (1 - f_) + ring[(i0_ + 1) % NB] * f_
    _ad2 = np.minimum(thv, NB - thv) / NB * 2 * np.pi; _hw2 = (1 - sm(0.75, 1.35, _ad2))[:, None]
    tgt[py_, px_] = _tc * (1 - _hw2) + HAIR * _hw2
    wsum[py_, px_] = np.maximum(wsum[py_, px_], w_)
# the colour to ease toward: the seam's top row at that texel's angle is close enough to the ring average
# bleed the scan's texture islands outward so edge texels never pick up background
print('tint: covered texels', int(hcov.sum()), 'wsum>0.5', int((wsum > 0.5).sum()))
ws = np.asarray(Image.fromarray((wsum * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(float) / 255
grain = (np.random.default_rng(3).normal(size=(TW, TW)) * 0.015)[:, :, None]
ws = ws * TINTK
ws = np.maximum(ws, wsum)
# low-frequency swap: the scan's fine skin detail stays, its broad colour (patches, shirt bits, dark shading) becomes his face tone
_lo = np.asarray(Image.fromarray((np.clip(HT2, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))).astype(float) / 255
_detail = np.clip(HT2 - _lo, -0.025, 0.05)
_pale = (HT2.min(2) > 0.5) | ((HT2[:, :, 2] > HT2[:, :, 0]) & (HT2.mean(2) < 0.45))     # shirt white / suspender blue: no skin detail there
_detail[_pale] = 0
HT2 = HT2 * (1 - ws[:, :, None]) + (tgt + _detail + grain) * ws[:, :, None]
# pad every texture island of the head outward with its own edge colour (nearest texel), so filtering never pulls in the dark gaps
from scipy.ndimage import distance_transform_edt, binary_erosion
_core = binary_erosion(hcov, iterations=1)
_d, (_iy, _ix) = distance_transform_edt(~_core, return_indices=True)
_fill = ~_core
HT2[_fill] = HT2[_iy[_fill], _ix[_fill]]
atlas.paste(Image.fromarray((np.clip(HT2, 0, 1) * 255).astype(np.uint8)), (0, 0))
atlas.save('/home/claude/timhead/tim2_atlas.jpg', quality=88)

# ------------------------------------------------------------------ assemble one mesh (vertex per position+uv)
verts, uvs, wts, tris = [], [], [], []
def add_part(pos, uv_per_corner, corner_vid, W_):
    """corner_vid: (T,3) vertex ids into pos; uv_per_corner: (T,3,2)"""
    key = {}; base = len(verts)
    for t in range(len(corner_vid)):
        tri = []
        for c in range(3):
            vid = corner_vid[t, c]; uv = uv_per_corner[t, c]; kk = (vid, round(float(uv[0]), 5), round(float(uv[1]), 5))
            if kk not in key: key[kk] = len(verts); verts.append(pos[vid]); uvs.append(uv); wts.append(W_[vid])
            tri.append(key[kk])
        tris.append(tri)
# head (atlas left half)
ht = Htri[keepT]; htl = Htl[keepT]
hcv = np.vectorize(hmap.get)(ht); huv = HUV[htl] * [0.5, 1]
# under the jaw and down the neck: one smooth skin tone (the seam's gradient), not the scan's patchy texture there
under_t = UNDER_T; _hl = Hloc[ht]
_th = np.mod(ang(Hp[hcv[under_t].ravel()]).reshape(-1, 3) - th0, 2 * np.pi)
_wrap = _th.max(1) - _th.min(1) > np.pi; _th[_wrap] = np.where(_th[_wrap] < np.pi, _th[_wrap] + 2 * np.pi, _th[_wrap])
_yy = _hl[under_t][:, :, 1]; _zz = _hl[under_t][:, :, 2]
_top = under_top(_zz); _row = np.clip((_top - _yy) / np.maximum(_top - head_cut(_zz), 0.02), 0, 1) * 0.55
pass   # (they keep the scan's own UVs; the texture there is re-toned above)
print('head tris re-skinned under the jaw', int(under_t.sum()))
add_part(Hp, huv, hcv, HW)
# body (atlas right half); MakeHuman UVs are bottom-up like glTF's flipped v
bt = np.array([[bmap[a], bmap[b], bmap[c]] for (a, _), (b, _), (c, _) in body_tri_corners])
buv = np.array([[VT[ta], VT[tb], VT[tc_]] for (_, ta), (_, tb), (_, tc_) in body_tri_corners]) * [0.5, 1] + [0.5, 0]
# the seam strip: head edge -> 4 eased rings -> body edge, so the neck runs on smoothly
SP_ = []; SW__ = []; SUVk = []
def sp_add(p_, w_, uv_): SP_.append(np.asarray(p_, float)); SW__.append(w_); SUVk.append(uv_); return len(SP_) - 1
th0 = min(HTH[0], BTH[0])
def resample(pos, th, W_, M):
    t = th - th0; T = np.linspace(t[0], t[0] + 2 * np.pi, M + 1)[:-1]
    tt = np.concatenate([t, [t[0] + 2 * np.pi]]); pp = np.vstack([pos, pos[:1]]); ww = np.vstack([W_, W_[:1]])
    P_ = np.stack([np.interp(T, tt, pp[:, c]) for c in range(3)], 1); Wr = np.stack([np.interp(T, tt, ww[:, c]) for c in range(ww.shape[1])], 1)
    return T, P_, Wr
M = 64
Th_h, Ph, Wh = resample(Hp[HLOOP], HTH, HW[HLOOP], M)
Th_b, Pb, Wb_ = resample(BP[BLOOP], BTH, BW[BLOOP], M)
# match by angle (both start at their own first sample; shift body samples to the head's angles)
Pb = np.stack([np.interp(Th_h, np.concatenate([Th_b, [Th_b[0] + 2 * np.pi]]), np.vstack([Pb, Pb[:1]])[:, c], period=2 * np.pi) for c in range(3)], 1)
Wb_ = np.stack([np.interp(Th_h, np.concatenate([Th_b, [Th_b[0] + 2 * np.pi]]), np.vstack([Wb_, Wb_[:1]])[:, c], period=2 * np.pi) for c in range(Wb_.shape[1])], 1)
NR = 4; rows = []
cen_h = Ph.mean(0); cen_b = Pb.mean(0)
for r_ in range(1, NR + 1):
    t_ = r_ / (NR + 1); e_ = t_ * t_ * (3 - 2 * t_)
    c_ = cen_h * (1 - t_) + cen_b * t_
    # radius and height eased between the two edges, round the line joining their centres
    rh = Ph - cen_h; rb = Pb - cen_b
    pr = c_ + rh * (1 - e_) + rb * e_
    pr[:, 1] = Ph[:, 1] * (1 - t_) + Pb[:, 1] * t_
    rows.append([sp_add(pr[k], Wh[k] * (1 - t_) + Wb_[k] * t_, seam_uv(Th_h[k], 0.55 + 0.45 * t_)) for k in range(M)] + [None])
for row in rows: row[-1] = sp_add(SP_[row[0]], SW__[row[0]], seam_uv(Th_h[0] + 2 * np.pi, 0.55 + 0.45 * (rows.index(row) + 1) / (NR + 1)))
st = []
def zip_(A, B):   # A, B: lists of (theta, id) closed (last = first + 2pi)
    i = j = 0
    while i < len(A) - 1 or j < len(B) - 1:
        if j >= len(B) - 1 or (i < len(A) - 1 and A[i + 1][0] <= B[j + 1][0]): st.append((A[i][1], B[j][1], A[i + 1][1])); i += 1
        else: st.append((A[i][1], B[j][1], B[j + 1][1])); j += 1
Hs = [(HTH[i] - th0, sp_add(Hp[HLOOP[i]], HW[HLOOP[i]], seam_uv(HTH[i] - th0, 0.55))) for i in range(len(HLOOP))]
Hs.append((HTH[0] - th0 + 2 * np.pi, sp_add(Hp[HLOOP[0]], HW[HLOOP[0]], seam_uv(HTH[0] - th0 + 2 * np.pi, 0.55))))
Bs = [(BTH[i] - th0, sp_add(BP[BLOOP[i]], BW[BLOOP[i]], seam_uv(BTH[i] - th0, 1))) for i in range(len(BLOOP))]
Bs.append((BTH[0] - th0 + 2 * np.pi, sp_add(BP[BLOOP[0]], BW[BLOOP[0]], seam_uv(BTH[0] - th0 + 2 * np.pi, 1))))
ring_l = lambda row: [(Th_h[k], row[k]) for k in range(M)] + [(Th_h[0] + 2 * np.pi, row[-1])]
zip_(Hs, ring_l(rows[0]))
for a_, b_ in zip(rows[:-1], rows[1:]): zip_(ring_l(a_), ring_l(b_))
zip_(ring_l(rows[-1]), Bs)
SPa = np.array(SP_); st = np.array(st)
fn_ = np.cross(SPa[st[:, 1]] - SPa[st[:, 0]], SPa[st[:, 2]] - SPa[st[:, 0]]); cen_ = SPa[st].mean(1)
radial = cen_ - SPa.mean(0); radial[:, 1] = 0
if np.median(np.sum(fn_ * radial, 1)) < 0: st = st[:, [0, 2, 1]]   # the zipper winds every triangle the same way: flip all or none
add_part(SPa, np.array([[SUVk[v] for v in t_] for t_ in st]), st, np.array(SW__))
print('seam strip tris', len(st))
# boots: their own clean shapes; the bare feet inside them are dropped
hide = np.all((bootzone & (BP0[:, 1] < ank_y + 0.05))[bt], axis=1)
add_part(BP, buv[~hide], bt[~hide], BW)
brown = np.argwhere(cov & (reg == 3) & (pos3[:, :, 1] > 0.03)); cb = buf[brown[:, 0], brown[:, 1]]; by_, bx_ = brown[np.argmin(np.abs(cb - [0.26, 0.16, 0.08]).sum(1))]
UVB = [0.5 + (bx_ + 0.5) / TW * 0.5, 1 - (by_ + 0.5) / TW]
blk = np.argwhere(cov & (reg == 3) & (pos3[:, :, 1] < 0.02)); ky, kx = blk[0]
UVS = [0.5 + (kx + 0.5) / TW * 0.5, 1 - (ky + 0.5) / TW]
for s_ in 'RL':
    m_ = SIDE[s_]; heel = J('foot.' + m_).copy(); tip = J('toe3-1.' + m_, 1).copy()
    fd = nz([tip[0] - heel[0], 0, tip[2] - heel[2]]); lat = np.cross([0, 1, 0], fd)
    L0 = -0.045; L1 = (tip - heel) @ fd + 0.03
    NU, NA = 26, 20; pts = []; wts_ = []
    for i in range(NU):
        t = i / (NU - 1); u = L0 + (L1 - L0) * t
        e = np.sin(np.pi * t) ** 0.35                                      # rounded heel and toe
        w = (0.040 + 0.018 * sm(0.0, 0.65, t) - 0.006 * sm(0.75, 1.0, t)) * e
        top = (ank_y + 0.03) * (1 - sm(0.25, 0.85, t)) + 0.062 * sm(0.25, 0.85, t)
        top = 0.018 + (top - 0.018) * e
        for j in range(NA):
            a = 2 * np.pi * j / NA; ca, sa = np.cos(a), np.sin(a)
            sx = np.sign(ca) * abs(ca) ** 0.6; sy = np.sign(sa) * abs(sa) ** 0.6     # boxy superellipse
            yy = top / 2 + sy * top / 2; yy = max(yy, 0.0)
            p_ = heel * [1, 0, 1] + fd * u + lat * (sx * w) + np.array([0, yy, 0])
            pts.append(p_)
            wt = np.zeros(len(NAMES)); tw_ = sm(0.62, 0.8, t); wt[BI['foot' + s_]] = 1 - tw_; wt[BI['toe' + s_]] = tw_; wts_.append(wt)
    # shaft round the ankle
    c_ = J('foot.' + m_); NS = 6
    base_i = len(pts)
    for i in range(NS):
        yy = 0.05 + (ank_y + 0.085 - 0.05) * i / (NS - 1)
        for j in range(NA):
            a = 2 * np.pi * j / NA
            r_ = np.array([0.052, 0.058]) * (1 + 0.08 * (1 - i / (NS - 1)))
            p_ = np.array([c_[0], yy, c_[2] - 0.005]) + lat * np.cos(a) * r_[0] + fd * np.sin(a) * r_[1]
            pts.append(p_); wt = np.zeros(len(NAMES)); k2 = sm(ank_y - 0.01, ank_y + 0.08, yy); wt[BI['foot' + s_]] = 1 - k2; wt[BI['shin' + s_]] = k2; wts_.append(wt)
    pts = np.array(pts); wts_ = np.array(wts_); tri_ = []; uvc = []
    def grid(r0, nr, closed_rows=False):
        for i in range(nr - 1):
            for j in range(NA):
                a, b_, c, d = r0 + i * NA + j, r0 + i * NA + (j + 1) % NA, r0 + (i + 1) * NA + j, r0 + (i + 1) * NA + (j + 1) % NA
                tri_.extend([(a, c, b_), (b_, c, d)])
    grid(0, NU); grid(base_i, NS)
    # caps at heel and toe
    for row, rev in ((0, True), (NU - 1, False)):
        cidx = len(pts); pts = np.vstack([pts, pts[row * NA:(row + 1) * NA].mean(0)]); wts_ = np.vstack([wts_, wts_[row * NA]])
        for j in range(NA):
            a, b_ = row * NA + j, row * NA + (j + 1) % NA
            tri_.append((cidx, a, b_) if rev else (cidx, b_, a))
    tri_ = np.array(tri_)
    # outward winding check
    cen = pts.mean(0); fn_ = np.cross(pts[tri_[:, 1]] - pts[tri_[:, 0]], pts[tri_[:, 2]] - pts[tri_[:, 0]])
    if np.mean(np.sum(fn_ * (pts[tri_].mean(1) - cen), 1)) < 0: tri_ = tri_[:, [0, 2, 1]]
    uv_ = np.array([[UVS if pts[v][1] < 0.012 else UVB for v in t_] for t_ in tri_])
    add_part(pts, uv_, tri_, wts_)
# mouth bag: a dark spot of the atlas (body region, black sole texel)
# teeth along the front of the bag (upper row on the head, lower on the jaw), the rest dark red
loc_bag = np.stack([bx, by, bz], -1).reshape(-1, 3)
front_ = (loc_bag[:, 2] > 0.03) & (np.abs(loc_bag[:, 1]) < 0.028) & (np.abs(loc_bag[:, 0]) < 0.04)
bag_uv = np.array([[SWUV['teeth'] if front_[v] else SWUV['mouth'] for v in t_] for t_ in bag_tri])
add_part(BG, bag_uv, bag_tri, BGW)
verts = np.array(verts, np.float32); uvs = np.array(uvs, np.float32); wts = np.array(wts); tris = np.array(tris, np.uint32)
# close any tiny holes left where the pieces meet (by position), e.g. where the neck seam's ring closes on itself
from collections import Counter as _C2
_k = np.round(verts / 1e-5).astype(np.int64); _, _inv = np.unique(_k, axis=0, return_inverse=True); _inv = _inv.ravel()
_rep = {}
for i_, m_ in enumerate(_inv): _rep.setdefault(m_, i_)
_E = _C2()
for a_, b_, c_ in _inv[tris]:
    for u_, v_ in ((a_, b_), (b_, c_), (c_, a_)): _E[(u_, v_)] += 1
_bd = {}
for (u_, v_) in _E:
    if (v_, u_) not in _E: _bd[u_] = v_
_seen = set(); _fill = []
for s0 in list(_bd):
    if s0 in _seen: continue
    lp = [s0]; _seen.add(s0); cur = _bd.get(s0)
    while cur is not None and cur != s0 and len(lp) < 12: lp.append(cur); _seen.add(cur); cur = _bd.get(cur)
    if cur != s0 or len(lp) > 6: continue
    pp = verts[[_rep[m_] for m_ in lp]]
    if pp[:, 1].mean() < 1.4: continue                                  # only up at the neck / head
    for k_ in range(1, len(lp) - 1): _fill.append((_rep[lp[0]], _rep[lp[k_ + 1]], _rep[lp[k_]]))
if _fill: tris = np.vstack([tris, np.array(_fill, np.uint32)])
print('closed tiny holes with', len(_fill), 'triangles')
# the back of the neck: smooth away the chiselled facets (front left as it is)
_k = np.round(verts / 1e-5).astype(np.int64); _, _inv = np.unique(_k, axis=0, return_inverse=True); _inv = _inv.ravel()
_U = np.zeros((_inv.max() + 1, 3)); _U[_inv] = verts
_nbu = [set() for _ in range(len(_U))]
for a_, b_, c_ in _inv[tris]: _nbu[a_] |= {b_, c_}; _nbu[b_] |= {a_, c_}; _nbu[c_] |= {a_, b_}
_dzu = _U[:, 2] - bodyneck[2]; _rnu = np.hypot(_U[:, 0] - bodyneck[0], _dzu)
_wu = sm(1.50, 1.55, _U[:, 1]) * (1 - sm(1.72, 1.77, _U[:, 1])) * (1 - sm(0.12, 0.16, _rnu)) * sm(0.03, -0.02, _dzu)
_idu = np.where(_wu > 0.01)[0]; _wcol = _wu[_idu][:, None]; _nbl_u = [np.array(sorted(_nbu[i])) for i in _idu]
for _ in range(12):
    for f_ in (0.5, -0.52):
        _avg = np.array([_U[n_].mean(0) for n_ in _nbl_u]); _U[_idu] += (_avg - _U[_idu]) * f_ * _wcol
verts = _U[_inv].astype(np.float32)
# glTF uv: v down from the top of the image
uv_gl = np.stack([uvs[:, 0], 1 - uvs[:, 1]], 1).astype(np.float32)
# smooth normals over shared positions
key = np.round(verts / 1e-5).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
fnn = np.cross(verts[tris[:, 1]] - verts[tris[:, 0]], verts[tris[:, 2]] - verts[tris[:, 0]])
acc = np.zeros((inv.max() + 1, 3))
for c in range(3): np.add.at(acc, inv[tris[:, c]], fnn)
nrm = acc[inv]; nrm = (nrm / (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12)).astype(np.float32)
print('mesh verts', len(verts), 'tris', len(tris))

# ------------------------------------------------------------------ skin weights: top 4, bytes
NV = len(verts); SI = np.zeros((NV, 4), np.uint8); SW = np.zeros((NV, 4), np.uint8)
o = np.argsort(-wts, 1)[:, :4]; w = np.take_along_axis(wts, o, 1); w = np.where(w > 0.004, w, 0); t = w.sum(1, keepdims=True); t[t == 0] = 1; w /= t
q = np.round(w * 255).astype(int); q[:, 0] += 255 - q.sum(1); SI[:] = o; SW[:] = q
print('unweighted', int((wts.sum(1) < 0.5).sum()))

# ------------------------------------------------------------------ rig metadata (what timscan reads)
arms, legs, fingers = {}, {}, {}
for s in 'RL':
    sh, el, wr = P['upper' + s], P['fore' + s], P['hand' + s]
    knuck = np.mean([P[f'{f}1{s}'] for f in FN[1:]], 0); hdir = nz(knuck - wr)
    lat = nz(P['pinky1' + s] - P['index1' + s]); pn = nz(np.cross(hdir, lat))
    # palm faces the thigh in the A pose: towards -x on the +x side
    if pn[0] * (1 if s == 'R' else -1) > 0: pn = -pn
    arms[s] = dict(sh=[round(float(x), 4) for x in sh], el=[round(float(x), 4) for x in el], wr=[round(float(x), 4) for x in wr], hdir=hdir.round(4).tolist(), palm=pn.round(4).tolist(), knuck=knuck.round(4).tolist())
    fl = []
    for f in FN:
        Jf = [P[f'{f}{j}{s}'] for j in (1, 2, 3)]; tip = Jf[2] + (Jf[2] - Jf[1]) * 0.8
        axes = [nz(np.cross(nz((Jf[j + 1] if j < 2 else tip) - Jf[j]), pn)).round(4).tolist() for j in range(3)]
        fl.append(dict(b=[BI[f'{f}{j}{s}'] for j in (1, 2, 3)], axes=axes))
    fingers[s] = fl
    m = SIDE[s]; ball = P['toe' + s].copy(); ball[1] = 0.03
    heel = J('foot.' + m); tipf = J('toe3-1.' + m, 1)
    fdir = nz([tipf[0] - heel[0], 0, tipf[2] - heel[2]])
    legs[s] = dict(hip=P['thigh' + s].round(4).tolist(), knee=P['shin' + s].round(4).tolist(), ank=P['foot' + s].round(4).tolist(), ball=ball.round(4).tolist(), fdir=fdir.round(4).tolist())
B = {n: BI[n] for n in NAMES}
for s in 'RL': B['up' + s] = BI['upper' + s]
eyes_rel = [((e - P['head'])).round(4).tolist() for e in eyes]
rig = dict(v=2, hunch=0.2, n=NV, bones=bones, arms=arms, legs=legs, fingers=fingers, B=B, eyes=eyes_rel, gz=0.0,
           idx=base64.b64encode(SI.tobytes()).decode(), w=base64.b64encode(SW.tobytes()).decode())
json.dump(rig, open('/home/claude/traphouse/models/tim_rig.json', 'w'), separators=(',', ':'))

# ------------------------------------------------------------------ glTF (embedded buffer + jpeg)
jb = open('/home/claude/timhead/tim2_atlas.jpg', 'rb').read()
blobs = [tris.ravel().astype(np.uint32).tobytes(), verts.tobytes(), nrm.tobytes(), uv_gl.tobytes(), jb]
offs = []; o_ = 0; data = b''
for bl in blobs:
    pad = (-len(data)) % 4; data += b'\0' * pad; offs.append(len(data)); data += bl
gl = {'asset': {'version': '2.0', 'generator': 'RENT build_tim2.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'tim'}],
      'buffers': [{'byteLength': len(data), 'uri': 'data:application/octet-stream;base64,' + base64.b64encode(data).decode()}],
      'bufferViews': [{'buffer': 0, 'byteOffset': offs[0], 'byteLength': len(blobs[0]), 'target': 34963},
                      {'buffer': 0, 'byteOffset': offs[1], 'byteLength': len(blobs[1]), 'target': 34962},
                      {'buffer': 0, 'byteOffset': offs[2], 'byteLength': len(blobs[2]), 'target': 34962},
                      {'buffer': 0, 'byteOffset': offs[3], 'byteLength': len(blobs[3]), 'target': 34962},
                      {'buffer': 0, 'byteOffset': offs[4], 'byteLength': len(blobs[4])}],
      'accessors': [{'bufferView': 0, 'componentType': 5125, 'count': int(tris.size), 'type': 'SCALAR'},
                    {'bufferView': 1, 'componentType': 5126, 'count': NV, 'type': 'VEC3', 'min': verts.min(0).tolist(), 'max': verts.max(0).tolist()},
                    {'bufferView': 2, 'componentType': 5126, 'count': NV, 'type': 'VEC3'},
                    {'bufferView': 3, 'componentType': 5126, 'count': NV, 'type': 'VEC2'}],
      'images': [{'bufferView': 4, 'mimeType': 'image/jpeg'}], 'samplers': [{'magFilter': 9729, 'minFilter': 9987}], 'textures': [{'source': 0, 'sampler': 0}],
      'materials': [{'name': 'tim', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0.0, 'roughnessFactor': 0.82}, 'doubleSided': False}],
      'meshes': [{'name': 'tim', 'primitives': [{'attributes': {'POSITION': 1, 'NORMAL': 2, 'TEXCOORD_0': 3}, 'indices': 0, 'material': 0}]}]}
gs = json.dumps(gl, separators=(',', ':'))
open('/home/claude/traphouse/models/tim.json', 'w').write(gs)
open('/home/claude/traphouse/models/tim.js', 'w').write('/* Tim (head scan on a MakeHuman body, dressed and rigged in anim/build_tim2.py) packed into the page, so he is there from the first frame. */\n'
    'window.TH_MODELS = window.TH_MODELS || {};\nTH_MODELS.tim = ' + json.dumps(gs) + ';\nTH_MODELS.timRig = ' + json.dumps(rig, separators=(',', ':')) + ';\n')
# for the Blender rigs (anim/build_rigs.py)
RJ = json.load(open('/home/claude/anim/rigs.json'))
loc = [list(np.array(pos) - (np.array(bones[p][2]) if p >= 0 else 0)) for n, p, pos in bones]
RJ['tim'].update(names=NAMES, par=[p for _, p, _ in bones], pos=[[float(x) for x in l] for l in loc], quat=[[0, 0, 0, 1]] * len(NAMES),
                 gScale=[GS] * 3, gPos=[0, 0, 0], position=verts.ravel().round(5).tolist(), normal=nrm.ravel().round(4).tolist(),
                 uv=uv_gl.ravel().round(5).tolist(), skinIndex=SI.ravel().tolist(), skinWeight=(SW.ravel() / 255).round(4).tolist(), index=tris.ravel().tolist(),
                 tex='data:image/jpeg;base64,' + base64.b64encode(jb).decode())
json.dump(RJ, open('/home/claude/anim/rigs.json', 'w'))
print('tim.js MB', round(len(gs) / 1e6, 2), 'rig KB', round(len(json.dumps(rig)) / 1024))
