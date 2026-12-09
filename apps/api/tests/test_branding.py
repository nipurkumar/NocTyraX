"""Security regression tests for organization image normalization."""

import base64
from io import BytesIO

import pytest
from PIL import Image, PngImagePlugin

from noctyrax.auth import AuthError
from noctyrax.branding import normalize_logo


def encode_image(
    size=(128, 128),
    image_format="PNG",
):
    output = BytesIO()

    with Image.new("RGB", size, "#d7f467") as image:
        image.save(output, format=image_format)

    return base64.b64encode(output.getvalue()).decode("ascii")


@pytest.mark.parametrize(
    "image_format",
    ["PNG", "JPEG", "WEBP"],
)
def test_supported_logo_formats(image_format):
    result = normalize_logo(encode_image(image_format=image_format))

    with Image.open(BytesIO(result)) as image:
        assert image.format == "PNG"
        assert image.mode == "RGBA"
        assert image.size == (128, 128)


def test_large_dimensions_are_rejected():
    with pytest.raises(AuthError) as error:
        normalize_logo(encode_image(size=(2049, 32)))

    assert error.value.status == 422


def test_logo_is_resized():
    result = normalize_logo(encode_image(size=(1024, 512)))

    with Image.open(BytesIO(result)) as image:
        assert image.size == (256, 128)


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "invalid-base64!",
        base64.b64encode(b"not an image").decode(),
        base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'/>").decode(),
        base64.b64encode(b"<html><script>alert(1)</script></html>").decode(),
    ],
)
def test_invalid_logo_is_rejected(payload):
    with pytest.raises(AuthError) as error:
        normalize_logo(payload)

    assert error.value.status == 422


def test_oversized_upload_is_rejected():
    payload = base64.b64encode(b"x" * 262145).decode("ascii")

    with pytest.raises(AuthError) as error:
        normalize_logo(payload)

    assert error.value.status == 422


def test_metadata_is_removed():
    output = BytesIO()

    metadata = PngImagePlugin.PngInfo()
    metadata.add_text(
        "Comment",
        "synthetic metadata",
    )

    with Image.new("RGB", (32, 32)) as image:
        image.save(
            output,
            format="PNG",
            pnginfo=metadata,
        )

    result = normalize_logo(base64.b64encode(output.getvalue()).decode())

    with Image.open(BytesIO(result)) as image:
        assert "Comment" not in image.info


def test_unsupported_format_is_rejected():
    with pytest.raises(AuthError) as error:
        normalize_logo(encode_image(image_format="BMP"))

    assert error.value.status == 422


def test_animated_image_is_rejected():
    output = BytesIO()

    with (
        Image.new("RGB", (32, 32), "red") as first,
        Image.new("RGB", (32, 32), "blue") as second,
    ):
        first.save(
            output,
            format="WEBP",
            save_all=True,
            append_images=[second],
            duration=100,
            loop=0,
        )

    with pytest.raises(AuthError) as error:
        normalize_logo(base64.b64encode(output.getvalue()).decode())

    assert error.value.status == 422
