# SPDX-License-Identifier: GPL-2.0-or-later

import bpy

from ......rigs.limbs.arm import Rig as ArmRig
from ......utils.switch_parent import SwitchParentBuilder

from ..utils import get_parent_list, resolve_parent_bones, draw_parent_list


# ---------------------------------------------------------------------------
# Rig subclass — registered as snorki.limbs.arm
# ---------------------------------------------------------------------------

class Rig(ArmRig):
    """
    Human arm rig with extra switchable IK hand parents.
    Identical to limbs.arm with an added parent picker in the UI.
    """

    def build_ik_parent_switch(self, pbuilder: SwitchParentBuilder):
        self.register_switch_parents(pbuilder)

        ctrl = self.bones.ctrl

        def master(): return self.bones.ctrl.master
        def controls(): return [ctrl.master] + self.get_all_ik_controls()

        extra = resolve_parent_bones(
            self.obj.data.edit_bones,
            get_parent_list(self.params, 'extra_ik_parents')
        )

        pbuilder.build_child(
            self, ctrl.ik, prop_bone=master, select_parent='root',
            prop_id='IK_parent', prop_name='IK Parent', controls=controls,
            extra_parents=extra,
        )

        pbuilder.build_child(
            self, ctrl.ik_pole, prop_bone=master, extra_parents=self.get_ik_pole_parents,
            prop_id='pole_parent', prop_name='Pole Parent', controls=controls,
            no_fix_rotation=True, no_fix_scale=True,
        )

    # ----------------------------------------------------------- parameters

    @classmethod
    def add_parameters(cls, params):
        super().add_parameters(params)

        params.extra_ik_parents = bpy.props.StringProperty(
            name="Extra IK Parents",
            default="",
            description="JSON list of extra IK hand parent bone names"
        )

    @classmethod
    def parameters_ui(cls, layout, params):
        super().parameters_ui(layout, params, end='Hand')

        layout.separator()
        draw_parent_list(layout, params, 'extra_ik_parents', "Extra IK Hand Parents:",
                         "Add Selected Bone as IK Parent",
                         "Select upper_arm bone + target, then click Add.")


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def create_sample(obj, limb=False):
    from ......rigs.limbs.arm import create_sample as arm_sample
    bones = arm_sample(obj, limb)
    bpy.ops.object.mode_set(mode='OBJECT')
    for bone_name in bones.values():
        pb = obj.pose.bones.get(bone_name)
        if pb and pb.rigify_type in ('limbs.arm', 'limbs.super_limb'):
            pb.rigify_type = 'snorki.limbs.arm'
            break
    bpy.ops.object.mode_set(mode='EDIT')
    return bones
