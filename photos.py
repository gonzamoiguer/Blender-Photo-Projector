# SPDX-License-Identifier: GPL-3.0-or-later

import math

import bpy

from .camera import camera_background, camera_photo, photo_cameras, show_photo_size


def look_through(context, cam):
    context.scene.camera = cam
    show_photo_size(context.scene, camera_photo(cam))
    if context.area and context.area.type == "VIEW_3D":
        context.space_data.region_3d.view_perspective = "CAMERA"


class PhotoFile:
    """Shared by the operators that open a photo"""
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")
    filter_image: bpy.props.BoolProperty(default=True, options={"HIDDEN"})
    filter_folder: bpy.props.BoolProperty(default=True, options={"HIDDEN"})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def load(self):
        try:
            img = bpy.data.images.load(self.filepath, check_existing=True)
        except RuntimeError as e:
            self.report({"ERROR"}, str(e))
            return None
        if not img.size[0]:
            self.report({"ERROR"}, "Blender can't read this image")
            return None
        return img


def camera_name(img):
    return "Photo " + bpy.path.display_name_from_filepath(img.filepath)


class PHOTO_PROJECTOR_OT_add(PhotoFile, bpy.types.Operator):
    """Add a photo with its own camera"""
    bl_idname = "photo_projector.add"
    bl_label = "Add Photo"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        scene = context.scene
        img = self.load()
        if not img:
            return {"CANCELLED"}
        others = photo_cameras(scene)
        name = camera_name(img)
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        cam.location = (0, -6, 1.6)
        cam.rotation_euler = (math.pi / 2, 0, 0)
        cam.data.lens = 26
        if others:
            previous = scene.camera if scene.camera in others else others[-1]
            cam.matrix_world = previous.matrix_world
            cam.data.lens = previous.data.lens
            cam.data.photo_projector.focal = previous.data.photo_projector.focal
        scene.collection.objects.link(cam)
        bg = cam.data.background_images.new()
        bg.image = img
        bg.alpha = 1.0
        cam.data.show_background_images = True

        # Keep the angle the user is looking from: it is the starting point for Match to Model
        view = context.space_data.region_3d if context.area and context.area.type == "VIEW_3D" else None
        if others and view and view.view_perspective != "CAMERA":
            cam.matrix_world = view.view_matrix.inverted()
        look_through(context, cam)
        return {"FINISHED"}


class PHOTO_PROJECTOR_OT_look(bpy.types.Operator):
    """Look through this photo's camera and work on it"""
    bl_idname = "photo_projector.look"
    bl_label = "Use Photo"
    bl_options = {"REGISTER", "UNDO"}
    camera: bpy.props.StringProperty()

    def execute(self, context):
        cam = context.scene.objects.get(self.camera)
        if not camera_photo(cam):
            return {"CANCELLED"}
        look_through(context, cam)
        return {"FINISHED"}


class PHOTO_PROJECTOR_OT_replace(PhotoFile, bpy.types.Operator):
    """Use another image here. The camera, lines and pins stay as they are"""
    bl_idname = "photo_projector.replace"
    bl_label = "Replace Photo"
    bl_options = {"REGISTER", "UNDO"}
    camera: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        cam = context.scene.objects.get(self.camera)
        bg = camera_background(cam)
        img = self.load() if bg else None
        if not img:
            return {"CANCELLED"}
        bg.image = img
        cam.name = cam.data.name = camera_name(img)
        look_through(context, cam)
        return {"FINISHED"}


class PHOTO_PROJECTOR_OT_remove(bpy.types.Operator):
    """Remove this photo and its camera. Faces that already show it keep it"""
    bl_idname = "photo_projector.remove"
    bl_label = "Remove Photo"
    bl_options = {"REGISTER", "UNDO"}
    camera: bpy.props.StringProperty()

    def execute(self, context):
        scene = context.scene
        cam = scene.objects.get(self.camera)
        if not camera_photo(cam):
            return {"CANCELLED"}
        current = cam == scene.camera
        bpy.data.cameras.remove(cam.data)  # also removes the object
        others = photo_cameras(scene)
        if current and others:
            look_through(context, others[-1])
        elif current and context.area and context.area.type == "VIEW_3D":
            context.space_data.region_3d.view_perspective = "PERSP"
        return {"FINISHED"}
