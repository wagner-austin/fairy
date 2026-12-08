"""The verification pipeline's refusals, one class and one code each."""

from __future__ import annotations


class AssetError(RuntimeError):
    """An asset directory that failed verification.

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


class AnimationFileMissingError(AssetError):
    """A file a manifest or studio check names that is not present."""

    code = "FAIRY_ANIMATION_FILE_MISSING"


__all__ = [
    "AnimationFileMissingError",
    "AssetError",
    "AssetFileChangedError",
]
