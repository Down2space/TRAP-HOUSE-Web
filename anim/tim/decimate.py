import bpy, numpy as np
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath='/home/claude/timhead/head_plain.glb', merge_vertices=True)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
import bmesh
bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(ob.data); bm.free()
print('welded verts', len(ob.data.vertices))
m = ob.modifiers.new('d', 'DECIMATE'); m.ratio = 24000 / len(ob.data.polygons); m.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier='d')
me = ob.data; me.calc_loop_triangles()
print('faces', len(me.polygons), 'verts', len(me.vertices))
# per-corner arrays (positions in glTF/game axes: x, z, -y), uv
uvl = me.uv_layers.active.data
P = np.array([v.co[:] for v in me.vertices]); P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)
tri = np.array([t.vertices[:] for t in me.loop_triangles]); tl = np.array([t.loops[:] for t in me.loop_triangles])
UV = np.array([uvl[i].uv[:] for i in range(len(uvl))])
np.savez('/home/claude/timhead/head_dec.npz', P=P, tri=tri, tl=tl, UV=UV)
for im in bpy.data.images:
    if im.name.startswith('Color'):
        im.scale(2048, 2048); im.filepath_raw = '/home/claude/timhead/head_color_2k.png'; im.file_format = 'PNG'; im.save()
print('saved')
