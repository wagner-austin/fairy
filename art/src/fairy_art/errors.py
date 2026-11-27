"""The pipeline's refusals, one class and one code each."""

from __future__ import annotations


class AssetError(RuntimeError):
    """An asset the pipeline will not go on with.

    Attributes:
        code: The refusal's code.
        asset: The asset's directory.
    """

    code: str = "FAIRY_ASSET"

    def __init__(self, asset: str, reason: str) -> None:
        """Build the refusal.

        Args:
            asset: The asset's directory.
            reason: What stops it.
        """
        self.asset = asset
        super().__init__(f"{self.code}: {asset}: {reason}")


class AssetFileChangedError(AssetError):
    """A file whose bytes are not the ones its record names."""

    code = "FAIRY_ASSET_FILE_CHANGED"


class AssetNameMismatchError(AssetError):
    """A record whose name is not its directory's."""

    code = "FAIRY_ASSET_NAME_MISMATCH"


class AssetPlateStaleError(AssetError):
    """A plate that is not what its master derives to now."""

    code = "FAIRY_ASSET_PLATE_STALE"


class AssetImageSizeError(AssetError):
    """A picture whose pixel size is not the one its record names."""

    code = "FAIRY_ASSET_IMAGE_SIZE"


class AssetUnpaintedError(AssetError):
    """A plate asked for before the master it is made from."""

    code = "FAIRY_ASSET_UNPAINTED"


class AnimationFileMissingError(AssetError):
    """A file an animation's manifest names that is not in the repository."""

    code = "FAIRY_ANIMATION_FILE_MISSING"


class AnimationPathOutsideError(AssetError):
    """A path an animation's manifest names that resolves outside the repository."""

    code = "FAIRY_ANIMATION_PATH_OUTSIDE"


class AssetAlreadyPaintedError(AssetError):
    """A master asked for again: a master is kept, never painted over."""

    code = "FAIRY_ASSET_ALREADY_PAINTED"


__all__ = [
    "AnimationFileMissingError",
    "AnimationPathOutsideError",
    "AssetAlreadyPaintedError",
    "AssetError",
    "AssetFileChangedError",
    "AssetImageSizeError",
    "AssetNameMismatchError",
    "AssetPlateStaleError",
    "AssetUnpaintedError",
]
