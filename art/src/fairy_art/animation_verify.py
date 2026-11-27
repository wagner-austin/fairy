"""Verify an animation's manifest against the repository it names files in.

A manifest holds when its name is its directory's, every source asset
verifies by its own record (:func:`fairy_art.assets.verify_any`), and every
file it names resolves inside the repository, is present, and is the bytes its
SHA-256 names. A missing file is refused by name rather than surfacing as the
operating system's error, because a large output kept as a release file is
missing until it is fetched (docs/animation-research/reproducibility.md).
"""

from __future__ import annotations

from pathlib import Path

from mcp_shared_py.file_io import read_file

from .animation import ANIMATION_NAME, AnimationManifest, decode_animation, manifest_files
from .assets import verify_any
from .errors import AnimationFileMissingError, AnimationPathOutsideError, AssetNameMismatchError
from .pipeline import read_checked
from .record import RECORD_NAME


def _inside(root: Path, path: str, animation_dir: Path) -> Path:
    """The path from the root, refused when it resolves outside the root."""
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise AnimationPathOutsideError(
            str(animation_dir), f"{path} resolves to {resolved}, outside {root.resolve()}"
        )
    return resolved


def verify_animation(root: Path, animation_dir: Path) -> AnimationManifest:
    """Prove an animation's manifest names only present, unchanged files and verified assets.

    Args:
        root: The repository's root, which every path is relative to.
        animation_dir: The animation's directory.

    Returns:
        The manifest verified.

    Raises:
        AssetNameMismatchError: When the manifest's name is not the directory's.
        AnimationPathOutsideError: When a path resolves outside the root.
        AnimationFileMissingError: When a named file is not present, or a
            source directory holds no asset record.
        AssetFileChangedError: When a named file's bytes changed.
        AssetError: When a source asset does not verify.
        RecordMalformedError: When the manifest, or a source's record, is malformed.
    """
    path = animation_dir / ANIMATION_NAME
    manifest = decode_animation(read_file(str(path)).decode("utf-8"), str(path))
    if manifest["name"] not in (animation_dir.name,):
        raise AssetNameMismatchError(
            str(animation_dir), f"its manifest is named {manifest['name']!r}, not its directory's"
        )
    for source in manifest["sources"]:
        asset_dir = _inside(root, source, animation_dir)
        if not (asset_dir / RECORD_NAME).is_file():
            raise AnimationFileMissingError(
                str(animation_dir), f"source {source} holds no {RECORD_NAME}"
            )
        verify_any(asset_dir)
    for ref in manifest_files(manifest):
        if not _inside(root, ref["file"], animation_dir).is_file():
            raise AnimationFileMissingError(str(animation_dir), f"{ref['file']} is not present")
        read_checked(root, ref)
    return manifest


__all__ = ["verify_animation"]
