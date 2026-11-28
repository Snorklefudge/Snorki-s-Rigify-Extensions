# SPDX-License-Identifier: GPL-2.0-or-later

"""Shared utilities for Snorki rig types."""

import json

import bpy


def get_parent_list(params, attr='extra_parents'):
    """Read the JSON-backed parent bone list from a params attribute."""
    raw = (getattr(params, attr, None) or "").strip()
    if not raw:
        return []
    try:
        return json.loads(raw)
    except Exception:
        return []


def set_parent_list(params, lst, attr='extra_parents'):
    """Write the parent bone list back as JSON."""
    setattr(params, attr, json.dumps(lst))


def resolve_parent_bones(edit_bones, meta_names):
    """
    Resolve a list of metarig bone names to their generated ORG- equivalents.
    Returns a list of resolved bone names, skipping any that can't be found.
    """
    result = []
    for meta_name in meta_names:
        if not meta_name:
            continue
        org_name = f"ORG-{meta_name}"
        if org_name in edit_bones:
            result.append(org_name)
        elif meta_name in edit_bones:
            result.append(meta_name)
        else:
            print(f"[Snorki Rigify Extensions] Warning: bone '{meta_name}' not found, skipping.")
    return result


# ---------------------------------------------------------------------------
# Parent list operators + UI (shared by all rig types)
# ---------------------------------------------------------------------------

class SNORKI_OT_parent_list_add(bpy.types.Operator):
    """Add all other selected pose bones to the active bone's parent list"""
    bl_idname  = "snorki_rigify.parent_list_add"
    bl_label   = "Add Selected Bone as Parent"
    bl_options = {'UNDO', 'INTERNAL'}

    attr: bpy.props.StringProperty(default='extra_parents')

    def execute(self, context):
        pb = context.active_pose_bone
        if not pb:
            self.report({'WARNING'}, "No active pose bone (use Pose Mode).")
            return {'CANCELLED'}

        selected = [b.name for b in (context.selected_pose_bones or []) if b != pb]
        if not selected:
            self.report({'WARNING'}, "Select another bone to add as parent.")
            return {'CANCELLED'}

        params = pb.rigify_parameters
        lst = get_parent_list(params, self.attr)
        new = [name for name in selected if name not in lst]
        if new:
            set_parent_list(params, lst + new, self.attr)
        return {'FINISHED'}


class SNORKI_OT_parent_list_remove(bpy.types.Operator):
    """Remove this entry from the parent list"""
    bl_idname  = "snorki_rigify.parent_list_remove"
    bl_label   = "Remove Parent"
    bl_options = {'UNDO', 'INTERNAL'}

    attr: bpy.props.StringProperty(default='extra_parents')
    index: bpy.props.IntProperty()

    def execute(self, context):
        pb = context.active_pose_bone
        if not pb:
            return {'CANCELLED'}
        lst = get_parent_list(pb.rigify_parameters, self.attr)
        if 0 <= self.index < len(lst):
            lst.pop(self.index)
            set_parent_list(pb.rigify_parameters, lst, self.attr)
        return {'FINISHED'}


def _bone_visible(pb):
    hidden = getattr(pb, 'hide', None)
    if hidden is None:
        hidden = pb.bone.hide
    if hidden:
        return False
    colls = pb.bone.collections
    return not colls or any(getattr(c, 'is_visible_effectively', c.is_visible) for c in colls)


