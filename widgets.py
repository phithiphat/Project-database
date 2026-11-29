"""Small Tkinter components used throughout the accommodation booking app."""

from calendar import Calendar
from dataclasses import dataclass
from datetime import date
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from db import AppError


NAVY = "#14342d"
NAV_TEXT = "#c4d5ca"
NAV_ACTIVE = "#275244"
GOLD = "#e2bd83"
BG = "#f5f5ef"
WHITE = "#ffffff"
INK = "#192e26"
MUTED = "#53645b"
TEAL = "#1e614c"
TEAL_HOVER = "#154c3c"
LINE = "#dce4dc"
TINT = "#eaf3ea"
FONT = "Tahoma"


def configure_theme(root):
    root.configure(bg=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=(FONT, 10), background=BG, foreground=INK)
    style.configure("TFrame", background=BG)
    style.configure("White.TFrame", background=WHITE)
    style.configure("Card.TFrame", background=WHITE, bordercolor=LINE, borderwidth=1, relief="solid")
    style.configure("TLabel", background=BG)
    style.configure("White.TLabel", background=WHITE)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("WhiteMuted.TLabel", background=WHITE, foreground=MUTED)
    style.configure("Title.TLabel", font=(FONT, 25, "bold"))
    style.configure("DialogTitle.TLabel", font=(FONT, 19, "bold"))
    style.configure("CardTitle.TLabel", background=WHITE, font=(FONT, 12, "bold"))
    style.configure("Field.TLabel", background=WHITE, foreground=MUTED, font=(FONT, 9, "bold"))
    style.configure("Amount.TLabel", background=WHITE, foreground=TEAL, font=(FONT, 21, "bold"))
    style.configure("Month.TLabel", font=(FONT, 12, "bold"))
    style.configure("Badge.TLabel", padding=(9, 4), font=(FONT, 9, "bold"))
    for name, bg, fg in (("Neutral", TINT, TEAL), ("Pending", "#fff0d4", "#764d12"),
                         ("Cancelled", "#f8e9e7", "#8b3933")):
        style.configure(f"{name}.Badge.TLabel", background=bg, foreground=fg)
    style.configure("TButton", padding=(12, 6), background=WHITE, bordercolor=LINE,
                    darkcolor=WHITE, lightcolor=WHITE, focusthickness=1, focuscolor=TEAL)
    style.map("TButton", background=[("disabled", "#f3f5f1"), ("active", TINT)],
              foreground=[("disabled", "#78857d")], bordercolor=[("focus", TEAL)])
    style.configure("Accent.TButton", background=TEAL, foreground=WHITE, bordercolor=TEAL,
                    lightcolor=TEAL, darkcolor=TEAL, font=(FONT, 10, "bold"), focuscolor=GOLD)
    style.map("Accent.TButton", background=[("disabled", LINE), ("active", TEAL_HOVER)],
              foreground=[("disabled", MUTED)], bordercolor=[("disabled", LINE)])
    style.configure("Danger.TButton", foreground="#8b3933")
    style.map("Danger.TButton", background=[("active", "#f8e9e7")],
              foreground=[("disabled", "#78857d")])
    style.layout("Role.TRadiobutton", style.layout("TButton"))
    style.configure("Role.TRadiobutton", padding=(15, 7), background=WHITE, bordercolor=LINE,
                    darkcolor=WHITE, lightcolor=WHITE, focusthickness=1, focuscolor=TEAL)
    style.map("Role.TRadiobutton", background=[("selected", TINT), ("active", BG)],
              foreground=[("selected", TEAL)], bordercolor=[("selected", TEAL), ("focus", TEAL)])
    style.configure("TEntry", padding=(8, 6), bordercolor=LINE, fieldbackground=WHITE)
    style.map("TEntry", bordercolor=[("focus", TEAL)])
    style.configure("TCombobox", padding=(8, 6), bordercolor=LINE, arrowsize=13)
    style.map("TCombobox", fieldbackground=[("readonly", WHITE)],
              selectbackground=[("readonly", WHITE)], selectforeground=[("readonly", INK)],
              bordercolor=[("focus", TEAL)])
    style.configure("Treeview", rowheight=37, background=WHITE, fieldbackground=WHITE,
                    bordercolor=LINE, foreground=INK, borderwidth=0)
    style.configure("Treeview.Heading", background="#f0f4ee", foreground=MUTED,
                    relief="flat", padding=(8, 9), font=(FONT, 9, "bold"))
    style.map("Treeview.Heading", background=[("active", "#f0f4ee")])
    style.map("Treeview", background=[("selected", "#dceee0")], foreground=[("selected", INK)])
    for orientation in ("Vertical", "Horizontal"):
        style.configure(f"{orientation}.TScrollbar", background=LINE, troughcolor=WHITE,
                        bordercolor=WHITE, lightcolor=LINE, darkcolor=LINE, arrowsize=9)


