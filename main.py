"""QR Code Generator — modern GUI built with customtkinter."""

import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw

from generator import (
    ERROR_LEVELS,
    QR_STYLES,
    QRGenerationError,
    generate_qr,
    load_preview,
)

# Make Windows render crisply on high-DPI screens.
try:
    import ctypes

    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")

PREVIEW_SIZE = 320

# Palette
BG = "#1a1b26"          # window background
CARD = "#24283b"        # card / panel background
CARD_HOVER = "#2f3450"
ACCENT = "#7aa2f7"      # primary accent (soft blue)
ACCENT_HOVER = "#89b4fa"
TEXT = "#c0caf5"        # main text
TEXT_DIM = "#565f89"    # muted text
BORDER = "#3b4261"


class QRApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("QR Code Generator")
        self.geometry("560x760")
        self.minsize(420, 420)
        self.configure(fg_color=BG)
        self._photo = None  # keep a reference or the preview vanishes
        self._last_path: Path | None = None
        self._logo_path: Path | None = None
        self._build_ui()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ----- Header -----
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=24, pady=(24, 8))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="QR Code Generator",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Turn text or links into scannable codes",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_DIM,
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        # ----- Main card (scrollable so the window can shrink) -----
        card = ctk.CTkScrollableFrame(
            self,
            fg_color=CARD,
            corner_radius=16,
            scrollbar_fg_color=CARD,
            scrollbar_button_color=CARD_HOVER,
            scrollbar_button_hover_color=BORDER,
        )
        card.grid(row=1, column=0, sticky="nsew", padx=24, pady=(8, 24))
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(5, weight=1)

        pad = {"padx": 20}

        # Input label
        ctk.CTkLabel(
            card,
            text="TEXT OR URL",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=TEXT_DIM,
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", **pad, pady=(20, 6))

        self.text_input = ctk.CTkTextbox(
            card,
            height=72,
            corner_radius=10,
            border_width=1,
            border_color=BORDER,
            fg_color="#1f2335",
            text_color=TEXT,
            font=ctk.CTkFont(size=14),
        )
        self.text_input.grid(row=1, column=0, sticky="ew", **pad)
        self.text_input.bind("<Control-Return>", lambda e: self.on_generate())

        # Options row
        opts = ctk.CTkFrame(card, fg_color="transparent")
        opts.grid(row=2, column=0, sticky="ew", **pad, pady=(16, 0))
        opts.grid_columnconfigure(1, weight=1)
        opts.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(opts, text="Size (px)", font=ctk.CTkFont(size=12), text_color=TEXT_DIM).grid(
            row=0, column=0, sticky="w"
        )
        self.size_px = ctk.CTkOptionMenu(
            opts,
            values=["200", "300", "400", "500", "600", "800", "1000", "1500"],
            width=70,
            corner_radius=8,
            fg_color="#1f2335",
            button_color=CARD_HOVER,
            button_hover_color=BORDER,
            dropdown_fg_color=CARD,
            text_color=TEXT,
        )
        self.size_px.set("400")
        self.size_px.grid(row=0, column=1, sticky="w", padx=(8, 20))

        ctk.CTkLabel(
            opts, text="Error correction", font=ctk.CTkFont(size=12), text_color=TEXT_DIM
        ).grid(row=0, column=2, sticky="w")
        self.error_level = ctk.CTkOptionMenu(
            opts,
            values=list(ERROR_LEVELS.keys()),
            width=110,
            corner_radius=8,
            fg_color="#1f2335",
            button_color=CARD_HOVER,
            button_hover_color=BORDER,
            dropdown_fg_color=CARD,
            text_color=TEXT,
        )
        self.error_level.set("M (15%)")
        self.error_level.grid(row=0, column=3, sticky="w", padx=(8, 0))

        ctk.CTkLabel(opts, text="Border", font=ctk.CTkFont(size=12), text_color=TEXT_DIM).grid(
            row=1, column=0, sticky="w", pady=(12, 0)
        )
        self.border = ctk.CTkOptionMenu(
            opts,
            values=[str(v) for v in range(0, 11)],
            width=70,
            corner_radius=8,
            fg_color="#1f2335",
            button_color=CARD_HOVER,
            button_hover_color=BORDER,
            dropdown_fg_color=CARD,
            text_color=TEXT,
        )
        self.border.set("4")
        self.border.grid(row=1, column=1, sticky="w", padx=(8, 20), pady=(12, 0))

        ctk.CTkLabel(opts, text="Style", font=ctk.CTkFont(size=12), text_color=TEXT_DIM).grid(
            row=1, column=2, sticky="w", pady=(12, 0)
        )
        self.style = ctk.CTkOptionMenu(
            opts,
            values=QR_STYLES,
            width=110,
            corner_radius=8,
            fg_color="#1f2335",
            button_color=CARD_HOVER,
            button_hover_color=BORDER,
            dropdown_fg_color=CARD,
            text_color=TEXT,
        )
        self.style.set("Square")
        self.style.grid(row=1, column=3, sticky="w", padx=(8, 0), pady=(12, 0))

        # Colors row
        colors = ctk.CTkFrame(card, fg_color="transparent")
        colors.grid(row=3, column=0, sticky="ew", **pad, pady=(16, 0))

        self.fill_color = "#000000"
        self.back_color = "#FFFFFF"

        self.fill_btn = ctk.CTkButton(
            colors,
            text="  Foreground",
            corner_radius=8,
            height=34,
            fg_color=self.fill_color,
            hover_color=CARD_HOVER,
            text_color="white",
            border_width=1,
            border_color=BORDER,
            command=lambda: self.pick_color("fill"),
        )
        self.fill_btn.grid(row=0, column=0, sticky="w")

        self.back_btn = ctk.CTkButton(
            colors,
            text="  Background",
            corner_radius=8,
            height=34,
            fg_color=self.back_color,
            hover_color=CARD_HOVER,
            text_color="black",
            border_width=1,
            border_color=BORDER,
            command=lambda: self.pick_color("back"),
        )
        self.back_btn.grid(row=0, column=1, sticky="w", padx=(10, 0))

        # Transparent background toggle
        self.transparent_var = ctk.BooleanVar(value=False)
        self.transparent_cb = ctk.CTkCheckBox(
            colors,
            text="Transparent background",
            variable=self.transparent_var,
            corner_radius=6,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color=TEXT,
            font=ctk.CTkFont(size=12),
            command=self._on_transparent_toggle,
        )
        self.transparent_cb.grid(row=0, column=2, sticky="e", padx=(10, 0))
        colors.grid_columnconfigure(2, weight=1)

        # Preview area
        preview_frame = ctk.CTkFrame(
            card,
            fg_color="#1f2335",
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
            height=340,
        )
        preview_frame.grid(row=4, column=0, sticky="ew", **pad, pady=(16, 0))
        preview_frame.grid_propagate(False)
        preview_frame.grid_rowconfigure(0, weight=1)
        preview_frame.grid_columnconfigure(0, weight=1)

        self.preview_label = ctk.CTkLabel(
            preview_frame,
            text="Preview will appear here",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_DIM,
        )
        self.preview_label.grid(row=0, column=0, padx=16, pady=16)

        # ----- Action bar -----
        actions = ctk.CTkFrame(card, fg_color="transparent")
        actions.grid(row=5, column=0, sticky="ew", **pad, pady=(16, 20))

        self.generate_btn = ctk.CTkButton(
            actions,
            text="Generate",
            corner_radius=10,
            height=40,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#1a1b26",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.on_generate,
        )
        self.generate_btn.pack(side="left")

        self.save_btn = ctk.CTkButton(
            actions,
            text="Save as...",
            corner_radius=10,
            height=40,
            fg_color=CARD_HOVER,
            hover_color=BORDER,
            text_color=TEXT,
            font=ctk.CTkFont(size=14),
            command=self.on_save,
        )
        self.save_btn.pack(side="left", padx=(10, 0))

        self.logo_btn = ctk.CTkButton(
            actions,
            text="Remove logo",
            corner_radius=10,
            height=40,
            fg_color=CARD_HOVER,
            hover_color=BORDER,
            text_color=TEXT,
            font=ctk.CTkFont(size=14),
            command=self.on_remove_logo,
        )

        self.logo_pick_btn = ctk.CTkButton(
            actions,
            text="Logo...",
            corner_radius=10,
            height=40,
            fg_color=CARD_HOVER,
            hover_color=BORDER,
            text_color=TEXT,
            font=ctk.CTkFont(size=14),
            command=self.on_pick_logo,
        )
        self.logo_pick_btn.pack(side="left", padx=(10, 0))

        self.status = ctk.CTkLabel(
            actions, text="", font=ctk.CTkFont(size=12), text_color=TEXT_DIM
        )
        self.status.pack(side="right")

    # ---------- Actions ----------

    def pick_color(self, which: str) -> None:
        current = self.fill_color if which == "fill" else self.back_color
        color = colorchooser.askcolor(color=current, title=f"Pick {which} color")[1]
        if not color:
            return
        if which == "fill":
            self.fill_color = color
            self.fill_btn.configure(fg_color=color, text_color="white" if _is_dark(color) else "black")
        else:
            self.back_color = color
            self.back_btn.configure(fg_color=color, text_color="white" if _is_dark(color) else "black")

    # ---------- Logo ----------

    def on_pick_logo(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose a logo image",
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        self._logo_path = Path(path)
        if not self.logo_btn.winfo_ismapped():
            self.logo_btn.pack(side="left", padx=(10, 0), after=self.logo_pick_btn)
            self.logo_pick_btn.pack_forget()
        self.logo_btn.configure(text=f"Remove logo ({self._logo_path.name})")
        # Refresh preview if a code is already shown.
        if self._last_path is not None and self._last_path.exists():
            self.on_generate()

    def on_remove_logo(self) -> None:
        self._logo_path = None
        self.logo_btn.pack_forget()
        self.logo_pick_btn.pack(side="left", padx=(10, 0))
        if self._last_path is not None and self._last_path.exists():
            self.on_generate()
            self.status.configure(text="Logo removed")

    def _generate_to(self, path: Path) -> None:
        generate_qr(
            self.text_input.get("1.0", "end"),
            path,
            size_px=int(self.size_px.get()),
            border=int(self.border.get()),
            fill_color=self.fill_color,
            back_color=self.back_color,
            error_level=self.error_level.get(),
            style=self.style.get(),
            logo_path=self._logo_path,
            transparent_bg=self.transparent_var.get(),
        )
        self._last_path = path
        # CTkImage scales properly on high-DPI displays; keep a reference
        # on self or it gets garbage collected.
        pil_img = load_preview(path, PREVIEW_SIZE)
        if self.transparent_var.get():
            # Composite over a checkerboard so transparency is visible.
            pil_img = _checkerboard(pil_img)
        self._photo = ctk.CTkImage(
            light_image=pil_img, dark_image=pil_img, size=pil_img.size
        )
        self.preview_label.configure(image=self._photo, text="")
        self.status.configure(text=f"Saved to {path.name}")

    def _on_transparent_toggle(self) -> None:
        # Refresh the preview so the checkerboard appears/disappears.
        if self._last_path is not None and self._last_path.exists():
            self.on_generate()

    def on_generate(self) -> None:
        text = self.text_input.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("QR Code Generator", "Please enter some text or a URL.")
            return
        try:
            tmp = Path("output") / "preview.png"
            self._generate_to(tmp)
        except QRGenerationError as exc:
            messagebox.showerror("QR Code Generator", str(exc))

    def on_save(self) -> None:
        if self._last_path is None or not self._last_path.exists():
            messagebox.showinfo("QR Code Generator", "Generate a QR code first.")
            return
        target = filedialog.asksaveasfilename(
            title="Save QR code",
            defaultextension=".png",
            filetypes=[("PNG image", "*.png")],
            initialfile=self._last_path.name,
        )
        if not target:
            return
        try:
            self._generate_to(Path(target))
            self.status.configure(text=f"Saved to {target}")
        except (QRGenerationError, OSError) as exc:
            messagebox.showerror("QR Code Generator", f"Could not save:\n{exc}")


def _is_dark(hex_color: str) -> bool:
    """True if a #rrggbb color is dark (used to pick readable button text)."""
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return False
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) < 140


def _checkerboard(img, square: int = 12):
    """Return a copy of an RGBA image composited over a light/dark checkerboard,
    so transparent areas are visible in the preview."""
    bg = Image.new("RGBA", img.size)
    draw = ImageDraw.Draw(bg)
    for y in range(0, img.height, square):
        for x in range(0, img.width, square):
            color = (200, 200, 205, 255) if ((x // square + y // square) % 2) == 0 else (235, 235, 240, 255)
            draw.rectangle((x, y, x + square - 1, y + square - 1), fill=color)
    out = bg.copy()
    out.alpha_composite(img)
    return out.convert("RGB")


if __name__ == "__main__":
    QRApp().mainloop()