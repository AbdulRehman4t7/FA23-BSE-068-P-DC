"""Bright desktop styling shared by the teacher and candidate apps."""
import tkinter as tk
from tkinter import ttk, font as tkfont

BG = "#F1F5FC"
PANEL = "#FFFFFF"
CARD = "#EAF0FF"
TEXT = "#172541"
MUTED = "#52647F"
VIOLET = "#5546D8"
CYAN = "#087F83"
PINK = "#B23E73"
BLUE = "#176BC5"
BORDER = "#DCE5F4"
FONT = "Segoe UI"

_COLORS = {
    "#167F75": "#087F83", "#493C83": "#5546D8", "#A44165": "#B23E73",
    "#493C83".lower(): "#5546D8", "#493C83".upper(): "#5546D8",
}


def rounded(canvas, x1, y1, x2, y2, radius, **kw):
    r = min(radius, (x2-x1)/2, (y2-y1)/2)
    points = (x1+r,y1, x2-r,y1, x2,y1, x2,y1+r, x2,y2-r,
              x2,y2, x2-r,y2, x1+r,y2, x1,y2, x1,y2-r, x1,y1+r, x1,y1)
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kw)


def configure(root):
    root.configure(bg=BG)
    root.minsize(900, 630)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Quiz.Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=TEXT, rowheight=39, font=(FONT, 10), borderwidth=0)
    style.configure("Quiz.Treeview.Heading", background=CARD, foreground=MUTED,
                    font=(FONT, 10, "bold"), padding=10, relief="flat")
    style.map("Quiz.Treeview", background=[("selected", "#DCE5FF")],
              foreground=[("selected", TEXT)])
    style.map("Quiz.Treeview.Heading", background=[("active", "#DCE5FF")])
    style.configure("Quiz.Horizontal.TProgressbar", background="#18A7A0",
                    troughcolor="#DDE7F7", borderwidth=0, thickness=9)


def label(parent, text, size=11, color=TEXT, bg=None, weight="normal", **kw):
    return tk.Label(parent, text=text, font=(FONT, size, weight), fg=color,
                    bg=bg or parent.cget("bg"), **kw)


class Card(tk.Frame):
    """A padded frame with a rounded, bordered surface."""
    def __init__(self, parent, bg=PANEL, radius=18, **kw):
        super().__init__(parent, bg=bg, **kw)
        self.fill, self.radius = bg, radius
        self.surface = tk.Canvas(self, bg=parent.cget("bg"), highlightthickness=0, bd=0)
        self.surface.place(x=0, y=0, relwidth=1, relheight=1)
        self.surface.tk.call("lower", self.surface._w)
        self.bind("<Configure>", self.paint)

    def paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        self.surface.delete("all")
        if w > 4 and h > 4:
            rounded(self.surface, 1, 1, w-1, h-1, self.radius, fill=self.fill, outline=BORDER, width=1)


def card(parent, **kw):
    return Card(parent, **kw)


class Pill(tk.Canvas):
    """Rounded button or badge, with a consistent hover and focus treatment."""
    def __init__(self, parent, text, color, command=None, badge=False):
        self.caption, self.color, self.command, self.badge = text, _COLORS.get(color, color), command, badge
        self.state = "normal"
        self.hover = False
        self.face = tkfont.Font(family=FONT, size=10 if badge else 11, weight="bold")
        self._ready = False
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0,
                         width=self.face.measure(text)+(24 if badge else 38), height=30 if badge else 42,
                         takefocus=0 if badge else 1, cursor="" if badge else "hand2")
        self._ready = True
        self.bind("<Configure>", self.paint)
        if not badge:
            self.bind("<Enter>", lambda e: self.set_hover(True))
            self.bind("<Leave>", lambda e: self.set_hover(False))
            self.bind("<Button-1>", self.invoke)
            self.bind("<Return>", self.invoke)
            self.bind("<space>", self.invoke)
            self.bind("<FocusIn>", self.paint)
            self.bind("<FocusOut>", self.paint)

    def set_hover(self, value):
        self.hover = value
        self.paint()

    def invoke(self, event=None):
        if self.state != "disabled" and self.command:
            self.command()

    def configure(self, cnf=None, **kw):
        if not getattr(self, "_ready", False):
            return super().configure(cnf, **kw)
        if cnf is not None:
            if not isinstance(cnf, dict):
                return super().configure(cnf, **kw)
            kw.update(cnf)
        if "text" in kw:
            self.caption = kw.pop("text")
            kw["width"] = self.face.measure(self.caption)+(24 if self.badge else 38)
        if "bg" in kw:
            self.color = _COLORS.get(kw.pop("bg"), "#5546D8")
        if "state" in kw:
            self.state = kw.pop("state")
        result = super().configure(**kw) if kw else None
        self.paint()
        return result

    config = configure

    def paint(self, event=None):
        if not getattr(self, "_ready", False):
            return
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("all")
        fill = "#A8B5CC" if self.state == "disabled" else self.color
        if self.hover and self.state != "disabled" and not self.badge:
            fill = "#4034BA" if fill == VIOLET else "#12699E"
        rounded(self, 1, 1, w-1, h-1, 15, fill=fill, outline="")
        self.create_text(w/2, h/2, text=self.caption, font=self.face, fill="white")
        if not self.badge and self.focus_get() == self:
            rounded(self, 3, 3, w-3, h-3, 13, fill="", outline="#FFFFFF", width=1)


def button(parent, text, command, color=VIOLET):
    return Pill(parent, text, color, command)


