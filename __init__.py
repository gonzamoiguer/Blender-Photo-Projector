# SPDX-License-Identifier: GPL-3.0-or-later

import bpy

from . import calibrate, photos, properties, texturing, ui

classes = (
    properties.PHOTO_PROJECTOR_PG_pin,
    properties.PHOTO_PROJECTOR_PG_camera,
    properties.PHOTO_PROJECTOR_PG_scene,
    photos.PHOTO_PROJECTOR_OT_add,
    photos.PHOTO_PROJECTOR_OT_look,
    photos.PHOTO_PROJECTOR_OT_replace,
    photos.PHOTO_PROJECTOR_OT_remove,
    calibrate.PHOTO_PROJECTOR_OT_perspective,
    calibrate.PHOTO_PROJECTOR_OT_match,
    texturing.PHOTO_PROJECTOR_OT_project,
    texturing.PHOTO_PROJECTOR_OT_merge,
    ui.PHOTO_PROJECTOR_PT_main,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Camera.photo_projector = bpy.props.PointerProperty(type=properties.PHOTO_PROJECTOR_PG_camera)
    bpy.types.Scene.photo_projector = bpy.props.PointerProperty(type=properties.PHOTO_PROJECTOR_PG_scene)


def unregister():
    del bpy.types.Scene.photo_projector
    del bpy.types.Camera.photo_projector
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
