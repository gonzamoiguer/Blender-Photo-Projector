# SPDX-License-Identifier: GPL-3.0-or-later

"""Camera math: projection, perspective lines and pins."""

import math

import numpy as np
from mathutils import Matrix, Vector


def camera_background(cam):
    if cam and cam.type == "CAMERA":
        for bg in cam.data.background_images:
            if bg.image:
                return bg
    return None


def camera_photo(cam):
    bg = camera_background(cam)
    return bg.image if bg else None


def photo_cameras(scene):
    return [ob for ob in scene.objects if camera_photo(ob)]


def show_photo_size(scene, img):
    """The camera frame only matches the photo if the render size does too"""
    scene.render.resolution_x, scene.render.resolution_y = img.size
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1


def project(cam, img, points):
    """World points (N, 3) -> photo coordinates 0-1 (N, 2) and depth (N)"""
    mat = np.array(cam.matrix_world.normalized().inverted())
    local = np.asarray(points, dtype=float).reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
    depth = -local[:, 2]
    data = cam.data
    w, h = img.size
    vertical = data.sensor_fit == "VERTICAL"
    fit = h if vertical or (data.sensor_fit == "AUTO" and h > w) else w
    f = data.lens / (data.sensor_height if vertical else data.sensor_width) * fit
    safe = np.where(np.abs(depth) < 1e-6, 1e-6, depth)
    x = f * local[:, 0] / safe - data.shift_x * fit
    y = f * local[:, 1] / safe - data.shift_y * fit
    return np.stack((0.5 + x / w, 0.5 + y / h), axis=1), depth


def set_lens(cam, f):
    """f is the focal length relative to the longest side of the photo"""
    cam.data.type = "PERSP"
    cam.data.sensor_fit = "AUTO"
    cam.data.shift_x = cam.data.shift_y = 0
    cam.data.lens = f * cam.data.sensor_width


# ---------- Perspective lines ----------

def solve_perspective(cam):
    """Place the camera from its perspective lines. Returns an error text or ''."""
    props = cam.data.photo_projector
    w, h = camera_photo(cam).size
    size = max(w, h)
    values = props.active_points()

    # Points measured from the photo center, longest side = 1
    pts = [Vector(((values[i] - 0.5) * w / size, (values[i + 1] - 0.5) * h / size)) for i in range(0, 18, 2)]

    def vanishing_point(i):
        a, b, c, d = (Vector((p.x, p.y, 1)) for p in pts[i:i + 4])
        v = a.cross(b).normalized().cross(c.cross(d).normalized())
        return v.xy / v.z if abs(v.z) > 1e-4 else None

    green = vanishing_point(4)
    if green is None:
        return "The green lines are parallel: they must converge"

    if props.mode == "TWO":
        red = vanishing_point(0)
        if red is None:
            return "The red lines are parallel: try 1 Point"
        f2 = -red.dot(green)
        if f2 < 0.01:
            return "Red and green must converge towards opposite sides"
        f = math.sqrt(f2)
        y = Vector((green.x, green.y, -f)).normalized()
        x = Vector((red.x, red.y, -f)).normalized()
    else:
        f = props.focal / 36
        y = Vector((green.x, green.y, -f)).normalized()
        a, b = (Vector((p.x, p.y, -f)) for p in pts[:2])
        x = a.cross(b).cross(y)
        if x.length < 1e-6:
            return "The red line can't point where the green lines meet"
        x.normalize()

    z = x.cross(y)
    if z.y < 0:
        x, z = -x, -z
    rot = Matrix((x, y, z))  # camera space -> world space

    ray = rot @ Vector((pts[8].x, pts[8].y, -f))
    if ray.z > -1e-3:
        return "Move the yellow point down, onto the floor"

    set_lens(cam, f)
    cam.matrix_world = Matrix.Translation(ray * (props.height / ray.z)) @ rot.to_4x4()
    return ""


# ---------- Pins ----------

def rotation(v):
    angle = np.linalg.norm(v)
    if angle < 1e-12:
        return np.eye(3)
    x, y, z = v / angle
    k = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


def fit_pins(world, target, rot, loc, f):
    """Least squares camera from pins, staying near the starting camera when there are few.
    Returns rotation, location, focal and error (fraction of the photo)."""
    pivot = world.mean(axis=0)
    center = (pivot - loc) @ rot
    dist = max(np.linalg.norm(center), 1e-6)
    local = (world - pivot) @ rot
    # How much to resist: turning, moving, changing the focal length
    keep = np.array([1e-3] * 3 + [3e-4] * 3 + [0.03 if len(world) < 6 else 0.003])
    low, high = math.log(10 / 36 / f), math.log(200 / 36 / f)

    def residuals(p):
        pos = local @ rotation(p[:3]).T + center + p[3:6] * dist
        depth = np.maximum(-pos[:, 2], 1e-2 * dist)
        uv = f * math.exp(min(max(p[6], low), high)) * pos[:, :2] / depth[:, None]
        return np.concatenate(((uv - target).ravel(), keep * p))

    p, damping = np.zeros(7), 1e-3
    r = residuals(p)
    for _ in range(40):
        jac = np.stack([(residuals(p + step) - r) / 1e-6 for step in np.eye(7) * 1e-6], axis=1)
        normal = jac.T @ jac
        step = np.linalg.solve(normal + damping * np.diag(np.diag(normal) + 1e-9), -jac.T @ r)
        new = residuals(p + step)
        if new @ new < r @ r:
            done = r @ r - new @ new < 1e-12
            p, r, damping = p + step, new, damping / 5
            if done:
                break
        else:
            damping *= 5
            if damping > 1e8:
                break

    turn = rotation(p[:3])
    new_loc = loc + rot @ (center - turn.T @ (center + p[3:6] * dist))
    new_rot = rot @ turn.T
    error = math.sqrt((r[:-7] @ r[:-7]) / len(world))
    if ((world - new_loc) @ new_rot)[:, 2].max() > 0:
        error = 1e3  # something ended up behind the camera
    return new_rot, new_loc, f * math.exp(min(max(p[6], low), high)), error


def solve_pins(cam, search=False):
    """Place the camera so the pinned points of the model land on the photo.
    With search, also try starting from other sides when the fit is bad."""
    props = cam.data.photo_projector
    if not props.pins:
        return
    w, h = camera_photo(cam).size
    world = np.array([pin.co for pin in props.pins], dtype=float)
    target = (np.array([pin.uv for pin in props.pins], dtype=float) - 0.5) * (w / max(w, h), h / max(w, h))
    mat = np.array(cam.matrix_world.normalized())
    rot, loc, f = mat[:3, :3], mat[:3, 3], cam.data.lens / cam.data.sensor_width

    best = fit_pins(world, target, rot, loc, f)
    if search and len(world) >= 4 and best[3] > 0.02:
        pivot = world.mean(axis=0)
        for i in range(1, 8):
            turn = rotation(np.array((0, 0, i * math.pi / 4)))
            other = fit_pins(world, target, turn @ rot, pivot + turn @ (loc - pivot), f)
            if other[3] < best[3] * 0.5:
                best = other
    rot, loc, f, error = best
    if error > 100:
        return
    set_lens(cam, f)
    cam.matrix_world = Matrix.Translation(loc) @ Matrix(rot.tolist()).to_4x4()
    props.error = error
