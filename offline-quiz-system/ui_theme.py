"""Compact, flat desktop components for the CSC-334 quiz workspace."""
import tkinter as tk
from tkinter import ttk, font as tkfont

BG = "#FAF9F5"
PANEL = "#FFFFFF"
SURFACE = "#F1F0EB"
TEXT = "#1B1C1A"
MUTED = "#465149"
GREEN = "#003B1B"
GREEN_DARK = "#14532D"
GREEN_LIGHT = "#C3FFCE"
GREEN_INK = "#00210D"
ORANGE = "#AC3400"
ORANGE_LIGHT = "#FFEDE8"
RED = "#BA1A1A"
BORDER = "#C0C9BE"
FONT = "Segoe UI"
TITLE = "Segoe UI"
MONO = "Consolas"


def configure(root):
    global FONT, TITLE, MONO
    families = set(tkfont.families(root))
    FONT = "Geist" if "Geist" in families else "Segoe UI"
    TITLE = "Outfit" if "Outfit" in families else "Segoe UI"
    MONO = "Geist Mono" if "Geist Mono" in families else "Consolas"
    root.configure(bg=BG)
    root.minsize(980, 640)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Quiz.Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=TEXT, rowheight=34, font=(FONT, 10), borderwidth=0)
    style.configure("Quiz.Treeview.Heading", background=SURFACE, foreground=MUTED,
                    font=(FONT, 10, "bold"), padding=(8, 9), relief="flat", borderwidth=0)
    style.map("Quiz.Treeview", background=[("selected", "#D8EBDD")], foreground=[("selected", GREEN)])
    style.map("Quiz.Treeview.Heading", background=[("active", "#E5E9E2")])
    style.configure("Quiz.Vertical.TScrollbar", background="#D8DED6", troughcolor=BG,
                    borderwidth=0, arrowcolor=MUTED)
    style.configure("Quiz.Horizontal.TProgressbar", background=GREEN_DARK,
                    troughcolor=SURFACE, borderwidth=0, thickness=6)


def frame(parent, bg=BG, **kw):
    return tk.Frame(parent, bg=bg, **kw)


def panel(parent, **kw):
    return tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, **kw)


def label(parent, text="", size=10, color=TEXT, bg=None, bold=False, mono=False, title=False, **kw):
    face = MONO if mono else TITLE if title else FONT
    return tk.Label(parent, text=text, bg=bg or parent.cget("bg"), fg=color,
                    font=(face, size, "bold" if bold else "normal"), **kw)


def rule(parent):
    return tk.Frame(parent, bg=BORDER, height=1)


def chip(parent, text, bg=GREEN_LIGHT, fg=GREEN_INK, mono=False):
    return label(parent, text, 9, fg, bg=bg, bold=True, mono=mono, padx=8, pady=3)


def button(parent, text, command, kind="primary", **kw):
    colors = {
        "primary": (GREEN, "white", "#14532D"),
        "secondary": (PANEL, GREEN, "#E9F1E8"),
        "danger": (RED, "white", "#981515"),
        "quiet": (SURFACE, TEXT, "#E3E7DF"),
    }
    bg, fg, hover = colors[kind]
    b = tk.Button(parent, text=text, command=command, bg=bg, fg=fg, activebackground=hover,
                  activeforeground=fg, disabledforeground="#7D867C", font=(FONT, 10, "bold"),
                  relief="flat", bd=0, highlightthickness=1, highlightbackground=BORDER if kind == "secondary" else bg,
                  padx=13, pady=7, cursor="hand2", **kw)
    b.bind("<Enter>", lambda e: b.configure(bg=hover) if b.cget("state") != "disabled" else None)
    b.bind("<Leave>", lambda e: b.configure(bg=bg))
    return b


def entry(parent, variable, width=20, mono=False):
    return tk.Entry(parent, textvariable=variable, width=width, bg=SURFACE, fg=TEXT,
                    insertbackground=TEXT, relief="flat", highlightthickness=1,
                    highlightbackground=BORDER, highlightcolor=GREEN_DARK,
                    font=(MONO if mono else FONT, 10), bd=0)


def icon(parent):
    c = tk.Canvas(parent, width=32, height=32, bg=GREEN, highlightthickness=0, bd=0)
    for x, y in ((8, 7), (18, 7), (8, 17), (18, 17)):
        c.create_rectangle(x, y, x+6, y+6, fill="white", outline="")
    return c


def header(root, title, subtitle):
    bar = frame(root, PANEL, padx=20, pady=10)
    bar.pack(fill="x")
    icon(bar).pack(side="left", padx=(0, 10))
    identity = frame(bar, PANEL)
    identity.pack(side="left")
    label(identity, title, 15, TEXT, bold=True, title=True).pack(anchor="w")
    label(identity, subtitle, 9, MUTED, mono=True).pack(anchor="w")
    actions = frame(bar, PANEL)
    actions.pack(side="right")
    rule(root).pack(fill="x")
    return bar, actions


def field(parent, caption, variable, width=20, mono=False):
    box = frame(parent, parent.cget("bg"))
    label(box, caption, 9, MUTED, bold=True).pack(anchor="w", pady=(0, 4))
    entry(box, variable, width, mono).pack(fill="x", ipady=6)
    return box