def _bone_under_mouse(context, event, obj, skip):
    """
    Visible bone of obj closest to the mouse in a 3D viewport.
    Returns (name, region, mouse_xy, head_xy, tail_xy) in region pixels, or None.
    """
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    from mathutils import Vector
    from mathutils.geometry import intersect_point_line

    mx, my = event.mouse_x, event.mouse_y
    for area in context.window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if not region or not (region.x <= mx < region.x + region.width
                              and region.y <= my < region.y + region.height):
            continue
        rv3d = area.spaces.active.region_3d
        mouse = Vector((mx - region.x, my - region.y))
        best, best_dist = None, 15 * context.preferences.system.ui_scale
        for pb in obj.pose.bones:
            if pb.name == skip or not _bone_visible(pb):
                continue
            a = location_3d_to_region_2d(region, rv3d, obj.matrix_world @ pb.head)
            b = location_3d_to_region_2d(region, rv3d, obj.matrix_world @ pb.tail)
            if a is None or b is None:
                continue
            closest, t = intersect_point_line(mouse, a, b)
            closest = a if t < 0 else b if t > 1 else closest
            dist = (mouse - closest).length
            if dist < best_dist:
                best, best_dist = (pb.name, region, mouse, a, b), dist
        return best
    return None


def _draw_pick_overlay(op):
    """Hovered bone highlight + name label next to the cursor."""
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader

    hit = op.hover
    if not hit or bpy.context.region != hit[1]:
        return
    name, _region, mouse, a, b = hit
    scale = bpy.context.preferences.system.ui_scale

    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    shader.uniform_float("lineWidth", 4 * scale)
    shader.uniform_float("color", (1.0, 0.75, 0.1, 0.9))
    batch_for_shader(shader, 'LINES', {"pos": [a.to_3d(), b.to_3d()]}).draw(shader)

    font = 0
    blf.size(font, 13 * scale)
    width, height = blf.dimensions(font, name)
    x, y = mouse.x + 18 * scale, mouse.y - 22 * scale
    pad = 4 * scale
    box = [(x - pad, y - pad), (x + width + pad, y - pad),
           (x + width + pad, y + height + pad), (x - pad, y + height + pad)]
    flat = gpu.shader.from_builtin('UNIFORM_COLOR')
    flat.uniform_float("color", (0.0, 0.0, 0.0, 0.75))
    batch_for_shader(flat, 'TRI_FAN', {"pos": box}).draw(flat)
    blf.position(font, x, y, 0)
    blf.color(font, 1.0, 1.0, 1.0, 1.0)
    blf.draw(font, name)
    gpu.state.blend_set('NONE')


class SNORKI_OT_parent_list_pick(bpy.types.Operator):
    """Click bones in the 3D viewport to add them to the parent list"""
    bl_idname  = "snorki_rigify.parent_list_pick"
    bl_label   = "Pick Parent in Viewport"
    bl_options = {'UNDO', 'INTERNAL'}

    attr: bpy.props.StringProperty(default='extra_parents')

    def invoke(self, context, event):
        obj = context.active_object
        bone = context.active_bone
        if not obj or obj.type != 'ARMATURE' or not bone:
            self.report({'WARNING'}, "Select the rig bone first.")
            return {'CANCELLED'}
        self.obj_name, self.bone_name = obj.name, bone.name
        self.added = []
        self.hover = None
        self._draw_handle = bpy.types.SpaceView3D.draw_handler_add(
            _draw_pick_overlay, (self,), 'WINDOW', 'POST_PIXEL')
        context.window.cursor_modal_set('EYEDROPPER')
        self.status(context, None)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def status(self, context, hover):
        text = "Click a bone to add it as parent  |  Esc / Right-click: finish"
        if hover:
            text = f"{hover}  |  " + text
        context.workspace.status_text_set(text)

    def finish(self, context):
        bpy.types.SpaceView3D.draw_handler_remove(self._draw_handle, 'WINDOW')
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        for area in context.window.screen.areas:
            area.tag_redraw()
        if self.added:
            self.report({'INFO'}, "Added: " + ", ".join(self.added))
        return {'FINISHED'}

    def modal(self, context, event):
        obj = bpy.data.objects.get(self.obj_name)
        if not obj or self.bone_name not in obj.pose.bones:
            return self.finish(context)

        if event.type in {'ESC', 'RIGHTMOUSE', 'RET'} and event.value == 'PRESS':
            return self.finish(context)

        hit = _bone_under_mouse(context, event, obj, self.bone_name)
        hover = hit[0] if hit else None
        if event.type == 'MOUSEMOVE':
            if hit or self.hover:
                for area in context.window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()
            self.hover = hit
            self.status(context, hover)
        elif event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            if hover:
                params = obj.pose.bones[self.bone_name].rigify_parameters
                lst = get_parent_list(params, self.attr)
                if hover not in lst:
                    set_parent_list(params, lst + [hover], self.attr)
                    self.added.append(hover)
                for area in context.window.screen.areas:
                    if area.type == 'PROPERTIES':
                        area.tag_redraw()
            return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}


