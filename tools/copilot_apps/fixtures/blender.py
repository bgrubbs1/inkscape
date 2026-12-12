"""Synthetic Blender edit/save/reopen/render acceptance recipe."""
import json
import os
from pathlib import Path
import bpy

out = Path(os.environ["CREATIVE_OUTPUT_DIR"])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2)
cube = bpy.context.object
cube.name = "CopilotAcceptanceCube"
cube.scale = (2, 1, 0.5)
bpy.context.view_layer.update()
assert tuple(round(float(v), 4) for v in cube.dimensions) == (4, 2, 1)
bpy.ops.object.camera_add(location=(7, -7, 6))
camera = bpy.context.object
from mathutils import Vector
camera.rotation_euler = (Vector((0, 0, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = camera
bpy.ops.object.light_add(type="AREA", location=(3, -4, 7))
bpy.context.object.data.energy = 800
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 4
scene.render.resolution_x = 128
scene.render.resolution_y = 96
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(out / "preview.png")
bpy.ops.wm.save_as_mainfile(filepath=str(out / "project.blend"))
bpy.ops.wm.open_mainfile(filepath=str(out / "project.blend"))
dimensions = list(bpy.data.objects["CopilotAcceptanceCube"].dimensions)
assert [round(v, 4) for v in dimensions] == [4, 2, 1]
bpy.ops.render.render(write_still=True)
(out / "acceptance.json").write_text(json.dumps({"reopened": True, "dimensions": dimensions}))
