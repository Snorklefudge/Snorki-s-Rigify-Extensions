# `snorki.face.mouth` — Setup Guide

A complete mouth rig generated from one metarig bone. Deform bones are plain (no B-Bones), so the result exports cleanly to game engines (Unity, Unreal, e.g. through Game Rig Tools).

---

## 1. Build the metarig bones

You need **1 mouth bone + 4 lip chains**:

```
head
└── mouth                      ← rig type: snorki.face.mouth
    ├── lip.T.L → lip.T.L.001 → lip.T.L.002     (upper lip, left)
    ├── lip.T.R → lip.T.R.001 → lip.T.R.002     (upper lip, right)
    ├── lip.B.L → lip.B.L.001 → lip.B.L.002     (lower lip, left)
    └── lip.B.R → lip.B.R.001 → lip.B.R.002     (lower lip, right)
jaw                            ← own rig type, e.g. basic.super_copy
```

Rules:

1. **Every chain starts at the middle of the lip and ends at the mouth corner.**
   - The upper L and upper R chains start at the same point (upper lip center).
   - The lower L and lower R chains start at the same point (lower lip center).
   - The last upper bone and last lower bone on each side end at the same point (the corner).
2. **All 4 chains must have the same number of bones** (any number from 1 up; 3 is a good default).
3. **The first bone of each chain is a direct child of `mouth`.** The bones in a chain should be parented one after another (connected or not).
4. **Names don't matter.** The rig finds the chains on its own:
   - side → from the X position of the corner (+X = `.L`, −X = `.R`)
   - upper/lower → the higher chain on each side is the upper lip
5. **Character faces −Y** (standard Rigify orientation), left side on +X.
6. **Any other children of `mouth` (teeth, tongue…) must have their own rig type.** Bones without a rig type under `mouth` are treated as lip chains.
7. The `mouth` bone itself can be anywhere (e.g. under the nose, pointing down). It's only used as the rig anchor. The generated mouth master control is placed in the middle of the lips.

> Tip: in Edit Mode, pick `snorki.face.mouth` in the Rigify Type panel's rig list and click **Add sample**. It creates a ready-made example you can copy.

---

## 2. Jaw (optional, recommended)

1. Make a `jaw` bone with **its own rig type** (`basic.super_copy`, `snorki.switchable_parent`, …). A jaw without a rig type doesn't get a control and won't move.
2. On the `mouth` bone, pick it in the **Jaw** field.

With a jaw:
- the lower lip moves with the jaw,
- the corners follow the jaw by the **Corner Follow Jaw** amount.

Without a jaw, the whole mouth follows the `mouth` bone's parent (e.g. the head). All other sliders work without a jaw.

---

## 3. Options (Rigify Type panel on the `mouth` bone)

| Option | What it does |
|---|---|
| **Jaw** | Metarig jaw bone. Lower lip follows it. |
| **Tweak Controls** | Small sphere control on every lip point. Off = only the main controls. |
| **Lip Roll** + Max Angle | Adds Upper/Lower Lip Roll sliders. Max Angle = rotation at slider 1. |
| **Mouth Close** | Adds Mouth Close + Lip Meet Height sliders. |
| **Zipper** | Adds Zipper L / Zipper R sliders. |
| **Sticky Lips** + Distance | Adds the Sticky Lips slider. Distance = lip gap (as a fraction of mouth width) below which the lips start to stick. Raise it if they don't stick enough. |
| **Pucker / Funnel** | Adds Pucker and Funnel sliders. |
| **Corners Slide on Face** | Corners move along a curved surface fitted to your lip shape, so pulling a corner sideways also moves it back around the face (no corners sticking out in front of the cheeks). |
| **Corner Follow Slider** | Makes Corner Follow Jaw an animatable slider. Off = fixed value. |
| **Corner Follow Jaw** | How much the corners follow the jaw (0 = stay with the head, 1 = fully with the jaw). Also the slider's default value. |
| **Primary / Secondary Control Layers** | Bone collections for the main controls / the tweaks. Off = they stay in the `mouth` bone's collection. |

