"""Validation and normalization of organization branding images."""

import base64
import binascii
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from noctyrax.auth import AuthError

MAX_UPLOAD_BYTES = 262144
MAX_ENCODED_BYTES = 349528
MAX_OUTPUT_BYTES = 262144
MAX_DIMENSION = 2048
OUTPUT_DIMENSION = 256

ALLOWED_FORMATS = frozenset(
    {
        "PNG",
        "JPEG",
        "WEBP",
    }
)


def invalid_logo() -> AuthError:
    return AuthError(
        422,
        "invalid_organization_logo",
        "Upload a valid PNG, JPEG or WebP image",
    )


def normalize_logo(encoded: str) -> bytes:
    """Validate untrusted image content and produce a bounded PNG."""

    if not encoded or len(encoded) > MAX_ENCODED_BYTES:
        raise invalid_logo()

    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise invalid_logo() from None

    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise invalid_logo()

    try:
        with Image.open(
            BytesIO(raw),
            formats=list(ALLOWED_FORMATS),
        ) as source:
            if source.format not in ALLOWED_FORMATS:
                raise invalid_logo()

            width, height = source.size

            if width < 1 or height < 1 or width > MAX_DIMENSION or height > MAX_DIMENSION:
                raise invalid_logo()

            if getattr(source, "n_frames", 1) != 1:
                raise invalid_logo()

            source.verify()

        with Image.open(
            BytesIO(raw),
            formats=list(ALLOWED_FORMATS),
        ) as source:
            source.load()

            normalized = ImageOps.exif_transpose(source)
            normalized = normalized.convert("RGBA")

            normalized.thumbnail(
                (OUTPUT_DIMENSION, OUTPUT_DIMENSION),
                Image.Resampling.LANCZOS,
            )

            clean = Image.new("RGBA", normalized.size)
            clean.paste(normalized)

            output = BytesIO()

            clean.save(
                output,
                format="PNG",
                optimize=True,
            )

            result = output.getvalue()

    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        ValueError,
        SyntaxError,
        OverflowError,
    ):
        raise invalid_logo() from None

    if not result or len(result) > MAX_OUTPUT_BYTES:
        raise AuthError(
            422,
            "organization_logo_too_large",
            "The processed logo exceeds the storage limit",
        )

    return result
