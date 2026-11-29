# SPDX-License-Identifier: GPL-2.0-or-later

"""
snorki.face.tongue — game-friendly tongue chain.

Set this type on the first bone of a connected chain that runs from the back
(root) of the tongue to the tip. Works like the Rigify tail: a master at the
root (widget drawn at the tip) curls the tongue, and every FK control copies
the rotation of the one before it. DEF bones form a plain root-to-tip
hierarchy for game export.
"""

import bpy

from ......base_rig import BaseRig
from ......utils.bones import set_bone_widget_transform
from ......utils.layers import ControlLayersOption
from ......utils.naming import strip_org, make_derived_name, make_deformer_name, insert_before_lr
from ......utils.rig import connected_children_names
from ......utils.widgets_basic import create_circle_widget
from ......rigs.widgets import create_ball_socket_widget

from .face_utils import FaceRigMixin


class Rig(FaceRigMixin, BaseRig):
    """Tongue like the Rigify tail: curl master and FK controls, root to tip."""

    def find_org_bones(self, pose_bone):
        return [pose_bone.name] + connected_children_names(self.obj, pose_bone.name)

    def initialize(self):
        self.base = strip_org(self.bones.org[0])
        count = len(self.bones.org)
        self.first_curl = count - min(self.params.tongue_ik_bones or count, count)

    # --------------------------------------------------------------- bones

    def generate_bones(self):
        orgs = self.bones.org
        ctrl = self.bones.ctrl
        self.org_parent = self.get_bone_parent(orgs[0])

        ctrl.master = self.copy_bone(orgs[self.first_curl], insert_before_lr(self.base, '_master'))
        ctrl.fk = [self.copy_bone(b, strip_org(b)) for b in orgs]
        # Marks the tip: the master widget is drawn here
        tip = self.get_bone(orgs[-1])
        self.bones.mch.tip = self.make_point_bone(
            orgs[-1], make_derived_name(insert_before_lr(self.base, '_tip'), 'mch'),
            tip.tail.copy(), tip.length * 0.5)
        self.bones.deform = [self.copy_bone(b, make_deformer_name(strip_org(b))) for b in orgs]

    def parent_bones(self):
        ctrl = self.bones.ctrl
        self.set_bone_parent(ctrl.master, self.org_parent)
        self.set_bone_parent(ctrl.fk[0], self.org_parent)
        for prev, fk in zip(ctrl.fk, ctrl.fk[1:]):
            self.set_bone_parent(fk, prev)
        self.set_bone_parent(self.bones.mch.tip, ctrl.fk[-1])

        deform = self.bones.deform
        self.set_bone_parent(deform[0], self.bones.org[0])
        for prev, def_bone in zip(deform, deform[1:]):
            self.set_bone_parent(def_bone, prev, use_connect=True)

    # ----------------------------------------------------------- configure

    def configure_bones(self):
        ctrl = self.bones.ctrl
        self.get_bone(ctrl.master).lock_location = (True, True, True)
        ControlLayersOption.SKIN_PRIMARY.assign_rig(self, [ctrl.master])
        ControlLayersOption.SKIN_SECONDARY.assign_rig(self, ctrl.fk)

    # ----------------------------------------------------------------- rig

    def rig_bones(self):
        ctrl = self.bones.ctrl
        # Each curling FK repeats the rotation of the control before it
        sources = [ctrl.master] + ctrl.fk
        for k in range(self.first_curl, len(ctrl.fk)):
            source = sources[0] if k == self.first_curl else sources[k]
            self.make_constraint(ctrl.fk[k], 'COPY_ROTATION', source,
                                 use_xyz=tuple(self.params.tongue_curl_axes),
                                 space='LOCAL', mix_mode='BEFORE')

        for org, fk, def_bone in zip(self.bones.org, ctrl.fk, self.bones.deform):
            self.make_constraint(org, 'COPY_TRANSFORMS', fk)
            self.make_constraint(def_bone, 'COPY_TRANSFORMS', org)

    # ------------------------------------------------------------- widgets

    def generate_widgets(self):
        ctrl = self.bones.ctrl
        set_bone_widget_transform(self.obj, ctrl.master, self.bones.mch.tip)
        create_ball_socket_widget(self.obj, ctrl.master, size=0.7)
        for name in ctrl.fk:
            create_circle_widget(self.obj, name, radius=0.5, head_tail=0.75)

    # ---------------------------------------------------------- parameters

    @classmethod
    def add_parameters(cls, params):
        params.tongue_ik_bones = bpy.props.IntProperty(
            name="Master Curls Last", default=0, min=0,
            description="How many bones, counted from the tip, curl with the master. 0 = all")
        params.tongue_curl_axes = bpy.props.BoolVectorProperty(
            size=3, default=(True, False, False),
            description="Rotation axes that pass down the chain")
        ControlLayersOption.SKIN_PRIMARY.add_parameters(params)
        ControlLayersOption.SKIN_SECONDARY.add_parameters(params)

    @classmethod
    def parameters_ui(cls, layout, params):
        row = layout.row()
        row.prop(params, 'tongue_ik_bones')
        row.label(text="bones (0 = all)")
        row = layout.row(align=True)
        row.label(text="Curl Axes")
        for i, axis in enumerate('XYZ'):
            row.prop(params, 'tongue_curl_axes', index=i, toggle=True, text=axis)
        layout.label(text="Chain runs from the back of the tongue to the tip.", icon='INFO')
        ControlLayersOption.SKIN_PRIMARY.parameters_ui(layout, params)
        ControlLayersOption.SKIN_SECONDARY.parameters_ui(layout, params)


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def create_sample(obj):
    bpy.ops.object.mode_set(mode='EDIT')
    arm = obj.data
    bones = {}
    points = [(0, -0.02, 1.60), (0, -0.04, 1.605), (0, -0.06, 1.607), (0, -0.08, 1.603)]
    parent = None
    for i in range(3):
        bone = arm.edit_bones.new('tongue' + (f'.{i:03d}' if i else ''))
        bone.head, bone.tail, bone.roll = points[i], points[i + 1], 0.0
        bone.parent = parent
        bone.use_connect = parent is not None
        bones[bone.name] = bone.name
        parent = bone

    bpy.ops.object.mode_set(mode='OBJECT')
    obj.pose.bones['tongue'].rigify_type = 'snorki.face.tongue'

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
