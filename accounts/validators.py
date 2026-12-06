from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


MAX_PROFILE_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_PROFILE_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}


def validate_profile_image(uploaded_file):
    if uploaded_file.size > MAX_PROFILE_IMAGE_SIZE_BYTES:
        raise ValidationError("Profile images must be 5 MB or smaller.", code="max_size")

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            if image.format not in ALLOWED_PROFILE_IMAGE_FORMATS:
                raise ValidationError(
                    "Profile images must be PNG, JPEG, or WebP files.",
                    code="unsupported_format",
                )
            image.verify()
    except ValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValidationError(
            "Please upload a valid PNG, JPEG, or WebP image.",
            code="invalid_image",
        ) from error
    finally:
        uploaded_file.seek(0)