def guard(parent, operation):
    try:
        return operation()
    except AppError as exc:
        messagebox.showwarning("ตรวจสอบรายการ", str(exc), parent=parent)
    except (sqlite3.Error, OSError) as exc:
        messagebox.showerror("ฐานข้อมูล", f"เปิดหรือบันทึกข้อมูลไม่ได้\n{exc}", parent=parent)


def titled(parent, title, description):
    ttk.Label(parent, text=title, style="Title.TLabel").pack(anchor="w")
    if description:
        ttk.Label(parent, text=description, style="Muted.TLabel").pack(anchor="w", pady=(4, 18))


def button(parent, label, command, *, primary=False, danger=False):
    style = "Accent.TButton" if primary else "Danger.TButton" if danger else "TButton"
    return ttk.Button(parent, text=label, command=command, style=style, width=0)


def card(parent, padding=14):
    return ttk.Frame(parent, style="Card.TFrame", padding=padding)


def to_text(value):
    return "" if value is None else str(value)


@dataclass(frozen=True)
class Column:
    key: str
    title: str
    width: int
    format: object = to_text
    align: str = "w"


class Table(ttk.Frame):
    def __init__(self, parent, columns, *, multiple=False, height=9):
        super().__init__(parent, style="White.TFrame")
        self.columns = columns
        self.checkable = multiple
        keys = (["pick"] if multiple else []) + [column.key for column in columns]
        self.tree = ttk.Treeview(self, columns=keys, show="headings", height=height,
                                 selectmode="extended" if multiple else "browse")
        vertical = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")

        def show_horizontal(first, last):
            horizontal.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                horizontal.grid_remove()
            else:
                horizontal.grid()

        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=show_horizontal)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        if multiple:
            self.tree.heading("pick", text="เลือก", anchor="center")
            self.tree.column("pick", width=55, minwidth=55, stretch=False, anchor="center")
            self.tree.bind("<Button-1>", self.toggle_clicked_row)
            self.tree.bind("<space>", self.toggle_focused_row)
            self.tree.bind("<<TreeviewSelect>>", self.update_checkmarks)
        for column in columns:
            self.tree.heading(column.key, text=column.title, anchor=column.align)
            self.tree.column(column.key, width=column.width, minwidth=min(column.width, 65),
                             anchor=column.align)
        self.tree.tag_configure("alternate", background="#f8faf6")
        self.rows = {}

    def set(self, rows, key, *, selected=()):
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        wanted = {str(item) for item in selected}
        for index, row in enumerate(rows):
            item = str(row[key])
            self.rows[item] = row
            values = [col.format(row[col.key]) for col in self.columns]
            if self.checkable:
                values.insert(0, "✓" if item in wanted else "☐")
            self.tree.insert("", "end", iid=item, values=values,
                             tags=("alternate",) if index % 2 else ())
        valid = [item for item in self.rows if item in wanted]
        if valid:
            self.tree.selection_set(*valid)
            self.tree.focus(valid[0])
            self.tree.see(valid[0])

    def toggle_clicked_row(self, event):
        shift_or_control = event.state & (0x0001 | 0x0004)
        if shift_or_control or self.tree.identify_region(event.x, event.y) != "cell":
            return
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.focus_set()
            self.tree.focus(row)
            self.tree.selection_toggle(row)
            return "break"

    def toggle_focused_row(self, _event):
        row = self.tree.focus()
        if row:
            self.tree.selection_toggle(row)
            return "break"

    def update_checkmarks(self, _event):
        selected = set(self.tree.selection())
        for item in self.rows:
            self.tree.set(item, "pick", "✓" if item in selected else "☐")

    def selected(self):
        return [self.rows[item] for item in self.tree.selection()]

    def one(self):
        selection = self.selected()
        if not selection:
            raise AppError("กรุณาเลือกรายการในตาราง")
        return selection[0]


