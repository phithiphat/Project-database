"""Start the Thai desktop accommodation reservation program."""

import argparse
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from db import DB_PATH, PROJECT_DIR, Database, AppError
from p1_customers import CustomerDB
from p2_rooms import RoomDB, RoomTypeDB
from p3_bookings import BookingDB
from p4_payments import PaymentDB
from p5_employees import EmployeeDB, StayDB
from screens import (BookingSearch, booking_page, customer_page, employee_page,
                     payment_page, room_page, type_page)
from widgets import (FONT, GOLD, LINE, NAV_ACTIVE, NAV_TEXT, NAVY, WHITE,
                     button, configure_theme, guard)


class HotelApp:
    def __init__(self, root, db_path):
        self.root = root
        self.database = Database(db_path)
        self.actor = None
        self.root.title("ระบบจองที่พัก")
        self.root.minsize(900, 610)
        width = min(1180, root.winfo_screenwidth() - 65)
        height = min(800, root.winfo_screenheight() - 95)
        x = (root.winfo_screenwidth() - width) // 2
        y = max(0, (root.winfo_screenheight() - height) // 2 - 20)
        root.geometry(f"{width}x{height}+{x}+{y}")
        configure_theme(root)
        self.show_login()

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def show_login(self):
        self.actor = None
        self.clear()
        container = tk.Frame(self.root, background=WHITE, highlightthickness=1, highlightbackground=LINE)
        container.place(relx=0.5, rely=0.5, anchor="center")
        cover = tk.Canvas(container, width=370, height=498, highlightthickness=0, bg=NAVY)
        cover.pack(side="left", fill="y")
        try:
            self.login_photo = tk.PhotoImage(file=PROJECT_DIR / "assets" / "room.png")
        except tk.TclError:
            self.login_photo = None
        if self.login_photo is not None:
            cover.create_image(185, 154, image=self.login_photo)
        cover.create_rectangle(0, 381, 370, 510, fill=NAVY, outline="")
        cover.create_rectangle(28, 405, 63, 408, fill=GOLD, outline="")
        cover.create_text(28, 437, text="ระบบจองที่พัก", anchor="w", fill=WHITE, font=(FONT, 24, "bold"))
        cover.create_text(28, 474, text="ค้นหา จอง และจัดการการเข้าพัก", anchor="w",
                          fill=NAV_TEXT, font=(FONT, 10))
        site = ttk.Frame(container, style="White.TFrame", padding=(34, 32))
        site.pack(side="right", fill="both")
        ttk.Label(site, text="เข้าสู่ระบบ", style="White.TLabel", font=(FONT, 24, "bold")).pack(anchor="w")
        role = tk.StringVar(site, value="customer")
        selector = ttk.Frame(site, style="White.TFrame")
        selector.pack(fill="x", pady=(16, 9))
        login_label = ttk.Label(site, style="Field.TLabel")
        login = tk.StringVar(site)
        password = tk.StringVar(site)
        error = tk.StringVar(site)

        def choose_role(clear=True):
            login_label.configure(text="อีเมลลูกค้า" if role.get() == "customer" else "รหัสพนักงาน")
            error.set("")
            if clear:
                login.set("")
                password.set("")

        ttk.Radiobutton(selector, text="ลูกค้า", value="customer", variable=role,
                        style="Role.TRadiobutton", command=choose_role).pack(side="left", fill="x",
                                                                            expand=True, padx=(0, 4))
        ttk.Radiobutton(selector, text="พนักงาน", value="staff", variable=role,
                        style="Role.TRadiobutton", command=choose_role).pack(side="left", fill="x",
                                                                            expand=True, padx=(4, 0))
        login_label.pack(anchor="w", pady=(8, 3))
        login_entry = ttk.Entry(site, textvariable=login, width=35)
        login_entry.pack(fill="x")
        ttk.Label(site, text="รหัสผ่าน", style="Field.TLabel").pack(anchor="w", pady=(12, 3))
        password_entry = ttk.Entry(site, textvariable=password, show="•", width=35)
        password_entry.pack(fill="x")
        ttk.Label(site, textvariable=error, foreground="#8b3933", style="White.TLabel").pack(
            fill="x", pady=(4, 0)
        )

        def submit():
            try:
                actor = self.database.authenticate(role.get(), login.get(), password.get())
            except AppError as exc:
                error.set(str(exc))
                password_entry.focus_set()
                return
            self.start_session(actor)

        action = lambda: guard(self.root, submit)
        button(site, "เข้าสู่ระบบ", action, primary=True).pack(fill="x", pady=(3, 20), ipady=3)
        login_entry.bind("<Return>", lambda _event: action())
        password_entry.bind("<Return>", lambda _event: action())

        tk.Frame(site, bg=LINE, height=1).pack(fill="x", pady=(0, 13))
        ttk.Label(site, text="กรอกบัญชีสาธิต", style="WhiteMuted.TLabel").pack(anchor="w", pady=(0, 6))
        shortcuts = ttk.Frame(site, style="White.TFrame")
        shortcuts.pack(fill="x")

        def fill_demo(role_value, account):
            role.set(role_value)
            choose_role(clear=False)
            login.set(account)
            password.set("Demo1234")
            password_entry.focus_set()

        button(shortcuts, "ลูกค้า", lambda: fill_demo("customer", "mintra@example.test")).pack(side="left", padx=(0, 5))
        button(shortcuts, "พนักงาน", lambda: fill_demo("staff", "1")).pack(side="left")
        choose_role(clear=False)
        login_entry.focus_set()

    def start_session(self, actor):
        self.actor = actor
        args = (self.database.path, actor)
        self.customers = CustomerDB(*args)
        self.rooms = RoomDB(*args)
        self.types = RoomTypeDB(*args)
        self.bookings = BookingDB(*args)
        self.payments = PaymentDB(*args)
        self.employees = EmployeeDB(*args)
        self.stays = StayDB(*args)
        self.clear()
        sidebar = tk.Frame(self.root, background=NAVY, width=186)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Frame(sidebar, bg=GOLD, width=29, height=3).pack(anchor="w", padx=18, pady=(25, 8))
        tk.Label(sidebar, text="ระบบจองที่พัก", bg=NAVY, fg=WHITE, font=(FONT, 16, "bold"),
                 anchor="w", padx=18).pack(fill="x", pady=(0, 18))
        role_name = "ลูกค้า" if actor.role == "customer" else "พนักงาน"
        main = ttk.Frame(self.root, style="TFrame")
        main.pack(side="left", fill="both", expand=True)
        header = ttk.Frame(main, style="White.TFrame", padding=(24, 10))
        header.pack(fill="x")
        ttk.Label(header, text=role_name, style="Neutral.Badge.TLabel").pack(side="left", padx=(0, 9))
        ttk.Label(header, text=actor.name, style="CardTitle.TLabel").pack(side="left")
        button(header, "ออกจากระบบ", self.show_login).pack(side="right")
        tk.Frame(main, background=LINE, height=1).pack(fill="x")
        self.content = ttk.Frame(main, padding=(24, 17))
        self.content.pack(fill="both", expand=True)
        if actor.role == "customer":
            groups = (("", {"search": "ห้องว่างและจอง", "bookings": "การจองของฉัน"}),)
        else:
            groups = (
                ("งานจอง", {"bookings": "จัดการการจอง", "payments": "การชำระเงิน"}),
                ("จัดการข้อมูล", {"rooms": "ห้องพัก", "types": "ประเภทห้อง", "customers": "ลูกค้า",
                                "employees": "พนักงาน"}),
            )
        self.nav = {}
        for heading, names in groups:
            if heading:
                tk.Label(sidebar, text=heading, bg=NAVY, fg=NAV_TEXT, font=(FONT, 9, "bold"),
                         anchor="w", padx=18).pack(fill="x", pady=(12, 4))
            for key, label in names.items():
                item = tk.Button(sidebar, text=label, anchor="w", padx=12, pady=8,
                                 bg=NAVY, fg=NAV_TEXT, activebackground=NAV_ACTIVE, activeforeground=WHITE,
                                 relief="flat", borderwidth=0, highlightthickness=1,
                                 highlightbackground=NAVY, highlightcolor=GOLD, font=(FONT, 10),
                                 cursor="hand2", command=lambda name=key: self.show_page(name))
                item.pack(fill="x", padx=9, pady=2)
                self.nav[key] = item
        self.show_page(next(iter(self.nav)))

    def show_page(self, name):
        builders = {
            "search": lambda app: BookingSearch(app.content, app, app.customer_booked),
            "bookings": booking_page, "payments": payment_page, "rooms": room_page,
            "types": type_page, "customers": customer_page, "employees": employee_page,
        }
        if name not in self.nav:
            raise AppError("เมนูนี้ไม่พร้อมใช้งานสำหรับบัญชีนี้")

        def render():
            for child in self.content.winfo_children():
                child.destroy()
            screen = builders[name](self)
            screen.pack(fill="both", expand=True)
            for key, item in self.nav.items():
                item.configure(bg=NAV_ACTIVE if key == name else NAVY, fg=WHITE if key == name else NAV_TEXT)
            return screen

        return guard(self.root, render)

    def customer_booked(self, booking_id):
        self.show_page("bookings")
        messagebox.showinfo("ส่งคำขอจองแล้ว", f"การจอง #{booking_id} อยู่ระหว่างรอยืนยัน", parent=self.root)


def main():
    parser = argparse.ArgumentParser(description="ระบบจองที่พัก")
    parser.add_argument("--db", type=Path, default=DB_PATH, help="ตำแหน่งไฟล์ SQLite")
    args = parser.parse_args()
    root = tk.Tk()
    root.withdraw()

    def start():
        app = HotelApp(root, args.db)
        app.database.initialize()
        return app

    app = guard(root, start)
    if app is None:
        root.destroy()
        return 1
    root.deiconify()
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
