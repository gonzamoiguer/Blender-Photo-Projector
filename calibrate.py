# SPDX-License-Identifier: GPL-3.0-or-later

"""Interactive tools that find where each photo was taken from."""

import bpy
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

from . import overlay
from .camera import camera_photo, project, show_photo_size, solve_perspective, solve_pins
from .overlay import GREEN, RED, WHITE, YELLOW


class PhotoTool:
    """Shared by the modal tools. Only one can run at a time."""
    running = ""
    stop = False

    @classmethod
    def poll(cls, context):
        return context.area and context.area.type == "VIEW_3D" and camera_photo(context.scene.camera)

    def invoke(self, context, event):
        if PhotoTool.running:
            PhotoTool.stop = True
            return {"FINISHED"}
        self.cam = context.scene.camera
        self.area = context.area
        self.region = next(r for r in self.area.regions if r.type == "WINDOW")
        self.space = context.space_data
        self.hover = self.drag = self.handler = None
        self.props = self.cam.data.photo_projector
        data = self.cam.data
        self.backup = (self.cam.matrix_world.copy(), data.lens, data.sensor_fit, data.shift_x, data.shift_y,
                       data.type, self.props.method, self.props.message)
        if not self.start(context):
            return {"CANCELLED"}
        PhotoTool.running, PhotoTool.stop = self.tool, False
        show_photo_size(context.scene, camera_photo(self.cam))
        self.space.lock_camera = False
        self.space.region_3d.view_perspective = "CAMERA"
        self.shading = self.space.shading.type
        self.space.shading.type = "WIREFRAME"  # so the model doesn't cover the photo
        self.handler = bpy.types.SpaceView3D.draw_handler_add(self.draw, (context.scene,), "WINDOW", "POST_PIXEL")
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set(self.keys)
        self.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def frame(self, scene):
        """Bottom left corner and size of the photo, in region pixels"""
        corners = [location_3d_to_region_2d(self.region, self.space.region_3d, self.cam.matrix_world @ c)
                   for c in self.cam.data.view_frame(scene=scene)]
        if None in corners:
            return None
        return corners[2], corners[0] - corners[2]

    def modal(self, context, event):
        self.area.tag_redraw()
        if PhotoTool.stop:
            return self.finish({"FINISHED"})
        frame = self.frame(context.scene)
        mouse = Vector((event.mouse_x - self.region.x, event.mouse_y - self.region.y))

        if event.type == "MOUSEMOVE" and self.drag is not None:
            step = (mouse - self.last) * (0.2 if event.shift else 1)
            self.last = mouse
            if frame:
                self.move(step.x / frame[1].x, step.y / frame[1].y)
            return {"RUNNING_MODAL"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE" and self.drag is not None:
            self.release()
            self.drag = None
            return {"RUNNING_MODAL"}

        # Leave the sidebar and other editors usable
        over_view = 0 <= mouse.x < self.region.width and 0 <= mouse.y < self.region.height
        over_ui = any(r.type != "WINDOW" and r.width > 1 and
                      r.x <= event.mouse_x < r.x + r.width and r.y <= event.mouse_y < r.y + r.height
                      for r in self.area.regions)
        if not over_view or over_ui:
            self.hover = None
            return {"PASS_THROUGH"}

        if event.value == "PRESS" and event.type in {"RET", "NUMPAD_ENTER"}:
            return self.finish({"FINISHED"})
        if event.value == "PRESS" and event.type == "ESC":
            data = self.cam.data
            (self.cam.matrix_world, data.lens, data.sensor_fit, data.shift_x, data.shift_y,
             data.type, self.props.method, self.props.message) = self.backup
            self.restore()
            return self.finish({"CANCELLED"})
        if frame and event.type in {"MOUSEMOVE", "LEFTMOUSE", "RIGHTMOUSE", "X", "DEL"}:
            self.hover = self.pick(mouse, frame)
        if event.value == "PRESS" and event.type == "LEFTMOUSE":
            if self.hover is not None:
                self.grab(frame)
                self.last = mouse
            return {"RUNNING_MODAL"}
        if event.value == "PRESS" and event.type in {"RIGHTMOUSE", "X", "DEL"}:
            self.remove()
            return {"RUNNING_MODAL"}
        if event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADZOOM", "MOUSEMOVE"} or (
                event.type == "MIDDLEMOUSE" and (event.shift or event.ctrl)):
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}

    def finish(self, result):
        self.cleanup()
        return result

    def cancel(self, context):
        self.cleanup()

    def cleanup(self):
        if self.handler:
            bpy.types.SpaceView3D.draw_handler_remove(self.handler, "WINDOW")
            self.handler = None
            self.space.shading.type = self.shading
        bpy.context.workspace.status_text_set(None)
        PhotoTool.running = ""

    def draw(self, scene):
        if bpy.context.area != self.area or self.space.region_3d.view_perspective != "CAMERA":
            return
        frame = self.frame(scene)
        if frame:
            overlay.gpu.state.blend_set("ALPHA")
            self.draw_tool(frame)
            overlay.gpu.state.blend_set("NONE")

    def corner(self):
        """Where the drawing goes: bottom left, beside the toolbar"""
        margin = 15 * overlay.ui_scale()
        return next((r.width for r in self.area.regions if r.type == "TOOLS"), 0) + margin, margin

    # Empty steps, for the tools to fill in
    def release(self):
        pass

    def remove(self):
        pass


