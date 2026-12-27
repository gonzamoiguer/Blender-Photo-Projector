# SPDX-License-Identifier: GPL-3.0-or-later

"""Drawing helpers for the viewport."""

import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

RED, GREEN, YELLOW = (1, 0.3, 0.35, 1), (0.45, 0.95, 0.25, 1), (1, 0.85, 0.1, 1)
WHITE, GREY, BLACK = (1, 1, 1, 1), (0.6, 0.6, 0.6, 1), (0, 0, 0, 1)


def ui_scale():
    return bpy.context.preferences.system.ui_scale


def lines(points, color, width):
    """points: pairs of 2D positions"""
    if not points:
        return
    shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    shader.bind()
    shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    shader.uniform_float("lineWidth", width)
    shader.uniform_float("color", color)
    batch_for_shader(shader, "LINES", {"pos": [(p[0], p[1], 0) for p in points]}).draw(shader)


def ring(center, radius, color, width=2):
    pts = [center + Vector((math.cos(t * math.tau / 20), math.sin(t * math.tau / 20))) * radius for t in range(21)]
    lines([q for pair in zip(pts, pts[1:]) for q in pair], color, width)


def fill(points, color):
    """Filled convex shape"""
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    shader.bind()
    shader.uniform_float("color", color)
    triangles = [(0, i, i + 1) for i in range(1, len(points) - 1)]
    batch_for_shader(shader, "TRIS", {"pos": [(p[0], p[1], 0) for p in points]}, indices=triangles).draw(shader)


def text(x, y, content, color=WHITE, size=11):
    size *= ui_scale()
    blf.size(0, size)
    blf.color(0, *color)
    blf.position(0, x - blf.dimensions(0, content)[0] / 2, y - size * 0.36, 0)
    blf.draw(0, content)
    gpu.state.blend_set("ALPHA")


def number(point, content, color, away=(0, 1)):
    """Numbered dot next to a point, on the side given by away"""
    center = point + Vector(away).normalized() * 18 * ui_scale()
    fill([center + Vector((math.cos(t * math.tau / 20), math.sin(t * math.tau / 20))) * 8 * ui_scale()
          for t in range(20)], color)
    text(*center, str(content), BLACK, 11)


def panel(x, y, w, h):
    """Dark background for the drawings. Returns a function from 0-1 to pixels"""
    fill([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], (0.05, 0.05, 0.06, 0.8))
    return lambda p: Vector((x + p[0] * w, y + p[1] * h))


def perspective_guide(x, y, corner, active):
    """Drawing of where each numbered point goes. active: index of the hovered point"""
    s = ui_scale()
    at = panel(x, y, 230 * s, 170 * s)
    if corner:  # a building corner seen from the street
        shape = ((.5, .2, .5, .84), (.1, .36, .1, .66), (.9, .36, .9, .66),
                 (.5, .84, .1, .66), (.5, .84, .9, .66), (.5, .2, .1, .36), (.5, .2, .9, .36))
        edges = {0: (.5, .84, .9, .66), 2: (.5, .2, .9, .36), 4: (.5, .84, .1, .66), 6: (.5, .2, .1, .36)}
        origin = (.5, .2)
    else:  # a room, or a street, seen straight on
        shape = ((.33, .4, .33, .74), (.67, .4, .67, .74), (.33, .4, .67, .4), (.33, .74, .67, .74),
                 (.33, .74, .06, .96), (.67, .74, .94, .96), (.33, .4, .06, .1), (.67, .4, .94, .1))
        edges = {0: (.33, .74, .67, .74), 4: (.33, .4, .06, .1), 6: (.67, .4, .94, .1)}
        origin = (.5, .4)
    lines([at(e[i:i + 2]) for e in shape for i in (0, 2)], GREY, 1)
    count = 0
    for i, e in edges.items():
        color = RED if i < 4 else GREEN
        a, b = at(e[:2]), at(e[2:])
        a, b = a.lerp(b, 0.17), a.lerp(b, 0.83)
        lines((a, b), color, 2)
        up = Vector((0, 1 if i in {0, 4} and corner or i == 0 else -1))
        for index, p in ((i, a), (i + 1, b)):
            count += 1
            ring(p, (5 if index == active else 3) * s, color, 3 if index == active else 2)
            text(p.x, p.y + up.y * 13 * s, str(count), WHITE if index == active else color)
    p = at(origin)
    ring(p, (5 if active == 8 else 3) * s, YELLOW, 3 if active == 8 else 2)
    text(p.x, p.y - 13 * s, str(count + 1), WHITE if active == 8 else YELLOW)


def match_guide(x, y):
    """Drawing of wireframe corners being dragged onto the photo"""
    s = ui_scale()
    at = panel(x, y, 230 * s, 170 * s)
    front = ((.4, .12), (.7, .24), (.7, .56), (.4, .68), (.12, .56), (.12, .24))
    edges = ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (0, 3))
    wire = [(px + .2, py + .2) for px, py in front]
    lines([at(front[i]) for e in edges for i in e], GREY, 3)
    lines([at(wire[i]) for e in edges for i in e], WHITE, 1)
    for i in (0, 2, 3, 4):
        a, b = at(wire[i]), at(front[i])
        lines((a, b), YELLOW, 2)
        ring(b, 4 * s, YELLOW, 2)
