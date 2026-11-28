# SPDX-License-Identifier: GPL-2.0-or-later

import bpy

from .....base_rig import BaseRig
from .....utils.naming import strip_org, make_deformer_name
from .....utils.widgets import layout_widget_dropdown, create_registered_widget
from .....utils.switch_parent import SwitchParentBuilder

from .utils import get_parent_list, resolve_parent_bones, draw_parent_list


# ---------------------------------------------------------------------------
# Rig class
# ---------------------------------------------------------------------------

class Rig(BaseRig):
    """
    Prop bone with ORG / DEF / CTRL stack and switchable parent.
    The control bone gets the same name as the metarig bone.
    Extra parents are picked interactively in pose mode.
    """

    class CtrlBones(BaseRig.CtrlBones):
        master: str

    bones: BaseRig.ToplevelBones[str, 'Rig.CtrlBones', BaseRig.MchBones, str]

    def find_org_bones(self, pose_bone) -> str:
        return pose_bone.name

    def initialize(self):
        self.org_name = strip_org(self.bones.org)
        self.prop_make_deform = self.params.prop_make_deform

    # ---------------------------------------------------------------- bones

    def generate_bones(self):
        org = self.bones.org

        self.bones.ctrl.master = self.copy_bone(org, self.org_name, parent=True)

        if self.prop_make_deform:
            self.bones.deform = self.copy_bone(
                org, make_deformer_name(self.org_name), bbone=True)

        self._build_parent_switch(self.bones.ctrl.master)

    def _build_parent_switch(self, ctrl_name: str):
        pbuilder = SwitchParentBuilder(self.generator)

        org_parent = self.get_bone_parent(self.bones.org)
        extra = ([org_parent] if org_parent else []) + \
                resolve_parent_bones(self.obj.data.edit_bones, get_parent_list(self.params))

        pbuilder.build_child(
            self, ctrl_name,
            context_rig=self.rigify_parent, allow_self=True,
            prop_name=f"Parent ({ctrl_name})",
            extra_parents=extra,
            select_parent=org_parent,
            controls=lambda: self.bones.ctrl.flatten(),
        )

    # --------------------------------------------------------------- parenting

    def parent_bones(self):
        self.set_bone_parent(self.bones.org, self.bones.ctrl.master)
        if self.prop_make_deform:
            self.set_bone_parent(self.bones.deform, self.bones.org)

    # ------------------------------------------------------------- configure

    def configure_bones(self):
        self.copy_bone_properties(self.bones.org, self.bones.ctrl.master)

    # --------------------------------------------------------------- rig

    def rig_bones(self):
        self.make_constraint(self.bones.org, 'COPY_TRANSFORMS',
                             self.bones.ctrl.master, insert_index=0)

    # -------------------------------------------------------------- widgets

    def generate_widgets(self):
        create_registered_widget(self.obj, self.bones.ctrl.master, self.params.widget_type)

    # ----------------------------------------------------------- parameters

    @classmethod
    def add_parameters(cls, params):
        params.prop_make_deform = bpy.props.BoolProperty(
            name="Deform",
            default=True,
            description="Create a deform bone for the prop"
        )
        params.widget_type = bpy.props.StringProperty(
            name="Widget Type",
            default='cube',
            description="Choose the widget to create for the control bone"
        )
        params.extra_parents = bpy.props.StringProperty(
            name="Extra Parents",
            default="",
            description="JSON list of extra switchable parent bone names"
        )

    @classmethod
    def parameters_ui(cls, layout, params):
        layout.prop(params, "prop_make_deform")
        layout.separator()
        layout_widget_dropdown(layout, params, "widget_type")
        layout.separator()

        draw_parent_list(layout, params, 'extra_parents', "Extra Parent Bones:",
                         "Add Selected Bone as Parent",
                         "Select this bone + target bone, then click Add.")
        layout.label(text="'None' and 'root' are always included.", icon='INFO')


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def create_sample(obj):
    bpy.ops.object.mode_set(mode='EDIT')
    arm = obj.data
    bones = {}

    bone = arm.edit_bones.new('prop')
    bone.head[:] = 0.0000, 0.0000, 1.0000
    bone.tail[:] = 0.0000, 0.0000, 1.2000
    bone.roll = 0.0000
    bone.use_connect = False
    bones['prop'] = bone.name

    bpy.ops.object.mode_set(mode='OBJECT')
    pbone = obj.pose.bones[bones['prop']]
    pbone.rigify_type = 'snorki.switchable_parent'
    pbone.lock_location = (False, False, False)
    pbone.lock_rotation = (False, False, False)
    pbone.lock_rotation_w = False
    pbone.lock_scale = (False, False, False)
    pbone.rotation_mode = 'QUATERNION'

    bpy.ops.object.mode_set(mode='EDIT')
    for bone in arm.edit_bones:
        bone.select = False
        bone.select_head = False
        bone.select_tail = False
    for b in bones:
        bone = arm.edit_bones[bones[b]]
        bone.select = True
        bone.select_head = True
        bone.select_tail = True
        arm.edit_bones.active = bone
        if bcoll := arm.collections.active:
            bcoll.assign(bone)

    return bones