class PHOTO_PROJECTOR_OT_perspective(PhotoTool, bpy.types.Operator):
    """Drag lines over edges of the photo to find the camera. Best for the first photo"""
    bl_idname = "photo_projector.perspective"
    bl_label = "Set Perspective"
    tool = bl_idname  # Blender rewrites bl_idname when registering
    keys = "Drag: move point   |   Shift: slow   |   Enter: done   |   Esc: cancel"
    bl_options = {"REGISTER", "UNDO"}

    def start(self, context):
        self.saved = tuple(self.props.corner_points), tuple(self.props.front_points)
        self.props.method = "LINES"
        self.props.message = solve_perspective(self.cam)
        return True

    def restore(self):
        self.props.corner_points, self.props.front_points = self.saved

    def handles(self, frame):
        """Point index -> region position"""
        values = self.props.active_points()
        used = (0, 1, 4, 5, 6, 7, 8) if self.props.mode == "ONE" else range(9)
        return {i: frame[0] + Vector(values[i * 2:i * 2 + 2]) * frame[1] for i in used}

    def pick(self, mouse, frame):
        handles = self.handles(frame)
        near = min(handles, key=lambda i: (handles[i] - mouse).length)
        return near if (handles[near] - mouse).length < 25 else None

    def grab(self, frame):
        self.drag = self.hover

    def move(self, dx, dy):
        values = self.props.active_points()
        values[self.drag * 2] += dx
        values[self.drag * 2 + 1] += dy
        self.props.message = solve_perspective(self.cam)

    def draw_tool(self, frame):
        scale = overlay.ui_scale()
        pos = self.handles(frame)
        point = self.drag if self.drag is not None else self.hover

        # 1 m reference cube standing on the yellow point
        if not self.props.message:
            cube = [location_3d_to_region_2d(self.region, self.space.region_3d,
                                             Vector((i & 1, i >> 1 & 1, i >> 2 & 1))) for i in range(8)]
            edges = [(i, i | bit) for i in range(8) for bit in (1, 2, 4) if not i & bit]
            overlay.lines([cube[k] for e in edges if cube[e[0]] and cube[e[1]] for k in e], (*YELLOW[:3], 0.6), 1)

        away = {8: Vector((0, -1))}
        for i in (0, 4, 6) if self.props.mode == "ONE" else (0, 2, 4, 6):
            color = RED if i < 4 else GREEN
            a, b = pos[i], pos[i + 1]
            away[i], away[i + 1] = a - b, b - a
            overlay.lines((a - (b - a) * 20, b + (b - a) * 20), (*color[:3], 0.2), 1)
            overlay.lines((a, b), color, 2)
        for count, (i, p) in enumerate(pos.items(), 1):
            color = YELLOW if i == 8 else RED if i < 4 else GREEN
            overlay.ring(p, (9 if i == point else 6) * scale, color, 3 if i == point else 2)
            overlay.number(p, count, color, away[i])
        overlay.perspective_guide(*self.corner(), self.props.mode == "TWO", point)


