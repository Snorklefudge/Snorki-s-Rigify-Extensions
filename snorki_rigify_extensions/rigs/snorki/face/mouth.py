# SPDX-License-Identifier: GPL-2.0-or-later

"""
snorki.face.mouth — game-friendly mouth rig.

Metarig layout: set this type on a 'mouth' bone. Its untyped children must be
exactly 4 lip chains (upper/lower × L/R), each starting at the middle of the lip
and ending at the mouth corner, all with the same bone count. Chains are
classified automatically: side from the corner X position, upper/lower from
height. Give any other child (teeth, tongue) its own rig type.

Generated: mouth master, upper/lower mid controls, L/R corner controls,
optional per-point tweaks, plain (non-bbone) stretchy DEF bones, and optional
sliders: corner follow jaw, lip roll, zipper L/R, sticky lips.
"""

import bpy
import math
from math import radians
from mathutils import Vector

from ......base_rig import BaseRig
from ......utils.bones import BoneDict, put_bone, align_bone_z_axis
from ......utils.errors import MetarigError
from ......utils.layers import ControlLayersOption
from ......utils.naming import (
    strip_org, make_derived_name, make_deformer_name, make_original_name)
from ......utils.widgets import widget_generator
from ......utils.widgets_basic import create_circle_widget, create_sphere_widget


FORWARD = Vector((0, -1, 0))
UP = Vector((0, 0, 1))
SIDES = ('L', 'R')
LIPS = ('upper', 'lower')


class Point:
    """One point on the lip line: lip center, inner chain joint or corner."""

    def __init__(self, name, pos, src, lip, side, k):
        self.name = name    # base name, also used for the tweak control
        self.pos = pos      # rest position (armature space)
        self.src = src      # ORG bone whose orientation the point bones copy
        self.lip = lip      # 'upper' / 'lower' / 'corner'
        self.side = side    # 'L' / 'R' / 'C' (lip center)
        self.k = k          # index from lip center (0) to corner (n)
        self.t = 0.0        # 0 at mid control, 1 at corner (by chain length)
        self.arm = None     # MCH: Armature-blend between mid and corner control
        self.mod = None     # MCH: carries lip roll + zipper/sticky
        self.tweak = None   # tweak control
        self.zip_mid = None  # MCH: midpoint between this and the opposite lip point
        self.normal = FORWARD  # outward face direction at this point

    @property
    def is_corner(self):
        return self.lip == 'corner'

    @property
    def is_center(self):
        return self.side == 'C'

    @property
    def roll_sign(self):
        # Positive slider = curl outward on both lips and both sides.
        sign = -1.0 if self.side == 'R' else 1.0
        return -sign if self.lip == 'upper' else sign


@widget_generator
def create_polyline_widget(geom, *, points, cyclic=False):
    geom.verts.extend(points)
    count = len(points)
    geom.edges.extend((i, (i + 1) % count) for i in range(count if cyclic else count - 1))


