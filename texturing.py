# SPDX-License-Identifier: GPL-3.0-or-later

import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from .camera import camera_photo, photo_cameras, project


def photo_material(img):
    """Reuse the material made for this photo, or create it"""
    mat = next((m for m in bpy.data.materials if m.get("photo_projector_image") == img), None)
    if not mat:
        mat = bpy.data.materials.new(img.name)
        mat["photo_projector_image"] = img
        mat.use_nodes = True
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.location = (-600, 300)
    # Also updates materials made by versions before 2.1
    for tex in mat.node_tree.nodes:
        if tex.type == "TEX_IMAGE" and tex.image == img and tex.extension == "REPEAT":
            add_grey_outside(mat.node_tree, tex)
    return mat


def add_grey_outside(tree, tex):
    """Show the photo once, with plain grey beyond its edges"""
    tex.extension = "CLIP"
    mix = tree.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.label = "Grey Outside Photo"
    mix.location = (-250, 300)
    # The Mix node has one set of sockets per data type: 6 = A, 7 = B, output 2 = Color
    mix.inputs[6].default_value = (0.8, 0.8, 0.8, 1)
    tree.links.new(tex.outputs["Alpha"], mix.inputs[0])
    tree.links.new(tex.outputs["Color"], mix.inputs[7])
    bsdf = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    tree.links.new(mix.outputs[2], bsdf.inputs["Base Color"])


def is_blocked(context, cam, point):
    """Is something between the camera and this point?"""
    start = cam.matrix_world.translation
    ray = point - start
    hit, location, *_ = context.scene.ray_cast(context.evaluated_depsgraph_get(), start, ray)
    return hit and (location - start).length < ray.length * 0.99


def choose_photo(context, cams, coords, center, normal, collage, rng):
    """Index of the photo for one face. coords: (uv, depth) of its corners, per camera"""
    scores = {}
    for i, cam in enumerate(cams):
        uv, depth = coords[i]
        inside = np.mean(np.all((uv >= 0) & (uv <= 1), axis=1))
        if depth.min() > 0 and inside > 0:
            facing = abs(normal.dot((cam.matrix_world.translation - center).normalized()))
            scores[i] = facing * inside
    seen = {i: s for i, s in scores.items() if s > 0.05 and not is_blocked(context, cams[i], center)}
    options = seen or scores  # hidden faces get a smear instead of a hole
    if not options:
        return 0
    return max(options, key=lambda i: options[i] * (1 - collage) + rng.random() * collage)


def project_photos(op, context, cams):
    """Write the view of the cameras into the UVs. Edit Mode: selected faces only"""
    editing = context.mode == "EDIT_MESH"
    objs = context.objects_in_mode if editing else context.selected_objects
    objs = [ob for ob in objs if ob.type == "MESH"]
    if not objs:
        op.report({"ERROR"}, "Select a mesh")
        return {"CANCELLED"}
    context.view_layer.update()
    settings = context.scene.photo_projector
    rng = random.Random(settings.seed)
    images = [camera_photo(cam) for cam in cams]
    materials = [photo_material(img) for img in images]
    count = 0
    for ob in objs:
        me = ob.data
        if editing:
            bm = bmesh.from_edit_mesh(me)
        else:
            bm = bmesh.new()
            bm.from_mesh(me)
        faces = [f for f in bm.faces if f.select or not editing]
        if faces:
            uv_layer = bm.loops.layers.uv.verify()
            points = [ob.matrix_world @ v.co for v in bm.verts]
            bm.verts.index_update()
            views = [project(cam, img, points) for cam, img in zip(cams, images)]
            normals = ob.matrix_world.inverted_safe().transposed().to_3x3()
        slots = {}
        for face in faces:
            ids = [v.index for v in face.verts]
            coords = [(uv[ids], depth[ids]) for uv, depth in views]
            best = 0
            if len(cams) > 1:
                center = sum((points[i] for i in ids), Vector()) / len(ids)
                best = choose_photo(context, cams, coords, center, (normals @ face.normal).normalized(),
                                    settings.collage, rng)
            if best not in slots:
                if materials[best].name not in me.materials:
                    me.materials.append(materials[best])
                slots[best] = me.materials.find(materials[best].name)
            face.material_index = slots[best]
            # Faces that reach behind the camera can't show the photo: keep them grey
            uv, depth = coords[best]
            for loop, co in zip(face.loops, uv):
                loop[uv_layer].uv = co if depth.min() > 0 else (-1, -1)
            count += 1
        if editing:
            bmesh.update_edit_mesh(me)
        else:
            bm.to_mesh(me)
            bm.free()
            me.update()
    if not count:
        op.report({"ERROR"}, "Select the faces to project")
        return {"CANCELLED"}
    # Solid view doesn't show textures
    space = context.space_data
    if space and space.type == "VIEW_3D" and space.shading.type in {"SOLID", "WIREFRAME"}:
        space.shading.type = "MATERIAL"
    op.report({"INFO"}, f"Projected onto {count} faces")
    return {"FINISHED"}


class PHOTO_PROJECTOR_OT_project(bpy.types.Operator):
    """Project the current photo. In Edit Mode, only onto the selected faces"""
    bl_idname = "photo_projector.project"
    bl_label = "Project This Photo"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cam = context.scene.camera
        if not camera_photo(cam):
            self.report({"ERROR"}, "Choose a photo first")
            return {"CANCELLED"}
        return project_photos(self, context, [cam])


class PHOTO_PROJECTOR_OT_merge(bpy.types.Operator):
    """Give each face the photo that sees it best. In Edit Mode, only the selected faces"""
    bl_idname = "photo_projector.merge"
    bl_label = "Merge All Photos"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        cams = photo_cameras(context.scene)
        if not cams:
            self.report({"ERROR"}, "Add a photo first")
            return {"CANCELLED"}
        return project_photos(self, context, cams)