def badge(parent, text, color=VIOLET):
    return Pill(parent, text, color, badge=True)


def entry(parent, variable, width=22):
    return tk.Entry(parent, textvariable=variable, width=width, bg="#F6F8FE", fg=TEXT,
                    insertbackground=TEXT, relief="flat", font=(FONT, 11),
                    highlightthickness=1, highlightbackground=BORDER, highlightcolor=VIOLET)


class Hero(tk.Canvas):
    def __init__(self, parent, subtitle):
        super().__init__(parent, height=126, bg=BG, bd=0, highlightthickness=0)
        self.subtitle = subtitle
        self.bind("<Configure>", self.paint)

    def paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("all")
        if w < 5:
            return
        rounded(self, 1, 1, w-1, h-1, 22, fill=VIOLET, outline="")
        # Inset color bands form the bright horizontal gradient.
        for x in range(18, max(18, w-18), 4):
            t = x/max(w, 1)
            rgb = tuple(round(a+(b-a)*t) for a,b in zip((85,70,216), (9,160,177)))
            color = "#%02x%02x%02x" % rgb
            self.create_rectangle(x, 2, min(x+5,w-18), h-2, fill=color, outline="")
        if w > 700:
            for x,y,r,col in [(w-110,20,66,"#35B9C1"),(w-62,102,52,"#189DAE"),(w-182,100,35,"#288FC2")]:
                self.create_oval(x-r,y-r,x+r,y+r,fill=col,outline="")
            # Keep decorative shapes inside the hero.
            self.create_rectangle(w-220, 0, w-2, 2, fill=BG, outline="")
            self.create_rectangle(w-220, h-2, w-2, h, fill=BG, outline="")
        for dx,dy,col in [(0,0,"#FFFFFF"),(14,0,"#B9E8FF"),(0,14,"#B9E8FF"),(14,14,"#FFFFFF")]:
            rounded(self, 24+dx, 38+dy, 35+dx, 49+dy, 3, fill=col, outline="")
        self.create_text(68, 43, anchor="w", text="Lumen Quiz Studio", fill="white", font=(FONT, 23, "bold"))
        self.create_text(69, 80, anchor="w", text=self.subtitle, fill="#E0F3FF", font=(FONT, 11))
        if w > 760:
            rounded(self, w-355, 46, w-238, 78, 14, fill="#E3F8FF", outline="")
            self.create_text(w-296, 62, text="OFFLINE LAN", fill="#12627C", font=(FONT, 9, "bold"))


def banner(parent, subtitle):
    hero = Hero(parent, subtitle)
    hero.pack(fill="x", padx=26, pady=(20, 16))
    return hero


def workspace_art(parent):
    art = tk.Canvas(parent, width=250, height=150, bg=CARD, highlightthickness=0, bd=0)
    art.create_oval(20, 12, 150, 142, fill="#D4DFFF", outline="")
    art.create_oval(145, 65, 216, 136, fill="#C1F1E9", outline="")
    rounded(art, 62, 17, 177, 139, 13, fill="#B2BFF0", outline="")
    rounded(art, 56, 10, 171, 132, 13, fill="white", outline="#B5C5F0", width=1)
    rounded(art, 69, 21, 109, 32, 5, fill=VIOLET, outline="")
    for y, col in [(45, BLUE), (68, CYAN), (91, PINK)]:
        rounded(art, 69, y, 82, y+13, 4, fill=col, outline="")
        rounded(art, 91, y+3, 153, y+9, 3, fill="#DCE5F7", outline="")
    art.create_oval(151, 99, 196, 144, fill="#087F83", outline="white", width=3)
    art.create_text(174, 121, text="✓", fill="white", font=(FONT, 20, "bold"))
    return art


class Choice(Card):
    def __init__(self, parent, letter, text, variable, value, command):
        super().__init__(parent, radius=12, padx=12, pady=9, takefocus=1, cursor="hand2")
        self.variable, self.value, self.command = variable, value, command
        self.letter = tk.Label(self, text=letter, font=(FONT, 11, "bold"), width=3, pady=5)
        self.letter.pack(side="left", padx=(0, 12))
        self.caption = tk.Label(self, text=text, font=(FONT, 12), fg=TEXT, anchor="w",
                                justify="left", wraplength=600)
        self.caption.pack(side="left", fill="x", expand=True)
        self.tick = tk.Label(self, text="", font=(FONT, 13, "bold"), fg=CYAN, width=2)
        self.tick.pack(side="right")
        for widget in (self, self.surface, self.letter, self.caption, self.tick):
            widget.bind("<Button-1>", self.select)
        self.bind("<space>", self.select)
        self.bind("<Return>", self.select)
        self.trace = variable.trace_add("write", self.update_style)
        self.update_style()

    def select(self, event=None):
        self.focus_set()
        self.variable.set(self.value)
        self.command()

    def update_style(self, *args):
        selected = self.variable.get() == self.value
        self.fill = "#E6E5FF" if selected else PANEL
        self.configure(bg=self.fill)
        self.letter.configure(bg=VIOLET if selected else CARD, fg="white" if selected else VIOLET)
        self.caption.configure(bg=self.fill)
        self.tick.configure(bg=self.fill, text="✓" if selected else "")
        self.paint()

    def destroy(self):
        self.variable.trace_remove("write", self.trace)
        super().destroy()


def choice(parent, letter, text, variable, value, command):
    return Choice(parent, letter, text, variable, value, command)
