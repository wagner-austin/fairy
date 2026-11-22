# Art bible

The rules every image in the fairy follows. A generated asset that breaks one is regenerated,
not patched. Decisions still open are marked **OPEN** and wait for the operator.

## 1. The frame

| | value | source |
|---|---|---|
| panel | Waveshare 10.4HP-CAPQLED, QLED (backlit LCD), capacitive touch over USB | Waveshare wiki, 10.4HP-CAPQLED |
| pixels | 1600 x 720, landscape, 60 Hz | Waveshare wiki |
| shape | 20:9 (2.222:1) | 1600 / 720 |
| physical size | 240.9 mm x 108.4 mm | 10.4 in diagonal at 20:9: width = 10.4 x 20 / sqrt(20^2 + 9^2) = 9.484 in |
| density | 168.7 pixels per inch, 0.151 mm per pixel | 1600 px / 9.484 in |

Consequences:

- **Everything is laid out on a 1600 x 720 canvas.** No letterboxing and no stretching.
- **There is no true black.** The backlight is always on, so a black area reads as dark grey.
  The darkest tone in any image is a dusty plum, never below a luma of 40. Night scenes are
  deep blue and violet, not black.
- **Touch targets are at least 60 x 60 px** (9 mm, a fingertip). Anything she or the
  player touches sits at least 24 px inside the edge.
- **There is no burn-in risk** (an LCD, not an OLED), so a mostly still scene may run all day.

## 2. Resolution: painted large, only ever reduced

- Plates are requested from Gemini 3 Pro Image at 21:9 and size 4K, which returns 6336 x 2688.
  That is cropped centred to 20:9 (5973 x 2688) and reduced to 1600 x 720 with Lanczos, a
  factor of 3.73. Nothing is ever enlarged.
- Layers that drift (section 5) are cropped wider than the frame so the drift never shows an
  edge.
- The API returns JPEG at 4K. The returned file is the master, kept byte for byte, and every
  derived image is written as PNG. Nothing is JPEG-compressed a second time.
- Every frame is checked at 1:1 on a 1600 x 720 canvas before anyone sees it.

## 3. Style

- **Plates** (the world): real watercolor on cold-press paper. Wet-in-wet washes, soft blooms,
  pigment granulation, visible paper grain, a light pencil underdrawing showing through, and
  soft lost edges. Full bleed: paint reaches every edge and corner, with no paper margin and no
  vignette (the first plate drifted to blank paper at the corners, and an edit pass painted it
  in).
- **Objects** (furniture, food, toys, plants): hand-cut paper collage. Paper painted first in
  the same watercolor, then cut out with scissors, so the washes and grain show inside each
  shape. A thin uneven white paper edge where the paint stops before the cut, sometimes two or
  three cut layers glued together, and delicate pencil detail.
- **No displacement or "boil", ever,** on any layer (the operator rejected it in the reels,
  storm-roof v1). Motion is a layer moving whole, or a character's own animation.

## 4. Palette and tone

Measured by k-means on the approved plate (`home_c`, 2026-11-22):

| tone | hex | share of the plate |
|---|---|---|
| blush | `#f5d7ce` | 18.6% |
| cream | `#f6e4db` | 16.6% |
| peach | `#f1cbbe` | 11.8% |
| paper white | `#f9efed` | 10.0% |
| dusty rose | `#e2b9b5` | 9.9% |
| warm grey | `#dacfc8` | 8.4% |
| sand | `#d9bb9c` | 7.8% |
| taupe | `#bea892` | 7.6% |
| mauve grey | `#c2b4b1` | 7.0% |
| cocoa | `#a4897c` | 2.3% |

Accent hues used sparingly: mint, lavender, powder blue, butter yellow.

**Tone range:** the plate's luma runs from 143 (1st percentile) to 248 (99th), median 213. The
first collage sheet went down to 23 (a walnut brown near `#9c5e4c`), so its pieces jumped off
the painting. Objects stay within a luma of 90 to 250, a little deeper than the plate so they
read as objects, never darker.

## 5. Layers, far to near

| depth | layer | what | drift |
|---|---|---|---|
| 0 | sky | what the window shows: time of day and weather | its own slow change |
| 1 | plate | the room, watercolor | none |
| 2 | wall collage | shelves, pictures, things on the wall | none |
| 3 | floor collage | furniture standing on the floor | none |
| 4 | fairy | her | her own animation |
| 5 | foreground collage | a leaf or two at the frame's edge | a slight drift (**OPEN**: whether at all) |

**Shadows:** every collage piece has one soft shadow, as if glued a millimetre above the
paper. The light comes from the window, upper centre, so a shadow falls down and away from the
window, 3 to 6 px with a 5 px blur at 35% opacity, in plum (`#46283c`), never black.

## 6. Scale

Everything is sized against the fairy. **OPEN** until she is designed: her standing height on
the floor line. The working value is 300 px (42% of the frame height).

| thing | height, in fairy heights |
|---|---|
| her bed | 0.6 |
| a lamp | 1.1 |
| a potted flower | 0.7 |
| a teacup | 0.35 |

The floor line runs at y = 600 in the middle of the frame. Things further back stand higher and
are drawn smaller by the plate's own perspective.

## 7. Safe areas

- The middle 640 px (x 480 to 1120) is her stage: nothing stands there except her.
- Interactive objects live in the side thirds.
- The top 120 px is sky and wall: no controls.

## 8. How an asset is made (the pipeline)

Every asset has, in the repository: its prompt file, the model, the aspect and size requested,
the input images it was sent, the master returned (its SHA-256 recorded), and the steps that
derived the PNG from it. The pipeline is code with tests, not hand-run scripts, and re-running it
from a master reproduces the same PNG.

## Open decisions

1. The fairy herself: her name, her personality, and her look (the next thing designed).
2. Her standing height (section 6).
3. Whether the foreground drifts (section 5).
