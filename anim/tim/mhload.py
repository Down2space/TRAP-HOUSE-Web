"""MakeHuman hm08 base mesh (CC0): load, apply targets, give body mesh + joints."""
import numpy as np, json
def load_obj(p):
    V, VT, F, FT, G = [], [], [], [], []
    g = None
    for ln in open(p):
        if ln.startswith('v '): V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('vt '): VT.append([float(x) for x in ln.split()[1:3]])
        elif ln.startswith('g '): g = ln.split()[1]
        elif ln.startswith('f '):
            ps = [x.split('/') for x in ln.split()[1:]]
            F.append([int(a[0]) - 1 for a in ps]); FT.append([int(a[1]) - 1 if len(a) > 1 and a[1] else -1 for a in ps]); G.append(g)
    return np.array(V), np.array(VT), F, FT, G
def load_target(p):
    idx, d = [], []
    for ln in open(p):
        if ln[0] in '#\n': continue
        a = ln.split(); idx.append(int(a[0])); d.append([float(x) for x in a[1:4]])
    return np.array(idx), np.array(d)
def build(targets):
    V, VT, F, FT, G = load_obj('/home/claude/mh/base.obj')
    for path, w in targets:
        i, d = load_target(path); V[i] += d * w
    return V, VT, F, FT, G
def joints(V):
    sk = json.load(open('/home/claude/mh/default.mhskel'))
    J = {k: V[v].mean(0) for k, v in sk['joints'].items()}
    out = {}
    for b, d in sk['bones'].items():
        out[b] = (J[d['head']], J[d['tail']], d.get('parent'))
    return out