class Rig(BaseRig):
    """Mouth with corner/mid/tweak controls and lip sliders."""

    # ------------------------------------------------------------ discovery

    @staticmethod
    def _jaw_org_name(obj, params):
        name = (params.mouth_jaw_bone or "").strip()
        if not name:
            return None
        for candidate in (make_original_name(name), name):
            if candidate in obj.data.bones:
                return candidate
        raise MetarigError(f"snorki.face.mouth: jaw bone '{name}' not found")

    def find_org_bones(self, pose_bone):
        obj = pose_bone.id_data
        jaw = self._jaw_org_name(obj, self.params)

        def is_lip(bone):
            return bone.name != jaw and not obj.pose.bones[bone.name].rigify_type

        chains = []
        for child in filter(is_lip, pose_bone.bone.children):
            chain = [child.name]
            bone = child
            while len(kids := [c for c in bone.children if is_lip(c)]) == 1:
                bone = kids[0]
                chain.append(bone.name)
            chains.append(chain)

        by_side = {'L': [], 'R': []}
        for chain in chains:
            corner_x = obj.data.bones[chain[-1]].tail_local.x
            by_side['L' if corner_x > 0 else 'R'].append(chain)

        if any(len(lst) != 2 for lst in by_side.values()):
            raise MetarigError(
                f"snorki.face.mouth ({strip_org(pose_bone.name)}): expected 2 untyped lip "
                f"chains per side (upper + lower) as children, found "
                f"L: {len(by_side['L'])}, R: {len(by_side['R'])}. "
                f"Give other children (teeth, tongue) their own rig type.")

        def avg_z(chain):
            return sum(obj.data.bones[b].head_local.z for b in chain) / len(chain)

        found = {}
        for side, lst in by_side.items():
            lst.sort(key=avg_z, reverse=True)
            found[f'upper_{side.lower()}'], found[f'lower_{side.lower()}'] = lst

        return BoneDict(main=pose_bone.name, **found)

    def initialize(self):
        org = self.bones.org
        self.n = len(org.upper_l)
        if any(len(org[k]) != self.n for k in ('upper_r', 'lower_l', 'lower_r')):
            raise MetarigError(
                f"snorki.face.mouth ({strip_org(org.main)}): all 4 lip chains need "
                f"the same number of bones")

        p = self.params
        self.base = strip_org(org.main)
        self.jaw = self._jaw_org_name(self.obj, p)
        self.use_tweaks = p.mouth_use_tweaks
        self.use_roll = p.mouth_use_lip_roll
        self.use_zipper = p.mouth_use_zipper
        self.use_close = p.mouth_use_close
        self.use_sticky = p.mouth_use_sticky
        self.use_pucker = p.mouth_use_pucker
        self.use_slide = p.mouth_use_corner_slide
        self.use_follow_slider = p.mouth_use_follow_slider and self.jaw is not None
        self.use_zip_mid = self.use_zipper or self.use_close or self.use_sticky

    # ------------------------------------------------------------- helpers

    def chain(self, lip, side):
        return self.bones.org[f'{lip}_{side.lower()}']

    def point_at(self, lip, side, k):
        if k == 0:
            return self.points[('C', lip)]
        if k == self.n:
            return self.points[('corner', side)]
        return self.points[(lip, side, k)]

    def lip_ctrl(self, lip):
        return self.bones.ctrl[lip]

    def corner_ctrl(self, side):
        return self.bones.ctrl[f'corner_{side}']

    def corner_out(self, side):
        """Final corner transform (after sliding on the face)."""
        return self.bones.mch[f'slide_{side}'] if self.use_slide else self.corner_ctrl(side)

    def out(self, pt):
        """Bone that DEF bones attach to for this point."""
        if pt.tweak:
            return pt.tweak
        return self.corner_out(pt.side) if pt.is_corner else pt.mod

    def add_shape(self, key, pucker, funnel):
        """MCH layer under a main control, offset by the pucker/funnel sliders."""
        ctrl_name = self.bones.ctrl[key]
        name = self.copy_bone(ctrl_name, make_derived_name(ctrl_name, 'mch', '_shape'))
        to_local = self.get_bone(name).matrix.to_3x3().inverted()
        self.shapes[key] = (name, to_local @ pucker, to_local @ funnel)

    def parent_with_shape(self, key, space):
        """Parent the control (through its shape layer, if any) into space."""
        if key in self.shapes:
            self.set_bone_parent(self.shapes[key][0], space)
            space = self.shapes[key][0]
        self.set_bone_parent(self.bones.ctrl[key], space)

    def zip_input(self, pt):
        """Point position before roll/zip, used to compute the zip midpoint."""
        return self.lip_ctrl(pt.lip) if pt.is_center else pt.arm

    def opposite(self, pt):
        other = 'lower' if pt.lip == 'upper' else 'upper'
        return self.point_at(other, pt.side, pt.k)

    def free_bone(self, name):
        """Unparented bone driven by constraints only (no auto root parent)."""
        self.set_bone_parent(name, None)
        self.generator.disable_auto_parent(name)

    def make_control(self, name, pos, length, direction=FORWARD):
        name = self.copy_bone(self.bones.org.main, name)
        bone = self.get_bone(name)
        bone.head = pos
        bone.tail = pos + direction * length
        align_bone_z_axis(self.obj, name, UP)
        return name

    def make_point_bone(self, src, name, pos, length):
        name = self.copy_bone(src, name, length=length)
        put_bone(self.obj, name, pos)
        return name

    def make_armature(self, bone, targets):
        con = self.make_constraint(
            bone, 'ARMATURE', targets=targets, use_deform_preserve_volume=True)
        self.make_constraint(bone, 'LIMIT_ROTATION')
        return con

    # --------------------------------------------------------------- bones

    def generate_bones(self):
        org, ctrl, mch = self.bones.org, self.bones.ctrl, self.bones.mch
        n = self.n

        def head(b): return self.get_bone(b).head.copy()
        def tail(b): return self.get_bone(b).tail.copy()

        self.mouth_parent = self.get_bone_parent(org.main)

        center = {lip: (head(self.chain(lip, 'L')[0]) + head(self.chain(lip, 'R')[0])) / 2
                  for lip in LIPS}
        corner = {s: (tail(self.chain('upper', s)[-1]) + tail(self.chain('lower', s)[-1])) / 2
                  for s in SIDES}
        width = (corner['L'] - corner['R']).length

        # Lip points
        self.points = {}

        def add(key, *args):
            self.points[key] = pt = Point(*args)
            return pt

        for lip in LIPS:
            add(('C', lip), f"{self.base}_{lip}_tweak", center[lip],
                self.chain(lip, 'L')[0], lip, 'C', 0)
            for s in SIDES:
                chain = self.chain(lip, s)
                lengths = [self.get_bone(b).length for b in chain]
                for k in range(1, n):
                    pt = add((lip, s, k), strip_org(chain[k]), head(chain[k]), chain[k], lip, s, k)
                    pt.t = sum(lengths[:k]) / sum(lengths)
        for s in SIDES:
            add(('corner', s), f"{self.base}_corner_tweak.{s}", corner[s],
                self.chain('upper', s)[-1], 'corner', s, n)

        # Lip lines (R corner -> L corner) and outward normals
        self.width = width
        self.mid = (center['upper'] + center['lower']) / 2
        self.lines = {lip: [self.point_at(lip, 'R', k) for k in range(n, 0, -1)] +
                           [self.point_at(lip, 'L', k) for k in range(0, n + 1)]
                      for lip in LIPS}
        for lip in LIPS:
            line = self.lines[lip]
            for i, pt in enumerate(line):
                if pt.is_corner:
                    inner = [self.point_at(l, pt.side, n - 1).pos for l in LIPS]
                    tangent = pt.pos - (inner[0] + inner[1]) / 2
                    if pt.side == 'R':
                        tangent = -tangent
                else:
                    tangent = line[i + 1].pos - line[i - 1].pos
                normal = tangent.cross(UP).normalized()
                pt.normal = normal if normal.dot(FORWARD) >= 0 else -normal

        # Main controls
        ctrl.master = self.make_control(self.base, self.mid, width * 0.5)
        for lip in LIPS:
            ctrl[lip] = self.make_control(f"{self.base}_{lip}", center[lip], width * 0.15,
                                          self.points[('C', lip)].normal)
        for s in SIDES:
            ctrl[f'corner_{s}'] = self.make_control(
                f"{self.base}_corner.{s}", corner[s], width * 0.15,
                self.points[('corner', s)].normal)

        # Jaw follow
        if self.jaw:
            mch.jaw = self.copy_bone(self.jaw, make_derived_name(self.base, 'mch', '_jaw'))
            for s in SIDES:
                mch[f'corner_{s}'] = self.copy_bone(
                    self.corner_ctrl(s), make_derived_name(self.corner_ctrl(s), 'mch'))

        # Pucker / funnel offsets for the main controls
        self.shapes = {}
        if self.use_pucker:
            for lip, sign in (('upper', 1), ('lower', -1)):
                self.add_shape(lip, pucker=FORWARD * width * 0.15,
                               funnel=FORWARD * width * 0.1 + UP * (sign * width * 0.06))
            for s in SIDES:
                inward = self.mid - corner[s]
                self.add_shape(f'corner_{s}', pucker=inward * 0.4, funnel=inward * 0.25)

        # Corner slide: keep corners on a sphere fitted to the lip curvature
        self.slide_radius = {}
        if self.use_slide:
            back = -FORWARD
            half = width / 2
            depth_offset = max(((corner['L'] + corner['R']) / 2 - self.mid).dot(back), width * 0.05)
            depth = min((half * half + depth_offset * depth_offset) / (2 * depth_offset), width * 3)
            pivot = self.mid + back * depth
            for s in SIDES:
                c = self.corner_ctrl(s)
                mch[f'pivot_{s}'] = self.make_point_bone(
                    c, make_derived_name(c, 'mch', '_pivot'), pivot, width * 0.1)
                mch[f'slide_{s}'] = self.copy_bone(c, make_derived_name(c, 'mch', '_slide'))
                self.slide_radius[s] = (corner[s] - pivot).length

        size = width * 0.08
        for pt in self.points.values():
            if not pt.is_corner:
                if not pt.is_center:
                    pt.arm = self.make_point_bone(
                        pt.src, make_derived_name(pt.name, 'mch', '_arm'), pt.pos, size)
                pt.mod = self.make_point_bone(
                    pt.src, make_derived_name(pt.name, 'mch', '_mod'), pt.pos, size)
            if self.use_tweaks:
                pt.tweak = self.make_point_bone(pt.src, pt.name, pt.pos, size)
        ctrl.tweaks = [pt.tweak for pt in self.points.values() if pt.tweak]

        if self.use_zip_mid:
            for pt in self.points.values():
                if pt.lip == 'upper':
                    low = self.opposite(pt)
                    pt.zip_mid = low.zip_mid = self.make_point_bone(
                        pt.src, make_derived_name(pt.name, 'mch', '_zip'),
                        (pt.pos + low.pos) / 2, size)

        # Deform: one plain bone per lip ORG bone, stretching point to point
        self.def_links = []
        for lip in LIPS:
            for s in SIDES:
                for k, org_bone in enumerate(self.chain(lip, s)):
                    def_bone = self.copy_bone(org_bone, make_deformer_name(strip_org(org_bone)))
                    self.def_links.append((def_bone, org_bone,
                                           self.point_at(lip, s, k), self.point_at(lip, s, k + 1)))
        self.bones.deform = [link[0] for link in self.def_links]

    def parent_bones(self):
        org, ctrl, mch = self.bones.org, self.bones.ctrl, self.bones.mch

        self.set_bone_parent(ctrl.master, self.mouth_parent)
        self.set_bone_parent(org.main, ctrl.master)
        self.parent_with_shape('upper', ctrl.master)
        self.parent_with_shape('lower', mch.jaw if self.jaw else ctrl.master)

        if self.jaw:
            self.set_bone_parent(mch.jaw, ctrl.master)

        for s in SIDES:
            space = ctrl.master
            if self.jaw:
                space = mch[f'corner_{s}']
                self.free_bone(space)
            self.parent_with_shape(f'corner_{s}', space)
            if self.use_slide:
                self.set_bone_parent(mch[f'pivot_{s}'], space)
                self.free_bone(mch[f'slide_{s}'])

        for pt in self.points.values():
            if pt.arm:
                self.free_bone(pt.arm)
            if pt.mod:
                self.set_bone_parent(pt.mod, pt.arm or self.lip_ctrl(pt.lip))
            if pt.tweak:
                self.set_bone_parent(
                    pt.tweak, self.corner_out(pt.side) if pt.is_corner else pt.mod)
            if pt.zip_mid and pt.lip == 'upper':
                self.free_bone(pt.zip_mid)

        for def_bone, _org, start, _end in self.def_links:
            self.set_bone_parent(def_bone, self.out(start))

    # ----------------------------------------------------------- configure

    def configure_bones(self):
        ctrl = self.bones.ctrl
        master = ctrl.master
        panel = self.script.panel_with_selected_check(self, ctrl.flatten())

        def prop(name, default=0.0, lo=0.0, description=None):
            self.make_property(master, name, default, min=lo, max=1.0, description=description)

        if self.use_close:
            prop('mouth_close', description="Close the lips, independent of the jaw")
        if self.use_zip_mid:
            prop('lip_meet_height', 0.5,
                 description="Where closing lips meet: 0 = upper lip, 1 = lower lip")
        if self.use_zipper:
            for s in SIDES:
                prop(f'zipper_{s}', description="Close the lips from the corner towards the center")
        if self.use_sticky:
            prop('sticky_lips', description="Lips that are nearly touching stick together")
        if self.use_pucker:
            prop('pucker', description="Corners in, lips forward")
            prop('funnel', description="Corners in, lips forward, open and curled out")
        if self.use_roll:
            for lip in LIPS:
                prop(f'lip_roll_{lip}', lo=-1.0,
                     description="Curl the lip: positive = outward, negative = inward")
            for pt in self.points.values():
                if pt.mod:
                    self.get_bone(pt.mod).rotation_mode = 'XYZ'
        if self.use_follow_slider:
            prop('corner_follow_jaw', self.params.mouth_corner_follow,
                 description="How much the mouth corners follow the jaw")

        self.draw_panel(panel, master)

        ControlLayersOption.SKIN_PRIMARY.assign_rig(
            self, [master, ctrl.upper, ctrl.lower] + [self.corner_ctrl(s) for s in SIDES])
        ControlLayersOption.SKIN_SECONDARY.assign_rig(self, ctrl.tweaks)

    def draw_panel(self, panel, master):
        """Slider panel: one box per group, paired sliders side by side."""

        def section(title, icon, rows):
            rows = [[item for item in row if item] for row in rows]
            rows = [row for row in rows if row]
            if not rows:
                return
            box = panel.add_nested_layout('box', {})
            box.add_line(f"{box.layout}.label(text={title!r}, icon={icon!r})")
            col = box.column(align=True)
            for row in rows:
                line = col.row(align=True)
                for name, text in row:
                    line.custom_prop(master, name, text=text, slider=True)

        def item(enabled, name, text):
            return (name, text) if enabled else None

        section("Mouth", 'MESH_CIRCLE', [
            [item(self.use_close, 'mouth_close', "Close"),
             item(self.use_zip_mid, 'lip_meet_height', "Meet Height")],
            [item(self.use_zipper, 'zipper_L', "Zipper L"),
             item(self.use_zipper, 'zipper_R', "Zipper R")],
            [item(self.use_sticky, 'sticky_lips', "Sticky Lips")],
        ])
        section("Shape", 'MOD_SMOOTH', [
            [item(self.use_pucker, 'pucker', "Pucker"),
             item(self.use_pucker, 'funnel', "Funnel")],
            [item(self.use_roll, 'lip_roll_upper', "Upper Roll"),
             item(self.use_roll, 'lip_roll_lower', "Lower Roll")],
        ])
        section("Jaw", 'CON_FOLLOWPATH', [
            [item(self.use_follow_slider, 'corner_follow_jaw', "Corner Follow Jaw")],
        ])

    # ----------------------------------------------------------------- rig

    def rig_bones(self):
        ctrl, mch = self.bones.ctrl, self.bones.mch
        master = ctrl.master

        if self.jaw:
            self.make_constraint(mch.jaw, 'COPY_TRANSFORMS', self.jaw,
                                 owner_space='LOCAL', target_space='LOCAL')
            follow = self.params.mouth_corner_follow
            for s in SIDES:
                con = self.make_armature(mch[f'corner_{s}'],
                                         [(master, 1 - follow), (mch.jaw, follow)])
                if self.use_follow_slider:
                    var = [(master, 'corner_follow_jaw')]
                    self.make_driver(con.targets[0], 'weight', expression='1 - var', variables=var)
                    self.make_driver(con.targets[1], 'weight', variables=var)

        shape_vars = {'p': (master, 'pucker'), 'f': (master, 'funnel')}
        for shape, pucker, funnel in self.shapes.values():
            for i in range(3):
                self.make_driver(shape, 'location', index=i,
                                 expression=f'p * {pucker[i]:.6f} + f * {funnel[i]:.6f}',
                                 variables=shape_vars)

        for s in self.slide_radius:
            slide = mch[f'slide_{s}']
            self.make_constraint(slide, 'COPY_TRANSFORMS', self.corner_ctrl(s))
            self.make_constraint(slide, 'LIMIT_DISTANCE', mch[f'pivot_{s}'], space='POSE',
                                 distance=self.slide_radius[s], limit_mode='LIMITDIST_ONSURFACE')

        for pt in self.points.values():
            if pt.arm:
                self.make_armature(pt.arm, [(self.lip_ctrl(pt.lip), 1 - pt.t),
                                            (self.corner_out(pt.side), pt.t)])

            if pt.mod and self.use_roll:
                angle = pt.roll_sign * self.params.mouth_roll_angle
                variables = {'r': (master, f'lip_roll_{pt.lip}')}
                roll = 'r'
                if self.use_pucker:
                    # Funnel also curls the lips outward
                    variables['f'] = (master, 'funnel')
                    roll = '(r + f * 0.5)'
                self.make_driver(pt.mod, 'rotation_euler', index=1,
                                 expression=f'{roll} * {angle:.6f}', variables=variables)

            if pt.zip_mid:
                if pt.lip == 'upper':
                    self.make_constraint(pt.zip_mid, 'COPY_LOCATION', self.zip_input(pt))
                    con = self.make_constraint(pt.zip_mid, 'COPY_LOCATION',
                                               self.zip_input(self.opposite(pt)))
                    self.make_driver(con, 'influence', variables=[(master, 'lip_meet_height')])
                con = self.make_constraint(pt.mod, 'COPY_LOCATION', pt.zip_mid)
                expression, variables = self.zip_driver(pt)
                self.make_driver(con, 'influence', expression=expression, variables=variables)

        for def_bone, org_bone, _start, end in self.def_links:
            self.make_constraint(def_bone, 'STRETCH_TO', self.out(end),
                                 volume='NO_VOLUME', keep_axis='SWING_Y')
            self.make_constraint(org_bone, 'COPY_TRANSFORMS', def_bone)

    def zip_driver(self, pt):
        """Influence of the 'close lips' constraint = max(close, zipper, sticky)."""
        master = self.bones.ctrl.master
        n = self.n
        terms, variables = [], {}

        if self.use_zipper:
            if pt.is_center:
                variables['zl'] = (master, 'zipper_L')
                variables['zr'] = (master, 'zipper_R')
                z = 'max(zl, zr)'
            else:
                variables['z'] = (master, f'zipper_{pt.side}')
                z = 'z'
            # Points close one by one from the corner: d = 1 next to the corner
            d = n - pt.k
            terms.append(f'min(max({z} * {n} - {d - 1}, 0), 1)')

        if self.use_sticky:
            # Stick while the lip gap at this point (before closing) is small.
            # Points near the corner hold on longer.
            upper = pt if pt.lip == 'upper' else self.opposite(pt)
            variables['s'] = (master, 'sticky_lips')
            variables['g'] = {
                'type': 'LOC_DIFF',
                'targets': [{'bone_target': self.zip_input(upper)},
                            {'bone_target': self.zip_input(self.opposite(upper))}]}
            # LOC_DIFF is measured in world space, so include the rig object scale
            scale = self.obj.matrix_world.to_scale().x
            reach = scale * self.width * self.params.mouth_sticky_distance * (0.6 + 0.4 * pt.k / n)
            terms.append(f's * min(max(1 - g / {max(reach, 1e-6):.6f}, 0), 1)')

        if self.use_close:
            variables['c'] = (master, 'mouth_close')
            terms.append('c')

        expression = terms[0]
        for term in terms[1:]:
            expression = f'max({expression}, {term})'
        return expression, variables

    # ------------------------------------------------------------- widgets

    def generate_widgets(self):
        """Simple shapes that curve around the face: ellipse master, crescent mids."""
        ctrl = self.bones.ctrl
        half = self.width / 2
        front = self.width * 0.04
        corner_mid = (self.points[('corner', 'L')].pos + self.points[('corner', 'R')].pos) / 2
        depth = (corner_mid - self.mid).dot(-FORWARD)
        right = Vector((1, 0, 0))

        def on_face(x, z):
            """Point in the face plane, bent back like the lips so shapes wrap the face."""
            return (self.mid + right * x + UP * z
                    - FORWARD * (depth * (x / half) ** 2) + FORWARD * front)

        def lip_z(lip):
            return (self.points[('C', lip)].pos - self.mid).dot(UP)

        # Master: ellipse around the mouth
        height = lip_z('upper') - lip_z('lower')
        rx, rz = half * 1.3, height / 2 + self.width * 0.19
        steps = 32
        ellipse = [on_face(rx * math.cos(2 * math.pi * i / steps),
                           rz * math.sin(2 * math.pi * i / steps)) for i in range(steps)]
        self.make_shape_widget(ctrl.master, ellipse, cyclic=True)

        # Upper / lower mid: crescent above / below the lip, tapering at the ends
        span = half * 0.45
        for lip, sign in (('upper', 1), ('lower', -1)):
            base = lip_z(lip) + sign * self.width * 0.06
            xs = [span * (2 * i / 16 - 1) for i in range(17)]

            def arc(bulge):
                return [on_face(x, base + sign * self.width * bulge * (1 - (x / span) ** 2))
                        for x in xs]
            inner, outer = arc(0.02), arc(0.08)[-2:0:-1]
            self.make_shape_widget(ctrl[lip], inner + outer, cyclic=True)

        for s in SIDES:
            create_circle_widget(self.obj, self.corner_ctrl(s), radius=0.6, widget_force_new=True)
        for name in ctrl.tweaks:
            create_sphere_widget(self.obj, name, radius=0.5)

    def make_shape_widget(self, bone_name, points, cyclic=False):
        """Widget from an armature-space polyline, converted to the bone's space."""
        bone = self.obj.data.bones[bone_name]
        to_bone = bone.matrix_local.inverted()
        local = [(to_bone @ p) / bone.length for p in points]
        # Shape depends on the lip layout, so rebuild it on every generation
        create_polyline_widget(self.obj, bone_name, points=local, cyclic=cyclic,
                               widget_force_new=True)

    # ---------------------------------------------------------- parameters

    @classmethod
    def add_parameters(cls, params):
        params.mouth_jaw_bone = bpy.props.StringProperty(
            name="Jaw Bone",
            description="Metarig jaw bone (with its own rig type). Lower lip follows it")
        params.mouth_use_tweaks = bpy.props.BoolProperty(
            name="Tweak Controls", default=True,
            description="Create a small tweak control on every lip point")
        params.mouth_use_lip_roll = bpy.props.BoolProperty(
            name="Lip Roll", default=True,
            description="Upper/lower lip roll sliders")
        params.mouth_roll_angle = bpy.props.FloatProperty(
            name="Max Angle", default=radians(45), min=0, subtype='ANGLE',
            description="Lip roll rotation at slider value 1")
        params.mouth_use_zipper = bpy.props.BoolProperty(
            name="Zipper", default=True,
            description="Zipper L/R sliders that close the lips from the corners")
        params.mouth_use_close = bpy.props.BoolProperty(
            name="Mouth Close", default=True,
            description="Mouth Close + Lip Meet Height sliders")
        params.mouth_use_sticky = bpy.props.BoolProperty(
            name="Sticky Lips", default=True,
            description="Sticky lips slider: nearly touching lips stick together")
        params.mouth_sticky_distance = bpy.props.FloatProperty(
            name="Distance", default=0.15, min=0.01, max=1, subtype='FACTOR',
            description="Lip gap (fraction of mouth width) at which sticky lips let go")
        params.mouth_use_pucker = bpy.props.BoolProperty(
            name="Pucker / Funnel", default=True,
            description="Pucker and Funnel sliders")
        params.mouth_use_corner_slide = bpy.props.BoolProperty(
            name="Corners Slide on Face", default=True,
            description="Keep the corners on a curved surface fitted to the lips, "
                        "so they move around the face instead of straight out")
        params.mouth_use_follow_slider = bpy.props.BoolProperty(
            name="Corner Follow Slider", default=True,
            description="Animatable corner-follow-jaw slider (needs a jaw bone)")
        params.mouth_corner_follow = bpy.props.FloatProperty(
            name="Corner Follow Jaw", default=0.5, min=0, max=1, subtype='FACTOR',
            description="How much the corners follow the jaw (slider default)")

        ControlLayersOption.SKIN_PRIMARY.add_parameters(params)
        ControlLayersOption.SKIN_SECONDARY.add_parameters(params)

    @classmethod
    def parameters_ui(cls, layout, params):
        obj = bpy.context.active_object
        if obj and obj.type == 'ARMATURE':
            layout.prop_search(params, 'mouth_jaw_bone', obj.data, 'bones', text="Jaw")
        else:
            layout.prop(params, 'mouth_jaw_bone', text="Jaw")

        layout.prop(params, 'mouth_use_tweaks')

        row = layout.row()
        row.prop(params, 'mouth_use_lip_roll')
        sub = row.row()
        sub.active = params.mouth_use_lip_roll
        sub.prop(params, 'mouth_roll_angle')

        layout.prop(params, 'mouth_use_close')
        layout.prop(params, 'mouth_use_zipper')
        row = layout.row()
        row.prop(params, 'mouth_use_sticky')
        sub = row.row()
        sub.active = params.mouth_use_sticky
        sub.prop(params, 'mouth_sticky_distance', slider=True)
        layout.prop(params, 'mouth_use_pucker')
        layout.prop(params, 'mouth_use_corner_slide')

        col = layout.column()
        col.active = bool(params.mouth_jaw_bone)
        col.prop(params, 'mouth_use_follow_slider')
        col.prop(params, 'mouth_corner_follow', slider=True)
        if not params.mouth_jaw_bone:
            col.label(text="Corner follow needs a jaw bone.", icon='INFO')

        ControlLayersOption.SKIN_PRIMARY.parameters_ui(layout, params)
        ControlLayersOption.SKIN_SECONDARY.parameters_ui(layout, params)