PARENT_LIST_ATTRS = ('extra_parents', 'extra_ik_parents')


def rig_owner(obj, bone_name):
    """Metarig bone that owns bone_name: itself or the nearest ancestor with a rig type."""
    pb = obj.pose.bones.get(bone_name)
    while pb and not pb.rigify_type:
        pb = pb.parent
    return pb.name if pb else None


def find_parent_cycle(obj, start):
    """
    Follow 'follows' links between rigs (metarig parent + extra parent lists)
    and return the first loop that comes back to start, e.g. [A, B, A], or None.
    """
    def links(owner):
        pb = obj.pose.bones[owner]
        names = [pb.parent.name] if pb.parent else []
        for attr in PARENT_LIST_ATTRS:
            names += get_parent_list(pb.rigify_parameters, attr)
        return [o for o in dict.fromkeys(rig_owner(obj, n) for n in names) if o and o != owner]

    stack = [(start, [start])]
    seen = set()
    while stack:
        owner, path = stack.pop()
        for nxt in links(owner):
            if nxt == start:
                return path + [start]
            if nxt not in seen:
                seen.add(nxt)
                stack.append((nxt, path + [nxt]))
    return None


def draw_parent_cycle_warning(layout):
    context = bpy.context
    obj = context.active_object
    bone = context.active_bone
    if not obj or obj.type != 'ARMATURE' or not bone:
        return
    cycle = find_parent_cycle(obj, bone.name)
    if cycle:
        col = layout.column(align=True)
        col.alert = True
        col.label(text="Parent loop: " + " → ".join(cycle), icon='ERROR')
        col.label(text="These rigs depend on each other and will jitter.")
        col.label(text="Remove one direction of the loop.")


def draw_parent_list(layout, params, attr, title, add_text, hint):
    """Draw the parent list box with add/remove buttons."""
    layout.label(text=title)
    box = layout.box()
    draw_parent_cycle_warning(box)

    lst = get_parent_list(params, attr)
    if not lst:
        box.label(text="No extra parents.", icon='INFO')
    for i, name in enumerate(lst):
        row = box.row(align=True)
        row.label(text=name, icon='BONE_DATA')
        op = row.operator(SNORKI_OT_parent_list_remove.bl_idname, text="", icon='X')
        op.attr = attr
        op.index = i

    row = box.row(align=True)
    op = row.operator(SNORKI_OT_parent_list_add.bl_idname, text=add_text, icon='ADD')
    op.attr = attr
    op = row.operator(SNORKI_OT_parent_list_pick.bl_idname, text="Pick", icon='EYEDROPPER')
    op.attr = attr
    box.label(text=hint, icon='INFO')
    box.label(text="Or click Pick, then click bones in the viewport (Esc to finish).",
              icon='EYEDROPPER')


classes = (
    SNORKI_OT_parent_list_add,
    SNORKI_OT_parent_list_remove,
    SNORKI_OT_parent_list_pick,
)


def register():
    for cls in classes:
        # Rigify may call register again (feature set reload): drop the stale class first
        module, op = cls.bl_idname.split('.')
        old = getattr(bpy.types, f"{module.upper()}_OT_{op}", None)
        if old is not None:
            bpy.utils.unregister_class(old)
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
