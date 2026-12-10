import io
from PIL import Image, ImageOps, UnidentifiedImageError


def compress_image_bytes(
    image_bytes: bytes,
    *,
    max_dimension: int = 800,
    quality: int = 82,
    target_format: str | None = "JPEG",
) -> bytes:
    """Resize and compress image bytes, returning original bytes if not a valid image."""
    if not image_bytes:
        return image_bytes

    try:
        with Image.open(io.BytesIO(image_bytes)) as opened:
            image = ImageOps.exif_transpose(opened)
            orig_format = (opened.format or "JPEG").upper()
            fmt = (target_format or orig_format).upper()
            if fmt == "JPG":
                fmt = "JPEG"
            if fmt not in {"JPEG", "PNG", "WEBP"}:
                fmt = "JPEG"

            resized = False
            if max_dimension > 0 and max(image.size) > max_dimension:
                image = image.copy()
                image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
                resized = True

            out = io.BytesIO()
            if fmt == "JPEG":
                if image.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", image.size, (255, 255, 255))
                    rgba = image.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[3])
                    image = bg
                elif image.mode != "RGB":
                    image = image.convert("RGB")
                image.save(out, format="JPEG", quality=quality, optimize=True)
            elif fmt == "WEBP":
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
                image.save(out, format="WEBP", quality=quality, method=4)
            else:
                if image.mode == "P":
                    image = image.convert("RGBA")
                image.save(out, format="PNG", optimize=True)

            compressed = out.getvalue()
            if resized or len(compressed) < len(image_bytes):
                return compressed
            return image_bytes
    except (UnidentifiedImageError, OSError, ValueError):
        return image_bytes
