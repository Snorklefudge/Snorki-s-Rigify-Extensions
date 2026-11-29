# SPDX-License-Identifier: GPL-2.0-or-later

# Rigify reads this dict for the display name in preferences
rigify_info = {
    "name": "Snorki's Rigify Extensions",
    "author": "",
    "description": "Adds snorki.switchable_parent, snorki.limbs.arm and snorki.face (mouth, eye, brow, tongue) Rigify rig types",
    "version": (1, 3, 0),
    "blender": (4, 0, 0),
}


def register():
    from .rigs.snorki.utils import register
    register()


def unregister():
    from .rigs.snorki.utils import unregister
    unregister()
