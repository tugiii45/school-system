from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from rest_framework.exceptions import ValidationError

BIGGEST = 5 * 1024 * 1024


def clean_logo(file):
    """Checks an uploaded picture and saves it again as a small PNG.

    Drawing it again throws away anything hidden in the file, such as where a photo was taken.
    """
    if not file:
        raise ValidationError("Choose a picture.")
    if file.size > BIGGEST:
        raise ValidationError("This picture is too big. The limit is 5 MB.")
    try:
        picture = Image.open(file, formats=("PNG", "JPEG", "WEBP"))
        if picture.width * picture.height > 40_000_000:
            raise ValidationError("This picture has too many pixels. Use a smaller one.")
        picture = ImageOps.exif_transpose(picture).convert("RGBA")
    except ValidationError:
        raise
    except Exception:  # a broken picture can fail in many ways
        raise ValidationError("This is not a PNG, JPG or WebP picture.")
    picture.thumbnail((600, 600))
    out = BytesIO()
    picture.save(out, "PNG")
    return ContentFile(out.getvalue())
