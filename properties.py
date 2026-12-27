# SPDX-License-Identifier: GPL-3.0-or-later

import bpy

from .camera import camera_photo, solve_perspective

# Photo coordinates, 0-1 from bottom left: red 1, red 2, green 1, green 2 (near and far end), yellow
CORNER_POINTS = (0.55, 0.80, 0.90, 0.70, 0.55, 0.20, 0.90, 0.30,
                 0.45, 0.80, 0.10, 0.70, 0.45, 0.20, 0.10, 0.30,
                 0.50, 0.15)
FRONT_POINTS = (0.30, 0.65, 0.70, 0.65, 0.30, 0.75, 0.70, 0.75,
                0.32, 0.36, 0.10, 0.12, 0.68, 0.36, 0.90, 0.12,
                0.50, 0.25)


def on_setting_changed(self, context):
    # Pinned cameras must not jump back to their perspective lines
    cam = context.scene.camera
    if self.method == "LINES" and camera_photo(cam) and cam.data.photo_projector == self:
        self.message = solve_perspective(cam)


class PHOTO_PROJECTOR_PG_pin(bpy.types.PropertyGroup):
    co: bpy.props.FloatVectorProperty(size=3)
    uv: bpy.props.FloatVectorProperty(size=2)


class PHOTO_PROJECTOR_PG_camera(bpy.types.PropertyGroup):
    """Everything about one photo, stored in its camera"""
    method: bpy.props.StringProperty()  # "", "LINES" or "PINS"
    message: bpy.props.StringProperty()
    corner_points: bpy.props.FloatVectorProperty(size=18, default=CORNER_POINTS)
    front_points: bpy.props.FloatVectorProperty(size=18, default=FRONT_POINTS)
    pins: bpy.props.CollectionProperty(type=PHOTO_PROJECTOR_PG_pin)
    error: bpy.props.FloatProperty()
    mode: bpy.props.EnumProperty(name="Perspective", default="TWO", update=on_setting_changed, items=(
        ("ONE", "1 Point (front)", "You face a wall straight on: only the edges going away from you converge"),
        ("TWO", "2 Points (corner)", "You see a corner: both sides go away from you")))
    focal: bpy.props.FloatProperty(
        name="Focal (mm)", description="35mm equivalent. Phone main cameras are around 24-28",
        default=26, min=8, max=300, update=on_setting_changed)
    height: bpy.props.FloatProperty(
        name="Camera Height", description="Height the photo was taken from. Sets the scene scale",
        default=1.6, min=0.01, unit="LENGTH", update=on_setting_changed)

    def active_points(self):
        return self.front_points if self.mode == "ONE" else self.corner_points


class PHOTO_PROJECTOR_PG_scene(bpy.types.PropertyGroup):
    collage: bpy.props.FloatProperty(
        name="Collage", description="0: each face takes the photo that sees it best. 1: any photo that sees it",
        default=0, min=0, max=1, subtype="FACTOR")
    seed: bpy.props.IntProperty(name="Seed", description="Change it for another random mix", default=0, min=0)
