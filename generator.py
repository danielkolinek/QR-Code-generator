"""QR code generation logic, kept separate from the GUI."""

from pathlib import Path

import qrcode
from qrcode.constants import ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q, ERROR_CORRECT_H
from qrcode.exceptions import DataOverflowError
from PIL import Image, ImageDraw

ERROR_LEVELS = {
    "L (7%)": ERROR_CORRECT_L,
    "M (15%)": ERROR_CORRECT_M,
    "Q (25%)": ERROR_CORRECT_Q,
    "H (30%)": ERROR_CORRECT_H,
}

# Module shapes the user can pick from. "Square" is the classic look.
QR_STYLES = ["Square", "Dot", "Rounded", "Diamond", "Line", "Vertical"]

# Styles drawn with curves/diagonals benefit from supersampling so edges
# stay smooth instead of jaggy.
_SUPERSAMPLED = {"Dot", "Rounded", "Diamond"}


class QRGenerationError(Exception):
    """Raised when the QR code cannot be generated."""


def _render_styled(
    qr: "qrcode.QRCode",
    style: str,
    box_size: int,
    border: int,
    fill_color: str,
    back_color: str,
    transparent_bg: bool,
) -> Image.Image:
    """Draw the QR matrix with custom module shapes instead of plain squares.

    Returns an RGBA image. Curved/diagonal styles are rendered at 4x scale
    and downscaled afterwards so their edges stay smooth.
    """
    matrix = qr.get_matrix()
    n = len(matrix)
    size = (n + 2 * border) * box_size
    scale = 4 if style in _SUPERSAMPLED else 1
    canvas = size * scale
    bg = (0, 0, 0, 0) if transparent_bg else back_color
    img = Image.new("RGBA", (canvas, canvas), bg)
    draw = ImageDraw.Draw(img)

    s = box_size * scale  # module size in canvas pixels
    for row_idx, row in enumerate(matrix):
        for col_idx, dark in enumerate(row):
            if not dark:
                continue
            x = (col_idx + border) * s
            y = (row_idx + border) * s
            cx, cy = x + s / 2, y + s / 2
            if style == "Dot":
                r = s * 0.44
                draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill_color)
            elif style == "Rounded":
                draw.rounded_rectangle(
                    (x, y, x + s - 1, y + s - 1), radius=s * 0.32, fill=fill_color
                )
            elif style == "Diamond":
                draw.polygon(
                    [(cx, y), (x + s, cy), (cx, y + s), (x, cy)], fill=fill_color
                )
            elif style == "Line":
                t = s * 0.42
                draw.rectangle(
                    (x, cy - t / 2, x + s - 1, cy + t / 2 - 1), fill=fill_color
                )
            elif style == "Vertical":
                t = s * 0.42
                draw.rectangle(
                    (cx - t / 2, y, cx + t / 2 - 1, y + s - 1), fill=fill_color
                )
            else:  # Square
                draw.rectangle((x, y, x + s - 1, y + s - 1), fill=fill_color)

    if scale > 1:
        img = img.resize((size, size), Image.LANCZOS)
    return img


def _embed_logo(qr_img: Image.Image, logo_path: str | Path) -> Image.Image:
    """Paste a logo in the center of the QR image with a rounded backing.

    The logo is scaled to ~22% of the QR width (safe under the 30% error
    correction budget of level H) and the backing is slightly larger so the
    logo never sits directly on QR modules without contrast. The backing is
    white, or transparent when the QR itself has a transparent background.
    """
    img = qr_img.convert("RGBA")
    logo = Image.open(logo_path).convert("RGBA")

    logo_w = max(1, round(img.width * 0.22))
    logo_h = max(1, round(logo.height * logo_w / logo.width))
    # Cap the height so tall logos don't eat too much of the code.
    max_h = round(img.height * 0.22)
    if logo_h > max_h:
        logo_h = max_h
        logo_w = max(1, round(logo.width * logo_h / logo.height))
    logo = logo.resize((logo_w, logo_h), Image.LANCZOS)

    # Rounded backing, a few pixels of padding around the logo.
    pad = max(4, round(img.width * 0.015))
    box_w, box_h = logo_w + 2 * pad, logo_h + 2 * pad
    radius = max(4, round(min(box_w, box_h) * 0.15))
    backing = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(backing)
    has_transparent_bg = img.getpixel((0, 0))[3] == 0
    backing_color = (0, 0, 0, 0) if has_transparent_bg else (255, 255, 255, 255)
    draw.rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=radius, fill=backing_color)

    x = (img.width - box_w) // 2
    y = (img.height - box_h) // 2
    img.alpha_composite(backing, (x, y))
    img.alpha_composite(logo, (x + pad, y + pad))
    return img


