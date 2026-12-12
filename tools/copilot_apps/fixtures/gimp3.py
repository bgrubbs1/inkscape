"""Synthetic GIMP 3 edit/save/reopen/export acceptance recipe."""
import json
import os
from pathlib import Path
import gi
gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gimp, Gegl, Gio

out = Path(os.environ["CREATIVE_OUTPUT_DIR"])
image = Gimp.Image.new(160, 120, Gimp.ImageBaseType.RGB)
layer = Gimp.Layer.new(image, "Copilot acceptance", 160, 120, Gimp.ImageType.RGB_IMAGE, 100, Gimp.LayerMode.NORMAL)
image.insert_layer(layer, None, 0)
Gimp.context_set_foreground(Gegl.Color.new("#186ee1"))
layer.fill(Gimp.FillType.FOREGROUND)
assert Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, image, Gio.File.new_for_path(str(out / "project.xcf")), None)
reopened = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(str(out / "project.xcf")))
assert (reopened.get_width(), reopened.get_height()) == (160, 120)
assert Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, reopened, Gio.File.new_for_path(str(out / "preview.png")), None)
(out / "acceptance.json").write_text(json.dumps({"reopened": True, "width": 160, "height": 120}))
reopened.delete()
image.delete()
