# `snorki.face.eye` and `snorki.face.brow` — Setup Guide

Game-friendly eye and brow rigs. Plain (non-B-Bone) deform bones, eyelids driven by shape keys.

---

## `snorki.face.eye`

### Metarig

One bone per eye, with the rig type `snorki.face.eye`:

- **head** in the center of the eyeball
- **tail** out through the pupil, in the direction the eye looks at rest
- parent: the face or head bone

Eyes with the **same parent** share one `eyes_target` control.

### Options

| Option | What it does |
|---|---|
| **Look-At Target** + Distance | Creates an aim target in front of the eye. Distance is measured in eye bone lengths. |
| **Close** | Shape key that closes this eye (e.g. `Blink_L`). Dragging the lid control **down** drives it. |
| **Wide** | Optional shape key that opens the eye wide. Dragging the lid control **up** drives it. |
| **Extra** | More eyelid shape keys, comma separated (e.g. `Squint_L, LowerLidUp_L`). Each gets a slider. |

### Shape keys: important

The rig adds drivers to shape keys on **every mesh that has an Armature modifier pointing to the generated rig**. So:

1. Generate the rig once.
2. Bind the mesh to it (Armature modifier) and create the shape keys with **exactly** the names you typed.
3. **Generate again.** The drivers are created now.

Missing shape keys are listed in the system console (Window → Toggle System Console). After adding new shape keys, generate again.

> For game export: drivers are not exported. Make sure your exporter bakes shape key animation (or bake it before export).

### Generated controls

| Control | Name (for bone `eye.L`) | Use |
|---|---|---|
| Eye | `eye.L` (ring in front of the eye) | Rotate the eye directly, on top of the target |
| Lid | `eye_lid.L` (arc above the eye) | Drag down = Close, drag up = Wide. Only moves up/down, limited to the shape key range |
| Eye target | `eye_target.L` (small circle) | Aim this eye only (cross-eyed, lazy eye) |
| Eyes target | `eyes_target` (capsule around both targets) | Aim both eyes together |

The targets sit straight ahead of the eyes. Eyes that point slightly outwards at rest (like cartoon eyes) keep their rest rotation; the target only adds the change in direction.

### Sliders

When any eye control is selected, the **Rig Main Properties** panel shows a box per eye with one slider per shape key. The slider and the lid control add together (clamped to 0–1).

**Eyes Target Parent** (same panel) switches the shared target between the face/head and the root, and can be keyframed.

---

## `snorki.face.brow`

### Metarig

A **connected chain** of bones along the brow, from the **inner end** (near the nose) to the **outer end**. Put the rig type `snorki.face.brow` on the **first (inner) bone** only. Any number of bones works; 3 is a good default. One rig per brow.

### Generated controls

| Control | Name (for bone `eyebrow.L`) | Use |
|---|---|---|
| Brow main (crescent above the brow) | `eyebrow.L` | Moves / rotates / scales the whole brow |
| Inner / outer (circles) | `eyebrow_inner.L`, `eyebrow_outer.L` | Move each end. Points in between follow smoothly, based on their distance along the brow |
| Tweaks (spheres) | `eyebrow_tweak.L`, `eyebrow_tweak.L.001`, …, `eyebrow_tweak_end.L.002` | Fine shaping per point (optional) |

### Weight painting

Only the `DEF-` bones deform: one per metarig brow bone. They stretch between the points (Stretch To, no volume change).
