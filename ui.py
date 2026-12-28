# SPDX-License-Identifier: GPL-3.0-or-later

import bpy

from .calibrate import PhotoTool
from .camera import camera_background, camera_photo, photo_cameras


class PHOTO_PROJECTOR_PT_main(bpy.types.Panel):
    bl_label = "Photo Projector"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Photo Projector"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        cams = photo_cameras(scene)

        col = layout.column(align=True)
        for cam in cams:
            icon = "CHECKMARK" if cam.data.photo_projector.method else "IMAGE_DATA"
            row = col.row(align=True)
            row.operator("photo_projector.look", text=camera_photo(cam).name, icon=icon,
                         depress=cam == scene.camera).camera = cam.name
            row.operator("photo_projector.replace", text="", icon="FILE_FOLDER").camera = cam.name
            row.operator("photo_projector.remove", text="", icon="X").camera = cam.name
        col.enabled = not PhotoTool.running
        row = layout.row()
        row.enabled = not PhotoTool.running
        row.operator("photo_projector.add", icon="ADD")
        if not cams:
            return
        if scene.camera not in cams:
            layout.label(text="Choose a photo", icon="INFO")
            return

        bg = camera_background(scene.camera)
        col = layout.column(align=True)
        col.row(align=True).prop(bg, "display_depth", expand=True)
        col.prop(bg, "alpha", text="Opacity", slider=True)

        props = scene.camera.data.photo_projector
        box = layout.box()
        box.label(text="Find the Camera")
        self.tool(box, "photo_projector.perspective", "Set Perspective", "CAMERA_DATA")
        if PhotoTool.running == "photo_projector.perspective" or props.method == "LINES":
            box.prop(props, "mode", text="")
            if props.mode == "ONE":
                box.prop(props, "focal")
            box.prop(props, "height")
        if props.message:
            box.label(text=props.message, icon="ERROR")
        self.tool(box, "photo_projector.match", "Match to Model", "PINNED")

        box = layout.box()
        box.label(text="Texture")
        box.operator("photo_projector.project", icon="UV")
        if len(cams) > 1:
            box.operator("photo_projector.merge", icon="RENDERLAYERS")
            box.prop(scene.photo_projector, "collage")
            if scene.photo_projector.collage:
                box.prop(scene.photo_projector, "seed")

    def tool(self, layout, idname, text, icon):
        """A button that turns into Done while its tool is running"""
        running = PhotoTool.running == idname
        row = layout.row()
        row.enabled = running or not PhotoTool.running
        row.operator(idname, text="Done" if running else text, icon=icon, depress=running)
