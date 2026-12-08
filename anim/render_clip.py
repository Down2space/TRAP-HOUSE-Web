import bpy, sys
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]; blend, out, cam_loc, cam_look = a[0], a[1], [float(v) for v in a[2].split(',')], [float(v) for v in a[3].split(',')]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'TEXTURE'
sc.display.shading.show_shadows = True; sc.render.resolution_x, sc.render.resolution_y = 960, 540
for o in bpy.data.objects:
    if o.type == 'EMPTY': o.hide_render = True
c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); c.data.lens = 30
c.location = cam_loc; c.rotation_euler = (Vector(cam_look) - Vector(cam_loc)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = c
sc.render.filepath = out; sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(animation=True)
