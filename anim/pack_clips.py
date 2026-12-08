import json, re
# the game reads bones by its own index; Blender saves them in hierarchy order, so put them back by name
src = open('/home/claude/anim/build_rigs.py').read(); i = src.index('DN = '); ns = {}
exec(src[i:src.index("assert len(DN) == 63")], ns); GAME = {'dylan': ns['DN'], 'tim': json.load(open('/home/claude/anim/rigs.json'))['tim']['names']}
H=open('/home/claude/traphouse/models/clips.js').read()
head=H[:H.find('TH_MODELS.clips')]
def flat(a):
    out=[]
    for x in a:
        if isinstance(x,list): out+=flat(x)
        else: out.append(round(x,4)+0.0)
    return out
C={}
for n in ['crawlIn','crawlOut','pullOut']:
    d=json.load(open('clip_%s.json'%n)); o={'fps':d['fps'],'frames':d['frames']}
    for who in ('dylan','tim'):
        if who in d:
            w=d[who]; G=GAME[who]; assert sorted(G)==sorted(w['bones']), who
            ix=[w['bones'].index(nm) for nm in G]; w['q']=[[row[j] for j in ix] for row in w['q']]
            o[who]={'n':len(w['bones']),'q':flat(w['q']),'hips':flat(w['hips']),'curl':flat(w['curl']) if 'curl' in w else []}
    C[n]=o
open('/home/claude/traphouse/models/clips.js','w').write(head+'TH_MODELS.clips = '+json.dumps(C,separators=(',',':'))+';\n')
for n,o in C.items(): print(n,o['frames'],{k:(v['n'],len(v['q']),len(v['hips']),len(v['curl'])) for k,v in o.items() if isinstance(v,dict)})
