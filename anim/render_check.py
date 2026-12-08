import bpy, sys, math
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
blend, out = argv[0], argv[1]
frames = [int(f) for f in argv[2].split(',')] if len(argv) > 2 else [1]
cams = argv[3] if len(argv) > 3 else 'front'
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'TEXTURE'
sc.render.resolution_x, sc.render.resolution_y = 640, 480
sc.render.film_transparent = False
sc.world = sc.world or bpy.data.worlds.new('w')
def cam(loc, look):
    c = bpy.data.objects.get('chk_cam')
    if not c:
        c = bpy.data.objects.new('chk_cam', bpy.data.cameras.new('chk_cam')); sc.collection.objects.link(c)
    c.location = loc; d = (Vector(look) - Vector(loc)); c.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); sc.camera = c; c.data.lens = 28
VIEWS = {'front': ((0.6, -3.2, 1.0), (0.6, 0, 0.8)), 'side': ((3.6, 0.3, 0.9), (0.4, 0.3, 0.3)), 'low': ((2.6, -1.6, 0.6), (0.2, 0.2, 0.25)), 'close': ((2.0, -1.4, 0.7), (0.3, 0.0, 0.3)), 'top': ((0.6, -0.1, 2.6), (0.3, -0.1, 0)), 'front2': ((2.3, 0.0, 0.5), (0.0, 0.0, 0.35)), 'wide': ((4.2, -3.2, 1.7), (0.8, -0.5, 0.5)), 'wide2': ((3.2, 2.6, 1.4), (0.8, -0.4, 0.4))}
for f in frames:
    sc.frame_set(f)
    for v in cams.split('+'):
        cam(*VIEWS[v]); sc.render.filepath = '%s_%s_%03d.png' % (out, v, f); bpy.ops.render.render(write_still=True)
