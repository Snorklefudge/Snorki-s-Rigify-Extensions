# Snorki's Rigify Extensions

[![Ko-fi](https://img.shields.io/badge/Support%20me%20on-Ko--fi-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/snorklefudge)

A [Rigify](https://docs.blender.org/manual/en/latest/addons/rigging/rigify/index.html) feature set for Blender 5.0+ that adds custom rig types for switchable parent setups on props and limbs, plus game-friendly face rigs (mouth, eyes, brows, tongue).

---

## What's new in 1.3

- **New rig type `snorki.face.eye`:** one bone per eye, look-at targets, eyelids driven by your shape keys from a viewport lid control and sliders ([setup guide](docs/eye-brow.md))
- **New rig type `snorki.face.brow`:** brow chain with main, inner/outer and tweak controls ([setup guide](docs/eye-brow.md))
- **New rig type `snorki.face.tongue`:** root → tip tongue for game engines, tail-style FK with a curl master ([setup guide](docs/tongue.md))

## What's new in 1.2

- **New rig type `snorki.face.mouth`:** game-friendly mouth rig with corner/mid/tweak controls and sliders for close, zipper, sticky lips, pucker, funnel and lip roll ([setup guide](docs/mouth.md))
- **Pick parents in the viewport:** new **Pick** button next to **Add Selected** in `snorki.switchable_parent` and `snorki.limbs.arm`. Click bones in the 3D viewport; the hovered bone is highlighted with its name next to the cursor.
- **Parent loop warning:** the metarig panel warns when parents depend on each other (e.g. two hands parented to each other), which makes bones jitter
- Fixed a crash when adding parents outside Pose Mode, and feature set re-registration errors

---

## Rig Types

### `snorki.switchable_parent`

A full prop bone rig that generates an **ORG / DEF / MCH / CTRL** stack with a switchable parent dropdown in the rig's UI panel.

- Control bone gets the same name as the metarig bone
- Extra parent bones are added in Pose Mode: select them and click **Add**, or click **Pick** and click bones right in the 3D viewport
- Widget type picker with all standard Rigify widgets
- Optional deform bone
- Parent list survives rig regeneration
- If the bone is parented to other bones in the metarig, those parents are automatically included in the switch list
- Warns in the metarig panel when parents form a loop (e.g. a prop and a hand following each other), which would make the bones jitter

**Use case:** Props like weapons or tools — anything that needs to switch between hands or other attachment points.

https://github.com/user-attachments/assets/944031d0-651f-4718-8286-796200ce8f3e

---

### `snorki.limbs.arm`

An extended version of Rigify's built-in `limbs.arm` rig, identical in every way but with an extra **IK Hand parent picker** at the bottom of the parameters panel.

- All standard arm rig features (IK/FK, pole vector, tweak bones, wrist pivot, etc.)
- Extra IK hand parents are appended at the end of the parent list
- Parent list survives rig regeneration
- Same **Add** / **Pick** buttons as `snorki.switchable_parent`
- You can use this to parent one hand IK to another. Don't list both hands as each other's parent: that is a dependency loop and both will jitter. The metarig panel shows a red **Parent loop** warning when this happens.

**Use case:** Characters that need to grab objects or surfaces — adds custom bones like `sword`, `box`, or character bones as valid IK hand parents.

https://github.com/user-attachments/assets/aa055975-a466-4046-97ee-3be13a2c5919

---

### `snorki.face.mouth`

A complete mouth rig built from one bone. Uses plain (non-B-Bone) deform bones, so it exports cleanly to game engines (Unity / Unreal, e.g. via Game Rig Tools).

- **Metarig:** a `mouth` bone with 4 lip chains as children: upper L/R and lower L/R, each going from the middle of the lip to the corner. All chains need the same bone count. Side and upper/lower are detected from bone positions, so any names work.
- **Controls:** mouth master (ellipse), upper/lower mid controls (crescents), L/R corner controls, optional tweak per lip point. Widgets wrap around the curve of the face, and corner controls point out along the face surface.
- **Jaw:** pick your jaw bone (it needs its own rig type, e.g. `basic.super_copy`). The lower lip follows it, corners follow it by a set amount.
- **Sliders** (on the mouth master, grouped into Mouth / Shape / Jaw sections, each can be turned off in the metarig): Mouth Close + Lip Meet Height, Zipper L/R, Sticky Lips, Pucker, Funnel, Upper/Lower Lip Roll, Corner Follow Jaw
- Works on mouths modeled open: Mouth Close closes the lips without the jaw, and Sticky Lips only sticks lips that are nearly touching
- Any number of bones per lip chain (all 4 chains equal)
- Corners slide around the face instead of moving straight out
- Deform bones stretch between points (Stretch To, no volume change)
- Other children of the mouth bone (teeth, tongue) must have their own rig type, otherwise they are treated as lip chains

**Use case:** Stylized or cartoon characters for games that need expressive lips without B-Bones.

📖 **[Full setup guide →](docs/mouth.md)** (bone layout, jaw, options, sliders, weight painting, troubleshooting)

---

### `snorki.face.eye`

One bone per eye, with look-at targets and **shape key eyelids**.

- **Targets:** shared `eyes_target` for both eyes plus a per-eye target, with a keyframeable parent switch (face/head ↔ root). Eyes that point outwards at rest keep their rest pose.
- **Eyelids as shape keys:** drag the lid control down to close (Close shape key) or up to open wide (Wide shape key). Extra eyelid shape keys get sliders. Drivers are added automatically to every mesh bound to the rig.
- Eye control rotates on top of the target

**Use case:** Cartoon/game characters with blendshape blinks.

---

### `snorki.face.brow`

A brow chain (inner → outer) with a main control, inner/outer controls, smooth in-between points and optional tweaks. Plain stretchy deform bones.

**Use case:** Expressive brows for game characters, pairs with `snorki.face.mouth` and `snorki.face.eye`.

📖 **[Eye & brow setup guide →](docs/eye-brow.md)**

---

### `snorki.face.tongue`

A tongue chain from the root to the tip that works like the Rigify tail: FK controls whose rotation passes down the chain, and a master (drawn at the tip) that curls the tongue. You choose how many bones curl and on which axes. Unlike the default Rigify tongue (built tip → root, B-Bones), the deform bones are plain and form a plain root → tip hierarchy, which is what Unity and Unreal expect.

**Use case:** Game characters that need a simple, animator-friendly tongue.

📖 **[Tongue setup guide →](docs/tongue.md)**

---

## Installation

1. Download the latest release zip from [Releases](../../releases/latest)
2. Open Blender and make sure the **Rigify** addon is enabled
3. Go to **Edit → Preferences → Add-ons → Rigify** (expand it)
4. Under **Feature Sets**, click **Install Feature Set from File**
5. Select the downloaded zip
6. Enable the feature set in the list

The rig types will appear in the **Rigify Type** dropdown on any pose bone.

<img width="543" height="523" alt="snorki_feature_set" src="https://github.com/user-attachments/assets/fc6d9782-471f-47ac-9928-17af6007a331" />

---

## Usage

### snorki.switchable_parent

1. In the metarig, select a bone and set its Rigify Type to `snorki.switchable_parent`
2. Choose a **Widget Type** from the dropdown
3. To add extra parents, in Pose Mode with your prop bone active, either:
   - **Shift-click** the target bone(s) alongside your prop bone, then click **Add Selected Bone as Parent**, or
   - click **Pick**, then click the target bones in the 3D viewport (the hovered bone is highlighted and its name shows next to the cursor). Press **Esc** or right-click to finish.
4. Generate the rig — the Parent dropdown appears in the **Rig Main Properties** panel

<img width="572" height="356" alt="snorki_switchable_parent" src="https://github.com/user-attachments/assets/f8285ac4-a779-4c4a-80f4-d1fd6be9339d" />

### snorki.limbs.arm

1. Set your upper arm bone's Rigify Type to `snorki.limbs.arm` instead of `limbs.arm`
2. Scroll to the bottom of the parameters panel
3. Add extra IK parents the same way as above
4. Generate the rig — extra parents appear at the end of the **IK Parent** dropdown

<img width="572" height="586" alt="snorki_limbs_arm" src="https://github.com/user-attachments/assets/c02d9e0c-77f2-48c1-8577-c603fb7feb18" />


### snorki.face.mouth

1. Make a `mouth` bone (e.g. under the head) and parent 4 lip chains to it (upper L/R, lower L/R, from lip middle to corner)
2. Set the `mouth` bone's Rigify Type to `snorki.face.mouth`
3. Pick the **Jaw** bone and turn the controls/sliders you need on or off
4. Generate the rig. Sliders appear in **Rig Main Properties** when a mouth control is selected

See the **[mouth setup guide](docs/mouth.md)** for details.

### snorki.face.eye

1. Set each eye bone (head in the eyeball center, tail through the pupil) to `snorki.face.eye`
2. Type the eyelid shape key names (e.g. Close: `Blink_L`)
3. Generate, bind the mesh, create the shape keys, then **generate again** so the shape key drivers are created

### snorki.face.brow

1. Make a connected chain along each brow, from the inner end to the outer end
2. Set the first (inner) bone to `snorki.face.brow`
3. Generate

See the **[eye & brow setup guide](docs/eye-brow.md)** for details.

### snorki.face.tongue

1. Make a connected chain from the back of the tongue to the tip, parented to the jaw
2. Set the first (back) bone to `snorki.face.tongue`
3. Generate

See the **[tongue setup guide](docs/tongue.md)** for details, including converting an existing Rigify tongue.

---

## Video Tutorial

[![Watch the tutorial](https://img.shields.io/badge/YouTube-Watch%20Tutorial-red?style=for-the-badge&logo=youtube)](https://youtube.com/PLACEHOLDER)

> Tutorial coming soon!

---
## Credits

Rig types developed with the help of [Claude](https://claude.ai) by Anthropic.
Based on the idea form: [tonydayo86](https://www.youtube.com/watch?v=-1MzxLW2sQw) on youtube

## Requirements

- Blender 5.0+
- Rigify addon enabled

## License

GNU GPL v2 — see [LICENSE](LICENSE)

