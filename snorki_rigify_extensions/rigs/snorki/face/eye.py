# SPDX-License-Identifier: GPL-2.0-or-later

"""
snorki.face.eye — eye with look-at targets and blendshape eyelids.

Set this type on each eye bone (head in the eyeball center, tail out through
the pupil). Eyes that share the same metarig parent share one 'eyes_target'
control; every eye also gets its own target inside it.

Eyelids are shape keys: drag the lid control down to close (Close shape key)
or up to open wide (Wide shape key). Every listed shape key also gets a slider.
"""

import bpy
from math import pi, cos, sin
from mathutils import Vector

from ......base_rig import BaseRig
from ......utils.errors import MetarigError
from ......utils.layers import ControlLayersOption
from ......utils.mechanism import make_driver
from ......utils.naming import strip_org, make_derived_name, make_deformer_name, insert_before_lr
from ......utils.switch_parent import SwitchParentBuilder
from ......utils.widgets_basic import create_circle_widget

from .face_utils import UP, FaceRigMixin


RIGHT = Vector((1, 0, 0))


def split_names(text):
    return [name.strip() for name in (text or '').split(',') if name.strip()]


class Rig(FaceRigMixin, BaseRig):
    """Eye: FK control, aim target, shape key lid control."""

    def find_org_bones(self, pose_bone):
        return pose_bone.name

    def initialize(self):
        p = self.params
        org = self.bones.org
        self.base = strip_org(org)
        parent = self.obj.data.bones[org].parent
        self.org_parent = parent.name if parent else None
        self.use_target = p.eye_use_target
        self.close_key = p.eye_close_shape.strip()
        self.wide_key = p.eye_wide_shape.strip()
        self.extra_keys = [k for k in split_names(p.eye_extra_shapes)
                           if k not in (self.close_key, self.wide_key)]
        self.use_lid = bool(self.close_key or self.wide_key)
        self.master = None

    # ------------------------------------------------------------- helpers

    def eye_group(self):
        """Eye rigs with targets that share this eye's parent (they share one master)."""
        return [r for r in self.generator.rig_list
                if isinstance(r, Rig) and r.use_target and r.org_parent == self.org_parent]

    def group_forward(self):
        """Common look direction of the eye group, so targets sit straight ahead."""
        dirs = [(self.get_bone(r.bones.org).tail - self.get_bone(r.bones.org).head).normalized()
                for r in self.eye_group()]
        return (sum(dirs, Vector()) / len(dirs)).normalized()

    def all_controls(self):
        names = self.bones.ctrl.flatten()
        return names + ([self.master] if self.master else [])

    # --------------------------------------------------------------- bones

    def generate_bones(self):
        org = self.bones.org
        ctrl, mch = self.bones.ctrl, self.bones.mch
        bone = self.get_bone(org)
        self.length = bone.length
        self.head = bone.head.copy()
        self.direction = (bone.tail - bone.head).normalized()

        ctrl.eye = self.copy_bone(org, self.base)

        if self.use_target:
            # Target straight ahead; the track bone aims at it at rest, and the eye
            # control keeps its own rest rotation as an offset, so nothing turns at rest.
            forward = self.group_forward()
            self.target_pos = self.head + forward * self.length * self.params.eye_target_distance
            mch.track = self.make_control(org, make_derived_name(self.base, 'mch', '_track'),
                                          self.head, self.length, self.target_pos - self.head)
            ctrl.target = self.make_control(org, insert_before_lr(self.base, '_target'),
                                            self.target_pos, self.length * 0.3, forward)
            if self.eye_group()[0] is self:
                self.make_master()

        if self.use_lid:
            self.lid_center = self.head + self.direction * self.length * 1.05
            ctrl.lid = self.make_control(org, insert_before_lr(self.base, '_lid'),
                                         self.lid_center + UP * self.length * 0.9,
                                         self.length * 0.3, self.direction)

        self.bones.deform = self.copy_bone(org, make_deformer_name(self.base))

    def make_master(self):
        """Shared target in front of all eyes in the group (created by the first eye)."""
        group = self.eye_group()
        heads = [self.get_bone(r.bones.org).head for r in group]
        center = sum(heads, Vector()) / len(heads)
        direction = self.group_forward()
        pos = center + direction * self.length * self.params.eye_target_distance

        self.master = self.make_control(self.bones.org, 'eyes_target', pos,
                                        self.length * 0.5, direction)
        for rig in group:
            rig.master = self.master

        org_parent = self.org_parent
        SwitchParentBuilder(self.generator).build_child(
            self, self.master,
            context_rig=self.rigify_parent, allow_self=True,
            prop_name="Eyes Target Parent",
            extra_parents=[org_parent] if org_parent else [],
            select_parent=org_parent,
            controls=lambda: [n for r in group for n in r.all_controls()],
        )

    def parent_bones(self):
        ctrl, mch = self.bones.ctrl, self.bones.mch
        if self.use_target:
            self.set_bone_parent(mch.track, self.org_parent)
            self.set_bone_parent(ctrl.eye, mch.track)
            self.set_bone_parent(ctrl.target, self.master)
        else:
            self.set_bone_parent(ctrl.eye, self.org_parent)
        if self.use_lid:
            self.set_bone_parent(ctrl.lid, self.org_parent)
        self.set_bone_parent(self.bones.deform, self.bones.org)

    # ----------------------------------------------------------- configure

    def configure_bones(self):
        ctrl = self.bones.ctrl
        pb = self.obj.pose.bones

        pb[ctrl.eye].lock_location = (True, True, True)
        if self.use_target:
            pb[ctrl.target].lock_rotation = (True, True, True)
            pb[ctrl.target].lock_rotation_w = True
        if self.use_lid:
            lid = pb[ctrl.lid]
            lid.lock_location = (True, True, False)
            lid.lock_rotation = (True, True, True)
            lid.lock_rotation_w = True
            lid.lock_scale = (True, True, True)

        keys = [k for k in (self.close_key, self.wide_key) if k] + self.extra_keys
        if keys:
            panel = self.script.panel_with_selected_check(self, self.all_controls())
            box = panel.add_nested_layout('box', {})
            box.add_line(f"{box.layout}.label(text={self.base!r}, icon='HIDE_OFF')")
            col = box.column(align=True)
            for key in keys:
                self.make_property(ctrl.eye, key, 0.0, description=f"Shape key '{key}'")
                col.custom_prop(ctrl.eye, key, text=key, slider=True)

        primary = [ctrl.eye] + ([ctrl.lid] if self.use_lid else [])
        if self.master and self.master not in primary:
            primary.append(self.master)
        ControlLayersOption.SKIN_PRIMARY.assign_rig(self, primary)
        if self.use_target:
            ControlLayersOption.SKIN_SECONDARY.assign_rig(self, [ctrl.target])

    # ----------------------------------------------------------------- rig

    def rig_bones(self):
        ctrl, mch = self.bones.ctrl, self.bones.mch
        if self.use_target:
            self.make_constraint(mch.track, 'DAMPED_TRACK', ctrl.target)
        self.make_constraint(self.bones.org, 'COPY_TRANSFORMS', ctrl.eye)

        if self.use_lid:
            drag = self.length * 0.5
            self.make_constraint(
                ctrl.lid, 'LIMIT_LOCATION', owner_space='LOCAL', use_transform_limit=True,
                use_min_z=True, min_z=-drag if self.close_key else 0.0,
                use_max_z=True, max_z=drag if self.wide_key else 0.0)
        self.drive_shape_keys()

    def drive_shape_keys(self):
        ctrl = self.bones.ctrl
        drag = self.length * 0.5
        specs = []
        if self.close_key:
            specs.append((self.close_key, f'min(max(s - z / {drag:.6f}, 0), 1)'))
        if self.wide_key:
            specs.append((self.wide_key, f'min(max(s + z / {drag:.6f}, 0), 1)'))
        specs += [(key, 's') for key in self.extra_keys]
        if not specs:
            return

        meshes = [o for o in bpy.data.objects
                  if o.type == 'MESH' and o.data.shape_keys
                  and any(m.type == 'ARMATURE' and m.object == self.obj for m in o.modifiers)]
        for key, expression in specs:
            variables = {'s': (ctrl.eye, key)}
            if self.use_lid and 'z' in expression:
                variables['z'] = (ctrl.lid, '.location', 2)
            found = False
            for mesh in meshes:
                block = mesh.data.shape_keys.key_blocks.get(key)
                if block:
                    make_driver(block, 'value', expression=expression,
                                variables=variables, target_id=self.obj)
                    found = True
            if not found:
                print(f"[Snorki Rigify Extensions] {self.base}: shape key '{key}' not found on "
                      f"any mesh deformed by '{self.obj.name}'. Bind the mesh and generate again.")

    # ------------------------------------------------------------- widgets

    def generate_widgets(self):
        ctrl = self.bones.ctrl
        create_circle_widget(self.obj, ctrl.eye, radius=0.45, head_tail=1.0)

        if self.use_target:
            create_circle_widget(self.obj, ctrl.target, radius=0.8)
            if self.eye_group()[0] is self:
                self.make_master_widget()

        if self.use_lid:
            # Thin arc above the eye, shaped like an upper lid
            def arc(radius):
                return [self.lid_center + (RIGHT * cos(a) + UP * sin(a)) * radius
                        for a in (pi * (0.15 + 0.7 * i / 16) for i in range(17))]
            band = arc(self.length * 0.95) + arc(self.length * 0.8)[::-1]
            self.make_shape_widget(ctrl.lid, band, cyclic=True)

    def make_master_widget(self):
        """Capsule around all per-eye targets."""
        targets = [r.target_pos for r in self.eye_group()]
        left = max(targets, key=lambda p: p.x)
        right = min(targets, key=lambda p: p.x)
        radius = self.length * 0.45
        points = []
        for end, start_angle in ((left, -pi / 2), (right, pi / 2)):
            points += [end + (RIGHT * cos(start_angle + pi * i / 12) + UP * sin(start_angle + pi * i / 12)) * radius
                       for i in range(13)]
        self.make_shape_widget(self.master, points, cyclic=True)

    # ---------------------------------------------------------- parameters

    @classmethod
    def add_parameters(cls, params):
        params.eye_use_target = bpy.props.BoolProperty(
            name="Look-At Target", default=True,
            description="Aim the eye at a target. Eyes with the same parent share one "
                        "'eyes_target' control")
        params.eye_target_distance = bpy.props.FloatProperty(
            name="Target Distance", default=5.0, min=0.5,
            description="Distance of the targets in front of the eye, in eye bone lengths")
        params.eye_close_shape = bpy.props.StringProperty(
            name="Close Shape Key",
            description="Shape key that closes this eye. Driven by dragging the lid control down")
        params.eye_wide_shape = bpy.props.StringProperty(
            name="Wide Shape Key",
            description="Optional shape key that opens the eye wide. Driven by dragging the lid up")
        params.eye_extra_shapes = bpy.props.StringProperty(
            name="Extra Shape Keys",
            description="More eyelid shape keys, comma separated. Each gets a slider")
        ControlLayersOption.SKIN_PRIMARY.add_parameters(params)
        ControlLayersOption.SKIN_SECONDARY.add_parameters(params)

    @classmethod
    def parameters_ui(cls, layout, params):
        row = layout.row()
        row.prop(params, 'eye_use_target')
        sub = row.row()
        sub.active = params.eye_use_target
        sub.prop(params, 'eye_target_distance', text="Distance")

        layout.label(text="Eyelid Shape Keys:")
        col = layout.column(align=True)
        col.prop(params, 'eye_close_shape', text="Close", icon='SHAPEKEY_DATA')
        col.prop(params, 'eye_wide_shape', text="Wide", icon='SHAPEKEY_DATA')
        col.prop(params, 'eye_extra_shapes', text="Extra", icon='SHAPEKEY_DATA')
        layout.label(text="Mesh must be bound to the rig before generating.", icon='INFO')

        ControlLayersOption.SKIN_PRIMARY.parameters_ui(layout, params)
        ControlLayersOption.SKIN_SECONDARY.parameters_ui(layout, params)


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def create_sample(obj):
    bpy.ops.object.mode_set(mode='EDIT')
    arm = obj.data
    bones = {}
    for side, x in (('L', 0.035), ('R', -0.035)):
        bone = arm.edit_bones.new(f'eye.{side}')
        bone.head = (x, -0.08, 1.65)
        bone.tail = (x, -0.10, 1.65)
        bone.roll = 0.0
        bones[bone.name] = bone.name

    bpy.ops.object.mode_set(mode='OBJECT')
    for name in bones.values():
        obj.pose.bones[name].rigify_type = 'snorki.face.eye'
        obj.pose.bones[name].rigify_parameters.eye_close_shape = \
            'Blink_L' if name.endswith('L') else 'Blink_R'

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
