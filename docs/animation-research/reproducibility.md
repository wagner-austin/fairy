# Reproducibility: the registry that exists, and the manifest that extends it

## What already exists (discovered before designing anything)

Four provenance formats are in use today, none of them a Corvis service:

| Where | Format | What it records | What it lacks |
| --- | --- | --- | --- |
| `assets/plates/home_b`, `home_c` (fairy) | `asset.json` written and verified by `art/src/fairy_art/record.py` and `pipeline.py` | Gemini model, aspect, size, prompt file, input images, master and plate, each by SHA-256; `make check` refuses a changed byte | Only stills; no seed (Gemini takes none) |
| `assets/character/rose`, `assets/plates/home_furnished`, `home_twilight` (fairy) | `asset.json` from "Codex built-in image_gen", `model: null`; free-form at `10d8d03`, now `art/src/fairy_art/imported.py`'s record (board task 96ffbaba) | Prompt, master, plate and references by SHA-256, pixel sizes, derivation command | No model id; at `10d8d03` it was not read by `fairy_art`, which left `make check` red on it (fleet job ec227a5c) |
| `app/static/storybook/provenance.json` (fairy) | One JSON object, one entry per file | Source commit, method prose, SHA-256 of each file and its sources | No machine-run command; `fairy.png`, `expressions.png`, `turns-v2.png` have no model id |
| `reels/mushroom-fairy/assets/<name>.json` | `tools/gen_assets.py` record | Gemini model, aspect, prompt and reference MD5s, image MD5 | MD5 rather than SHA-256 |

Corvis holds documents and wikis, not art assets; no corvis tool registers an image or a clip,
so the fairy's own `asset.json` record, the one format that `make check` already verifies, is the
registry to extend. Large rendered films in Reels are kept as GitHub release files and on demure,
not in git; no repository here uses git LFS.

## The animation manifest (board task fa076f1f, A3)

An animation is a directory `animations/<name>/` holding `animation.json`
(`art/src/fairy_art/animation.py`). It names files by path from the repository root and by
SHA-256, reusing `record.py`'s file reference, and it names the asset directories it was made
from, each verified in turn by its own record, of either kind (`art/src/fairy_art/assets.py`).
The first manifest is `animations/storybook-environment/animation.json`, recording how the
storybook's `environment.webm` was rendered and encoded, from `docs/2D_STUDY.md` L 240-248 and
`provenance.json`; its film digest matches `provenance.json`'s.

```json
{
  "name": "storybook-environment",
  "note": "How it came to be, for the next reader",
  "route": "film",
  "status": "approved",
  "sources": [],
  "licences": [
    {"subject": "...", "licence": "...", "evidence": "where the licence is stated"}
  ],
  "steps": [
    {
      "tool": "ffmpeg libvpx-vp9",
      "version": "...",
      "model": null,
      "seed": null,
      "settings": {"crf": "18"},
      "command": "the command as run",
      "inputs": [{"file": "app/static/storybook/weather.json", "sha256": "..."}],
      "outputs": [{"file": "app/static/storybook/environment.webm", "sha256": "..."}]
    }
  ],
  "outputs": [{"file": "app/static/storybook/environment.webm", "sha256": "..."}]
}
```

| Field | Rule |
| --- | --- |
| `route` | `rig`, `pose-video`, `hybrid` or `film` (a rendered film such as the environment) |
| `status` | `experiment`, `approved` or `failed`: a failed experiment keeps its manifest and outputs, so the failure is recorded rather than deleted |
| `sources` | Asset record directories, each passed through `verify_asset` |
| `licences` | Every reference image, motion clip, model weight and tool whose licence bears on the output |
| `steps[].model` | The exact model id or checkpoint hash, `null` only for a step with no model |
| `steps[].seed` | The seed, `null` where the tool takes none (Gemini) |
| `steps[].settings` | Every setting that changes output, as strings |
| `outputs` | Each must be an output of some step, file and digest alike |

`python -m fairy_art validate-animation --root <repository> <animation directory>...` refuses a
manifest whose name is not its directory's (`FAIRY_ASSET_NAME_MISMATCH`), a path that is absolute
or holds an empty, `.` or `..` segment (`FAIRY_RECORD_MALFORMED`), a path that resolves outside the
repository through a link (`FAIRY_ANIMATION_PATH_OUTSIDE`), a named file or source record that is
missing (`FAIRY_ANIMATION_FILE_MISSING`), a named file whose bytes changed
(`FAIRY_ASSET_FILE_CHANGED`), a source asset that does not verify, and an output no step produced.
It prints how many files and source assets each manifest held. `make check` in `art/` runs it
over every `animations/*/animation.json`.

## Existing assets are pinned, not only verified

Verification proves a file is the bytes its record names, but a file regenerated together with
its record's digest would still verify. So `art/tests/test_asset_bytes.py` (board task 96ffbaba)
also holds every file under `assets/` other than the three rewritten imported records to its
SHA-256 at fairy `10d8d03`, failing on a changed byte, an added file or a removed one. A
deliberate new version of an asset therefore goes in as a new asset directory, the earlier one
kept, as the brief asks of approved source assets.

## Storage

Manifests, prompts, rigs and small images are committed. A file over the repository's comfortable
size (rendered clips, contact-sheet videos) is published as a GitHub release asset of fairy, named
by its SHA-256, following the Reels precedent; the manifest still names it by path and digest, so
validation fails until the file is fetched to that path and matches. The fetch command is part of
the first experiment that produces such a file (route tasks 51e841c5, 25893817, b80db936), since
none exists yet.

## Replay

Every step records the command that made its outputs. Hosted models (Gemini) are not deterministic,
so replay for them means re-running the command and comparing by eye and by metric, never by digest;
that is why every generated file is saved byte for byte and the manifest, not the model, is the
source of truth. Deterministic steps (matting with a fixed checkpoint, EbSynth, the rig export,
FFmpeg) are replayed and compared by digest where the tool is bit-reproducible on the same version.

## Both historical scenes

The 3D study (`assets/character/rose3d/`, `app/static/trial.html`) and the storybook scene
(`app/static/storybook.html`, `app/static/storybook/`) are left in place. Nothing in this research
modifies or deletes them; new work goes under `animations/` and new experiment directories.