def generate_qr(
    text: str,
    path: str | Path,
    size_px: int = 400,
    border: int = 4,
    fill_color: str = "#000000",
    back_color: str = "#FFFFFF",
    error_level: str = "M (15%)",
    logo_path: str | Path | None = None,
    transparent_bg: bool = False,
    style: str = "Square",
) -> Path:
    """Generate a QR code for `text` and save it as a PNG at `path`.

    `size_px` is the target final image size in pixels (width == height).
    The internal box size (pixels per module) is derived from it once the
    QR matrix size is known, so the output is as close to `size_px` as the
    integer module grid allows.

    If `logo_path` is given, the logo is embedded in the center and the
    error correction level is forced to H (30%) so the code still scans.

    If `transparent_bg` is set, the background becomes fully transparent
    (the QR is saved as an RGBA PNG).

    `style` picks the module shape (see QR_STYLES); "Square" is the classic
    look, the others draw custom shapes per module.

    Returns the path written. Raises QRGenerationError on bad input or
    when the text is too long for a QR code.
    """
    text = (text or "").strip()
    if not text:
        raise QRGenerationError("Please enter some text or a URL.")

    level = ERROR_LEVELS.get(error_level, ERROR_CORRECT_M)
    if logo_path:
        level = ERROR_CORRECT_H  # logo needs the highest recovery budget

    qr = qrcode.QRCode(
        version=None,  # auto-pick the smallest version that fits
        error_correction=level,
        box_size=1,  # placeholder; recomputed below once the matrix is known
        border=border,
    )
    try:
        qr.add_data(text)
        qr.make(fit=True)
    except DataOverflowError as exc:
        raise QRGenerationError(
            "The text is too long for a QR code. Try shortening it."
        ) from exc

    # Derive the box size from the target pixel size and the actual matrix
    # dimensions (only known after make(fit=True)). get_matrix() already
    # includes the border, so its length is the full module count.
    total_modules = len(qr.get_matrix())
    box_size = max(1, round(size_px / total_modules))
    qr.box_size = box_size

    if style != "Square":
        # Custom module shapes are drawn from the raw matrix.
        img = _render_styled(
            qr, style, box_size, border, fill_color, back_color, transparent_bg
        )
    elif transparent_bg:
        # qrcode's built-in convention: back_color="transparent" builds the
        # image in RGBA mode (the default PilImage factory would drop alpha).
        img = qr.make_image(fill_color=fill_color, back_color="transparent")
    else:
        img = qr.make_image(fill_color=fill_color, back_color=back_color)

    if logo_path:
        img = _embed_logo(img, logo_path)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")
    return path


def load_preview(path: str | Path, max_size: int = 320) -> Image.Image:
    """Load a saved QR PNG and scale it down for GUI preview (nearest-neighbor
    keeps the squares crisp). Returns an RGBA image so transparency survives;
    composite it over a background before displaying if needed."""
    img = Image.open(path)
    img = img.convert("RGBA")
    if max(img.size) > max_size:
        scale = max_size / max(img.size)
        new_size = (
            max(1, round(img.width * scale)),
            max(1, round(img.height * scale)),
        )
        img = img.resize(new_size, Image.NEAREST)
    return img