# ---------------------------------------------------------------------------
# Sample
# ---------------------------------------------------------------------------

def create_sample(obj):
    bpy.ops.object.mode_set(mode='EDIT')
    arm = obj.data
    bones = {}

    def add(name, head, tail, parent, connect=False):
        bone = arm.edit_bones.new(name)
        bone.head, bone.tail, bone.roll = head, tail, 0.0
        bone.parent = arm.edit_bones[bones[parent]] if parent else None
        bone.use_connect = connect
        bones[name] = bone.name

    add('mouth', (0, -0.10, 1.70), (0, -0.10, 1.63), None)

    # Lip points from center (index 0) to corner (index 3), +X side
    lip_points = {
        'T': [(0, -0.120, 1.600), (0.015, -0.118, 1.602), (0.030, -0.112, 1.600), (0.045, -0.100, 1.590)],
        'B': [(0, -0.120, 1.580), (0.015, -0.118, 1.578), (0.030, -0.112, 1.582), (0.045, -0.100, 1.590)],
    }
    for tag, pts in lip_points.items():
        for side, sx in (('L', 1), ('R', -1)):
            parent = 'mouth'
            for i in range(3):
                name = f"lip.{tag}.{side}" + (f".{i:03d}" if i else "")
                head = (pts[i][0] * sx, pts[i][1], pts[i][2])
                tail = (pts[i + 1][0] * sx, pts[i + 1][1], pts[i + 1][2])
                add(name, head, tail, parent, connect=i > 0)
                parent = name

    bpy.ops.object.mode_set(mode='OBJECT')
    obj.pose.bones[bones['mouth']].rigify_type = 'snorki.face.mouth'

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