class PHOTO_PROJECTOR_OT_match(PhotoTool, bpy.types.Operator):
    """Drag corners of your model to where they are in the photo. Works with any angle"""
    bl_idname = "photo_projector.match"
    bl_label = "Match to Model"
    tool = bl_idname
    keys = "Drag: pin a corner   |   Right click: remove pin   |   Shift: slow   |   Enter: done   |   Esc: cancel"
    bl_options = {"REGISTER", "UNDO"}

    def start(self, context):
        points = []
        for ob in context.visible_objects:
            if ob.type == "MESH":
                ob.update_from_editmode()
                co = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
                ob.data.vertices.foreach_get("co", co)
                mat = np.array(ob.matrix_world)
                points.append(co.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3])
        if not points or not sum(map(len, points)):
            self.report({"ERROR"}, "Model something from the first photo before matching another one")
            return False
        self.verts = np.concatenate(points)
        self.saved = [(tuple(p.co), tuple(p.uv)) for p in self.props.pins], self.props.error
        view = self.space.region_3d
        if not self.props.method and view.view_perspective != "CAMERA":
            self.cam.matrix_world = view.view_matrix.inverted()
            context.view_layer.update()
        self.props.method, self.props.message = "PINS", ""
        return True

    def restore(self):
        self.props.pins.clear()
        for co, uv in self.saved[0]:
            pin = self.props.pins.add()
            pin.co, pin.uv = co, uv
        self.props.error = self.saved[1]

    def pick(self, mouse, frame):
        """("pin", index) or ("vertex", index)"""
        radius = 18 * overlay.ui_scale()
        pins = [(frame[0] + Vector(p.uv) * frame[1] - mouse).length for p in self.props.pins]
        if pins and min(pins) < radius:
            return "pin", pins.index(min(pins))
        uv, depth = project(self.cam, camera_photo(self.cam), self.verts)
        away = np.linalg.norm(uv * tuple(frame[1]) + tuple(frame[0]) - tuple(mouse), axis=1)
        away[depth <= 0] = np.inf
        near = np.flatnonzero(away < min(radius, away.min() + 4))
        if not len(near):
            return None
        return "vertex", int(near[depth[near].argmin()])  # the front one, if several overlap

    def grab(self, frame):
        kind, index = self.hover
        if kind == "vertex":
            uv, _ = project(self.cam, camera_photo(self.cam), self.verts[index])
            pin = self.props.pins.add()
            pin.co, pin.uv = self.verts[index], uv[0]
            index = len(self.props.pins) - 1
        self.drag = index
        self.hover = "pin", index

    def move(self, dx, dy):
        pin = self.props.pins[self.drag]
        pin.uv = pin.uv[0] + dx, pin.uv[1] + dy
        solve_pins(self.cam)

    def release(self):
        solve_pins(self.cam, search=True)

    def remove(self):
        if self.hover and self.hover[0] == "pin":
            self.props.pins.remove(self.hover[1])
            self.hover = None
            solve_pins(self.cam)

    def draw_tool(self, frame):
        scale = overlay.ui_scale()
        pins = self.props.pins
        if pins:
            uv, depth = project(self.cam, camera_photo(self.cam), [p.co for p in pins])
        for i, pin in enumerate(pins):
            p = frame[0] + Vector(pin.uv) * frame[1]
            if depth[i] > 0:  # how far the model is from the pin
                overlay.lines((p, frame[0] + Vector(uv[i]) * frame[1]), RED, 2)
            hot = self.hover == ("pin", i)
            overlay.ring(p, (9 if hot else 6) * scale, YELLOW, 3 if hot else 2)
            overlay.number(p, i + 1, YELLOW)
        if self.hover and self.hover[0] == "vertex":
            uv, _ = project(self.cam, camera_photo(self.cam), self.verts[self.hover[1]])
            overlay.ring(frame[0] + Vector(uv[0]) * frame[1], 8 * scale, WHITE, 2)
        overlay.match_guide(*self.corner())
