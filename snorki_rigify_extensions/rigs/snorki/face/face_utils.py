# SPDX-License-Identifier: GPL-2.0-or-later

"""Helpers shared by the snorki face rigs (mouth, eye, brow)."""

from mathutils import Vector

from ......utils.bones import put_bone, align_bone_z_axis
from ......utils.widgets import widget_generator


FORWARD = Vector((0, -1, 0))
UP = Vector((0, 0, 1))


@widget_generator
def create_polyline_widget(geom, *, points, cyclic=False):
    geom.verts.extend(points)
    count = len(points)
    geom.edges.extend((i, (i + 1) % count) for i in range(count if cyclic else count - 1))


def smooth_points(points, samples=16):
    """Catmull-Rom curve through points, returned as (position, t) pairs with t in 0..1."""
    count = len(points)
    if count < 2:
        return [(points[0], 0.0)] if points else []
    result = []
    for i in range(samples + 1):
        f = i / samples * (count - 1)
        k = min(int(f), count - 2)
        t = f - k
        p0, p1 = points[max(k - 1, 0)], points[k]
        p2, p3 = points[k + 1], points[min(k + 2, count - 1)]
        pos = 0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                     + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t)
        result.append((pos, i / samples))
    return result


class FaceRigMixin:
    """Bone and widget helpers; mix into a BaseRig subclass."""

    def free_bone(self, name):
        """Unparented bone driven by constraints only (no auto root parent)."""
        self.set_bone_parent(name, None)
        self.generator.disable_auto_parent(name)

    def make_control(self, src, name, pos, length, direction=FORWARD):
        """Copy src, place it at pos pointing along direction, Z axis up."""
        name = self.copy_bone(src, name)
        bone = self.get_bone(name)
        bone.head = pos
        bone.tail = pos + direction.normalized() * length
        align_bone_z_axis(self.obj, name, UP)
        return name

    def make_point_bone(self, src, name, pos, length):
        """Copy src (keeping its orientation) with a new length, moved to pos."""
        name = self.copy_bone(src, name, length=length)
        put_bone(self.obj, name, pos)
        return name

    def make_armature(self, bone, targets):
        con = self.make_constraint(
            bone, 'ARMATURE', targets=targets, use_deform_preserve_volume=True)
        self.make_constraint(bone, 'LIMIT_ROTATION')
        return con

    def make_shape_widget(self, bone_name, points, cyclic=False):
        """Widget from an armature-space polyline, converted to the bone's space.
        Rebuilt on every generation because it depends on the bone layout."""
        bone = self.obj.data.bones[bone_name]
        to_bone = bone.matrix_local.inverted()
        local = [(to_bone @ p) / bone.length for p in points]
        create_polyline_widget(self.obj, bone_name, points=local, cyclic=cyclic,
                               widget_force_new=True)