class Dialog(tk.Toplevel):
    def __init__(self, parent, title, *, size=None):
        super().__init__(parent)
        self.parent_window = parent.winfo_toplevel()
        self.title(title)
        self.transient(self.parent_window)
        self.previous_grab = None
        self.configure(bg=BG)
        self.withdraw()
        self.body = ttk.Frame(self, padding=22)
        self.body.pack(fill="both", expand=True)
        if size:
            self.geometry(f"{size[0]}x{size[1]}")
            self.minsize(size[0] - 100, size[1] - 30)
        else:
            self.resizable(False, False)
        self.bind("<Escape>", lambda _event: self.destroy())

    def present(self, focus=None):
        self.update_idletasks()
        width = max(self.winfo_width(), self.winfo_reqwidth())
        height = max(self.winfo_height(), self.winfo_reqheight())
        owner = self.parent_window
        x = max(5, owner.winfo_rootx() + (owner.winfo_width() - width) // 2)
        y = max(5, owner.winfo_rooty() + (owner.winfo_height() - height) // 2)
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.wait_visibility()
        self.previous_grab = self.grab_current()
        self.grab_set()
        (focus or self).focus_set()

    def destroy(self):
        previous = self.previous_grab
        super().destroy()
        if previous is not None and previous.winfo_exists() and previous.winfo_viewable():
            previous.grab_set()


MONTH_NAMES = (
    "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
    "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม",
)
WEEKDAYS = ("อา.", "จ.", "อ.", "พ.", "พฤ.", "ศ.", "ส.")


def choose_date(parent, title, value):
    try:
        selected = date.fromisoformat(value.get().strip())
    except ValueError:
        selected = date.today()
    year, month = selected.year, selected.month
    dialog = Dialog(parent, title)
    ttk.Label(dialog.body, text=title, style="DialogTitle.TLabel").pack(anchor="w", pady=(0, 8))
    controls = ttk.Frame(dialog.body)
    controls.pack(fill="x", pady=(0, 8))
    month_label = ttk.Label(controls, style="Month.TLabel", anchor="center")
    grid = ttk.Frame(dialog.body)
    grid.pack(fill="x")

    def accept(day):
        value.set(date(year, month, day).isoformat())
        dialog.destroy()

    def move(offset):
        nonlocal year, month
        year, month_index = divmod(year * 12 + month - 1 + offset, 12)
        month = month_index + 1
        render()

    previous = button(controls, "‹", lambda: move(-1))
    previous.pack(side="left")
    following = button(controls, "›", lambda: move(1))
    following.pack(side="right")
    month_label.pack(fill="x")

    def render():
        month_label.configure(text=f"{MONTH_NAMES[month - 1]} {year}")
        previous.state(("disabled",) if (year, month) == (1, 1) else ("!disabled",))
        following.state(("disabled",) if (year, month) == (9999, 12) else ("!disabled",))
        for widget in grid.winfo_children():
            widget.destroy()
        for column, weekday in enumerate(WEEKDAYS):
            ttk.Label(grid, text=weekday, anchor="center").grid(row=0, column=column, sticky="ew")
        for row, week in enumerate(Calendar(firstweekday=6).monthdayscalendar(year, month), 1):
            for column, day in enumerate(week):
                if day:
                    day_button = button(grid, str(day), lambda chosen=day: accept(chosen),
                                        primary=date(year, month, day) == selected)
                    day_button.configure(width=3)
                    day_button.grid(row=row, column=column, padx=1, pady=1)
        for column in range(len(WEEKDAYS)):
            grid.columnconfigure(column, weight=1)

    render()
    dialog.present()


@dataclass(frozen=True)
class Field:
    title: str
    value: object = ""
    choices: dict | None = None
    secret: bool = False


def choice(parent, options, value=None, *, width=20):
    label = next((label for label, item in options.items() if item == value), "")
    variable = tk.StringVar(parent, value=label)
    entry = ttk.Combobox(parent, textvariable=variable, values=tuple(options), width=width,
                         state="readonly")
    return entry, variable


def form(parent, title, fields, save, *, on_saved, hint=""):
    dialog = Dialog(parent, title)
    ttk.Label(dialog.body, text=title, style="DialogTitle.TLabel").pack(anchor="w", pady=(0, 12))
    panel = card(dialog.body, (17, 12))
    panel.pack(fill="x")
    panel.columnconfigure(1, weight=1)
    variables = []
    inputs = []
    for index, field in enumerate(fields):
        ttk.Label(panel, text=field.title, style="Field.TLabel").grid(
            row=index, column=0, sticky="w", padx=(0, 14)
        )
        if field.choices is not None:
            entry, variable = choice(panel, field.choices, field.value, width=33)
        else:
            variable = tk.StringVar(panel, value=field.value)
            entry = ttk.Entry(panel, textvariable=variable, width=36,
                              show="•" if field.secret else "")
        entry.grid(row=index, column=1, sticky="ew", pady=4)
        variables.append(variable)
        inputs.append(entry)
    if hint:
        ttk.Label(panel, text=hint, style="WhiteMuted.TLabel", wraplength=420).grid(
            row=len(fields), column=0, columnspan=2, sticky="w", pady=(8, 0))

    def submit():
        values = []
        for field, variable in zip(fields, variables):
            value = variable.get()
            if field.choices is not None:
                if value not in field.choices:
                    raise AppError(f"กรุณาเลือก{field.title}")
                value = field.choices[value]
            values.append(value)
        save(*values)
        dialog.destroy()
        guard(parent, on_saved)

    actions = ttk.Frame(dialog.body)
    actions.pack(anchor="e", pady=(14, 0))
    button(actions, "ปิด", dialog.destroy).pack(side="left", padx=(0, 8))
    commit = lambda: guard(dialog, submit)
    button(actions, "บันทึก", commit, primary=True).pack(side="left")
    dialog.bind("<Return>", lambda _event: commit())
    dialog.present(inputs[0])


class RecordPage(ttk.Frame):
    def __init__(self, parent, title, description, columns, key, load, search_hint):
        super().__init__(parent)
        self.key = key
        self.load = load
        self.selection_actions = []
        titled(self, title, description)
        self.filters = card(self, (12, 9))
        self.filters.pack(fill="x", pady=(0, 12))
        search_field = ttk.Frame(self.filters, style="White.TFrame")
        search_field.pack(side="left")
        self.search = tk.StringVar(self)
        ttk.Label(search_field, text=search_hint, style="Field.TLabel").pack(anchor="w", pady=(0, 4))
        self.search_entry = ttk.Entry(search_field, textvariable=self.search, width=25)
        self.search_entry.pack(fill="x")
        self.search_entry.bind("<Return>", lambda _event: guard(self, self.refresh))
        button(self.filters, "ค้นหา", lambda: guard(self, self.refresh)).pack(side="left", anchor="s", padx=7)
        button(self.filters, "รีเฟรช", lambda: guard(self, self.refresh)).pack(side="left", anchor="s")
        panel = card(self, (12, 10))
        panel.pack(fill="both", expand=True)
        self.actions = ttk.Frame(panel, style="White.TFrame")
        self.actions.pack(fill="x", pady=(0, 9))
        self.count = ttk.Label(self.actions, style="WhiteMuted.TLabel")
        self.count.pack(side="right", padx=(6, 0))
        self.workflow = ttk.Frame(panel, style="White.TFrame")
        self.table = Table(panel, columns)
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", lambda _event: self.update_actions(), add="+")

    def refresh(self):
        selection = [row[self.key] for row in self.table.selected()]
        rows = self.load(self.search.get())
        self.table.set(rows, self.key, selected=selection)
        self.count.configure(text=f"{len(rows)} รายการ")
        self.update_actions()

    def update_actions(self):
        selection = self.table.selected()
        for control, when in self.selection_actions:
            enabled = bool(selection) and (when is None or when(selection[0]))
            control.state(("!disabled",) if enabled else ("disabled",))

    def add_action(self, label, command, *, selected=False, primary=False, danger=False,
                   when=None, workflow=False):
        def execute():
            return command(self.table.one()) if selected else command()
        action = lambda: guard(self, execute)
        bar = self.workflow if workflow else self.actions
        if workflow and not bar.winfo_manager():
            bar.pack(before=self.table, fill="x", pady=(0, 9))
        control = button(bar, label, action, primary=primary, danger=danger)
        control.pack(side="left", padx=(0, 6))
        if selected:
            self.selection_actions.append((control, when))
            control.state(("disabled",))
        return action

    def delete_action(self, label, delete, *, when=None):
        def remove(row):
            if messagebox.askyesno("ยืนยันการลบ", "ต้องการลบรายการที่เลือกหรือไม่?", parent=self):
                delete(row[self.key])
                self.refresh()
        self.add_action(label, remove, selected=True, danger=True, when=when)