Turn off whatever you don't need. Fewer features = fewer bones and drivers.

---

## 4. Generated controls

| Control | Name (for bone `mouth`) | Moves |
|---|---|---|
| Mouth master (ellipse around the mouth) | `mouth` | Whole mouth: move / rotate / scale |
| Upper / lower mid (crescents above / below the lips) | `mouth_upper`, `mouth_lower` | Whole lip, fading out towards the corners |
| Corners (circles facing out from the face) | `mouth_corner.L/.R` | Both lips at the corner: smile, frown, wide, narrow |
| Tweaks (spheres) | `mouth_upper_tweak`, `mouth_corner_tweak.L`, and one per inner joint named after the metarig bone (`lip.T.L.001`, …) | Fine shaping of single points |

Hierarchy, simplified:

```
head
└── mouth (master)
    ├── mouth_upper ─┐
    ├── jaw follow ── mouth_lower ─┐
    │                              ├─→ inner points blend between mid and corner by distance
    └── corner (blend head↔jaw) ───┘
                                     └── tweak → DEF bone (Stretch To next point)
```

---

The master ellipse and the mid crescents bend back with the curve of the lips, so they wrap around the face. The master, mid and corner widgets are rebuilt on every generation, so edits to those widget objects are overwritten. Corner controls point along the face surface (perpendicular to the lip line), so local axes follow the curve of the mouth.

## 5. Sliders

They appear in the **Rig Main Properties** panel (N sidebar → Item / Rigify tab) when any mouth control is selected. They are stored on the mouth master, so they're keyframeable.

| Slider | Range | Effect |
|---|---|---|
| **Mouth Close** | 0 – 1 | Closes the lips, independent of the jaw. Works on mouths modeled open. |
| **Lip Meet Height** | 0 – 1 | Where closing lips meet: 0 = at the upper lip, 1 = at the lower lip, 0.5 = halfway. Used by Close, Zipper and Sticky. |
| **Zipper L / R** | 0 – 1 | Closes the lips point by point, from the corner to the center. One side at 1 also closes the center. |
| **Sticky Lips** | 0 – 1 | Lips that are nearly touching pull together. Measured per point from the gap between the lips, so the corners hold on longer and the center lets go first. An open mouth stays open. |
| **Pucker** | 0 – 1 | Corners in, lips pushed forward. |
| **Funnel** | 0 – 1 | Corners in, lips forward, opened and curled outward. |
| **Upper / Lower Lip Roll** | −1 – 1 | Curls the lip: + outward, − inward. Rotates the lip points along the lip line. |
| **Corner Follow Jaw** | 0 – 1 | Corner weight between head and jaw (needs a jaw). |

Notes:
- Close, Zipper and Sticky use the largest of the three values at each point, so they combine without fighting.
- Sticky uses world-space distance. If you scale the rig object after generating, regenerate it.
- Pucker and Funnel move the main controls, so you can still animate the controls on top of them.
- If lip roll goes the wrong way for your model, use negative values.

---

## 6. Weight painting

Only the `DEF-` bones deform: one per metarig lip bone (`DEF-lip.T.L`, `DEF-lip.T.L.001`, …). Paint each lip segment to its DEF bone like a normal bone chain. The DEF bones stretch between the points (Stretch To, no volume change), so lips never tear apart at the joints.

---

## 7. Troubleshooting

| Error / problem | Fix |
|---|---|
| `expected 2 untyped lip chains per side … found L: x, R: y` | A child of `mouth` without a rig type is counted as a lip chain (teeth, tongue), or a chain is missing. Give extra children their own rig type, and check that every chain's corner is on the correct side of X = 0. |
| `all 4 lip chains need the same number of bones` | Make every chain the same length. |
| `jaw bone 'x' not found` | The Jaw field points to a bone that was renamed or deleted. Pick it again. |
| Jaw doesn't move the lower lip | The jaw bone has no rig type, so it has no control. |
| Upper and lower detected the wrong way around | The upper chain must sit higher (Z) than the lower chain on average. |
| Sliders not visible | Select a mouth control. The panel only shows for this rig's controls. |
