# QR Code Generator

A desktop app for turning text or URLs into scannable QR codes, built with
[customtkinter](https://github.com/TomSchimansky/CustomTkinter) for a modern
dark-themed GUI.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

## Features

- **Text or URL input** — encode anything that fits in a QR code
- **Final size in pixels** — pick the output size directly (200–1500 px,
  default 400); the app derives the module grid so the image lands as close
  to the target as the integer module grid allows
- **Error correction levels** — L (7%), M (15%), Q (25%), H (30%)
- **Adjustable border** — quiet-zone width from 0 to 10 modules
- **6 module styles** — Square (classic), Dot, Rounded, Diamond, Line,
  Vertical; curved/diagonal styles are supersampled 4x for smooth edges
- **Custom colors** — pick foreground and background colors with a color
  picker
- **Transparent background** — export as an RGBA PNG (preview shows a
  checkerboard so transparency is visible)
- **Logo embedding** — paste an image in the center; error correction is
  automatically forced to H (30%) and the logo is scaled to ~22% of the QR
  width so the code still scans
- **Live preview** — see the result before saving; transparent codes are
  composited over a checkerboard in the preview
- **Keyboard shortcut** — `Ctrl+Enter` in the text box generates immediately

## Installation

Requires Python 3.11+ and these packages:

```bash
pip install qrcode pillow customtkinter
```

## Usage

```bash
python main.py
```

1. Type or paste your text/URL in the input box.
2. Adjust size, error correction, border, and style.
3. Optionally pick foreground/background colors, enable a transparent
   background, or add a logo.
4. Click **Generate** (or press `Ctrl+Enter`) to preview.
5. Click **Save as...** to export the PNG wherever you like.

Generated previews are written to `output/preview.png`; saved files go
wherever you choose via the save dialog.

## Project structure

```
├── main.py        # GUI application (customtkinter)
├── generator.py   # QR generation logic (qrcode + Pillow)
└── output/        # preview images
```

## Notes

- **Size accuracy:** the output is built from an integer module grid, so the
  final image can differ from the target by a few pixels (e.g. 400 → 396).
  Supersampled styles (Dot, Rounded, Diamond) may land slightly larger.
- **Logo + scanning:** when a logo is added, error correction is forced to H
  regardless of the dropdown setting, and the logo sits on a rounded backing
  (white, or transparent if the QR background is transparent) for contrast.
- **Long text:** if the content exceeds a QR code's capacity, the app shows
  an error instead of producing an unscannable code.