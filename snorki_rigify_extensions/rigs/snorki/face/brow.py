# SPDX-License-Identifier: GPL-2.0-or-later

"""
snorki.face.brow — eyebrow chain.

Set this type on the first (inner) bone of a connected brow chain that runs
from the inner end of the brow to the outer end. Generates a main brow control,
inner and outer controls, middle points that blend smoothly between them,
optional tweaks, and plain stretchy DEF bones for game export.
"""

import bpy
from math import sin, pi

from ......base_rig import BaseRig
from ......utils.layers import ControlLayersOption
from ......utils.naming import strip_org, make_derived_name, make_deformer_name, insert_before_lr
from ......utils.rig import connected_children_names
from ......utils.widgets_basic import create_circle_widget, create_sphere_widget

from .face_utils import FORWARD, UP, FaceRigMixin, smooth_points


class Rig(FaceRigMixin, BaseRig):
    """Brow with main, inner/outer and tweak controls."""

    def find_org_bones(self, pose_bone):
        return [pose_bone.name] + connected_children_names(self.obj, pose_bone.name)

    def initialize(self):
        self.base = strip_org(self.bones.org[0])
        self.use_tweaks = self.params.brow_use_tweaks

    # ------------------------------------------------------------- helpers

    def out(self, k):
        """Bone that DEF bones attach to at point k."""
        point = self.points[k]
        if point['tweak']:
            return point['tweak']
        if k == 0:
            return self.bones.ctrl.inner
        if k == len(self.points) - 1:
            return self.bones.ctrl.outer
        return point['arm']

    # --------------------------------------------------------------- bones

    def generate_bones(self):
        orgs = self.bones.org
        ctrl = self.bones.ctrl
        n = len(orgs)
        self.org_parent = self.get_bone_parent(orgs[0])

        positions = [self.get_bone(orgs[0]).head.copy()] + [self.get_bone(b).tail.copy() for b in orgs]
        lengths = [self.get_bone(b).length for b in orgs]
        total = sum(lengths)
        self.width = (positions[-1] - positions[0]).length or total

        normals = []
        for k, pos in enumerate(positions):
            tangent = positions[min(k + 1, n)] - positions[max(k - 1, 0)]
            normal = tangent.cross(UP).normalized()
            normals.append(normal if normal.dot(FORWARD) >= 0 else -normal)
        self.positions = positions

        # Main controls
        mid_k = n // 2
        mid = (positions[mid_k] + positions[(n + 1) // 2]) / 2
        mid_normal = (normals[mid_k] + normals[(n + 1) // 2]).normalized()
        ctrl.master = self.make_control(orgs[0], self.base, mid, self.width * 0.25, mid_normal)
        ctrl.inner = self.make_control(orgs[0], insert_before_lr(self.base, '_inner'),
                                       positions[0], self.width * 0.12, normals[0])
        ctrl.outer = self.make_control(orgs[-1], insert_before_lr(self.base, '_outer'),
                                       positions[-1], self.width * 0.12, normals[-1])

        # Points: middle ones blend between inner and outer by distance along the brow
        size = self.width * 0.06
        self.points = []
        for k, pos in enumerate(positions):
            src = orgs[min(k, n - 1)]
            name = insert_before_lr(strip_org(src), '_tweak' if k < n else '_tweak_end')
            point = {'t': sum(lengths[:k]) / total, 'arm': None, 'tweak': None}
            if 0 < k < n:
                point['arm'] = self.make_point_bone(
                    src, make_derived_name(name, 'mch', '_arm'), pos, size)
            if self.use_tweaks:
                point['tweak'] = self.make_point_bone(src, name, pos, size)
            self.points.append(point)
        ctrl.tweaks = [p['tweak'] for p in self.points if p['tweak']]

        self.bones.deform = [self.copy_bone(b, make_deformer_name(strip_org(b))) for b in orgs]

    def parent_bones(self):
        ctrl = self.bones.ctrl
        self.set_bone_parent(ctrl.master, self.org_parent)
        self.set_bone_parent(ctrl.inner, ctrl.master)
        self.set_bone_parent(ctrl.outer, ctrl.master)

        last = len(self.points) - 1
        for k, point in enumerate(self.points):
            if point['arm']:
                self.free_bone(point['arm'])
            if point['tweak']:
                anchor = ctrl.inner if k == 0 else ctrl.outer if k == last else point['arm']
                self.set_bone_parent(point['tweak'], anchor)

        for k, def_bone in enumerate(self.bones.deform):
            self.set_bone_parent(def_bone, self.out(k))

    # ----------------------------------------------------------- configure

    def configure_bones(self):
        ctrl = self.bones.ctrl
        ControlLayersOption.SKIN_PRIMARY.assign_rig(self, [ctrl.master, ctrl.inner, ctrl.outer])
        ControlLayersOption.SKIN_SECONDARY.assign_rig(self, ctrl.tweaks)

    # ----------------------------------------------------------------- rig

    def rig_bones(self):
        ctrl = self.bones.ctrl
        for point in self.points:
            if point['arm']:
                self.make_armature(point['arm'], [(ctrl.inner, 1 - point['t']),
                                                  (ctrl.outer, point['t'])])

        for k, (def_bone, org) in enumerate(zip(self.bones.deform, self.bones.org)):
            self.make_constraint(def_bone, 'STRETCH_TO', self.out(k + 1),
                                 volume='NO_VOLUME', keep_axis='SWING_Y')
            self.make_constraint(org, 'COPY_TRANSFORMS', def_bone)

    # ------------------------------------------------------------- widgets

    def generate_widgets(self):
        ctrl = self.bones.ctrl
        positions = self.positions
        front = FORWARD * self.width * 0.04

        # Main: crescent above the brow, following its curve
        samples = smooth_points(positions)

        def edge(bulge):
            return [p + UP * self.width * (0.1 + bulge * sin(pi * t)) + front for p, t in samples]

        self.make_shape_widget(ctrl.master, edge(0.02) + edge(0.1)[::-1], cyclic=True)

        for name in (ctrl.inner, ctrl.outer):
            create_circle_widget(self.obj, name, radius=0.6)
        for name in ctrl.tweaks:
            create_sphere_widget(self.obj, name, radius=0.5)

    # ---------------------------------------------------------- parameters

    @classmethod
    def add_parameters(cls, params):
        params.brow_use_tweaks = bpy.props.BoolProperty(
            name="Tweak Controls", default=True,
            description="Create a small tweak control on every brow point")
        ControlLayersOption.SKIN_PRIMARY.add_parameters(params)
        ControlLayersOption.SKIN_SECONDARY.add_parameters(params)

    @classmethod
    def parameters_ui(cls, layout, params):
        layout.prop(params, 'brow_use_tweaks')
        layout.label(text="Chain runs from the inner to the outer end of the brow.", icon='INFO')
        ControlLayersOption.SKIN_PRIMARY.parameters_ui(layout, params)
        ControlLayersOption.SKIN_SECONDARY.parameters_ui(layout, params)


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def create_sample(obj):
    bpy.ops.object.mode_set(mode='EDIT')
    arm = obj.data
    bones = {}
    points = [(0.012, -0.095, 1.70), (0.030, -0.093, 1.71), (0.048, -0.085, 1.708), (0.060, -0.072, 1.70)]
    parent = None
    for i in range(3):
        bone = arm.edit_bones.new('brow.L' + (f'.{i:03d}' if i else ''))
        bone.head, bone.tail, bone.roll = points[i], points[i + 1], 0.0
        bone.parent = parent
        bone.use_connect = parent is not None
        bones[bone.name] = bone.name
        parent = bone

    bpy.ops.object.mode_set(mode='OBJECT')
    obj.pose.bones['brow.L'].rigify_type = 'snorki.face.brow'

    bpy.ops.object.mode_set(mode='EDIT')
    for bone in arm.edit_bones:
        bone.select = bone.select_head = bone.select_tail = False
    for name in bones.values():
        bone = arm.edit_bones[name]
        bone.select = bone.select_head = bone.select_tail = True
        arm.edit_bones.active = bone
        if bcoll := arm.collections.active:
            bcoll.assign(bone)
    return bones
