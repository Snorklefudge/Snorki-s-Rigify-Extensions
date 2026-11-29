# `snorki.face.tongue` — Setup Guide

A game-friendly tongue. The default Rigify tongue (`face.basic_tongue`) is built from the **tip to the root**, so its deform chain is upside down for game engines. This rig runs from the **root to the tip**: `DEF-tongue` → `DEF-tongue.001` → … → tip, the hierarchy Unity and Unreal expect. Deform bones are plain (no B-Bones).

---

## Metarig

A **connected chain** from the **back of the tongue** to the **tip**:

- Put the rig type `snorki.face.tongue` on the **first (back) bone** only
- Parent that bone to the **jaw**, so the tongue opens with the mouth
- Any number of bones works; 3–5 is a good default

### Converting an existing Rigify tongue

1. Edit Mode, select all tongue bones
2. Turn off **X-Axis Mirror** (it can undo the switch), then **Armature → Switch Direction**. The chain now runs back → tip, but the names are still reversed
3. Rename the bones so the back bone is `tongue`, then `tongue.001`, … up to the tip
4. Parent the back bone (`tongue`) to the jaw again (Switch Direction removes it)
5. Clear the old `face.basic_tongue` type, set `snorki.face.tongue` on the back bone

---

## Generated controls

Works like the Rigify tail (`spines.basic_tail`).

| Control | Name | Use |
|---|---|---|
| Master (ball, drawn at the tip) | `tongue_master` | **Rotate** to curl the tongue: the curl passes down the chain. Rotation only. Follows the jaw |
| FK (circles) | `tongue`, `tongue.001`, … | Rotate a segment. Its rotation also passes down to the bones after it, so rotating one FK curls the rest of the tongue from there |

## Options

| Option | What it does |
|---|---|
| **Master Curls Last** | How many bones, counted from the tip, curl. `3` = only the last 3 bones; the bones before them are plain FK. `0` = all bones |
| **Curl Axes** | Which rotation axes pass down the chain. Default X (curl up/down); add Z for side-to-side |

> **Tip:** for a tongue sticking out of the mouth, put a joint at the lips and set **Master Curls Last** to the number of bones outside the mouth. The curl then pivots at the lips and the bones inside stay put (still posable with FK).

## Weight painting

Only the `DEF-` bones deform: one per metarig tongue bone, parented root → tip.
