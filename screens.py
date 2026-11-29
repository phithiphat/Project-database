"""Reservation and back-office screens."""

from datetime import date, timedelta
import tkinter as tk
from tkinter import messagebox, ttk

from db import (BOOKING_STATES, METHODS, PAYABLE, ROOM_STATES,
                AppError, baht, price_input)
from p3_bookings import BookingDB
from widgets import (LINE, Column, Dialog, Field, RecordPage, Table, button, card, choose_date,
                     choice, form, guard, titled)


def label_for(values):
    return values.__getitem__


def options_for(rows, id_key, name):
    return {f"{row[id_key]} · {name(row)}": row[id_key] for row in rows}


def customer_name(row):
    return f'{row["First_Name"]} {row["Last_Name"]}'


def customer_page(app):
    db = app.customers
    page = RecordPage(app.content, "ลูกค้า", "ข้อมูลติดต่อและบัญชีสำหรับเข้าใช้งาน",
                      (Column("Customer_ID", "รหัส", 70), Column("First_Name", "ชื่อ", 145),
                       Column("Last_Name", "นามสกุล", 145), Column("Phone", "เบอร์โทร", 140),
                       Column("Email", "อีเมล", 220)),
                      "Customer_ID", db.select, "ชื่อ เบอร์โทร หรืออีเมล")

    def edit(row=None):
        keys = ("First_Name", "Last_Name", "Phone", "Email")
        labels = ("ชื่อ", "นามสกุล", "เบอร์โทร", "อีเมล")
        fields = [Field(label, row[key] if row else "") for key, label in zip(keys, labels)]
        fields.append(Field("รหัสผ่านใหม่" if row else "รหัสผ่าน", secret=True))

        def save(*values):
            if row:
                db.update(row["Customer_ID"], *values)
            else:
                db.insert(*values)

        form(page, "แก้ไขลูกค้า" if row else "เพิ่มลูกค้า", fields, save, on_saved=page.refresh,
             hint="เว้นรหัสผ่านไว้เมื่อต้องการใช้รหัสเดิม" if row else "รหัสผ่านอย่างน้อย 8 ตัวอักษร")

    page.add_action("เพิ่มลูกค้า", edit, primary=True)
    page.add_action("แก้ไข", edit, selected=True)
    page.delete_action("ลบ", db.delete)
    page.refresh()
    return page


def room_page(app):
    db = app.rooms
    page = RecordPage(app.content, "ห้องพัก", "สถานะปัจจุบันและข้อมูลห้องแต่ละห้อง",
                      (Column("Room_Number", "เลขห้อง", 90), Column("Type_Name", "ประเภท", 155),
                       Column("Status", "สถานะปัจจุบัน", 150, label_for(ROOM_STATES)),
                       Column("Daily_Rate", "บาท / คืน", 145, baht),
                       Column("Max_Guests", "จำนวนผู้เข้าพักสูงสุด", 155)),
                      "Room_ID", db.select, "เลขห้องหรือชื่อประเภท")

    def edit(row=None):
        types = options_for(app.types.select(), "Type_ID", lambda item: item["Type_Name"])
        if not types:
            raise AppError("กรุณาเพิ่มประเภทห้องก่อน")
        allowed = {ROOM_STATES[key]: key for key in ("available", "maintenance")}
        if row and row["Status"] == "occupied":
            allowed = {ROOM_STATES["occupied"]: "occupied"}
        fields = [
            Field("เลขห้อง", row["Room_Number"] if row else ""),
            Field("ประเภทห้อง", row["Type_ID"] if row else None, types),
            Field("สถานะ", row["Status"] if row else "available", allowed),
        ]

        def save(*values):
            if row:
                db.update(row["Room_ID"], *values)
            else:
                db.insert(*values)

        form(page, "แก้ไขห้องพัก" if row else "เพิ่มห้องพัก", fields, save, on_saved=page.refresh)

    page.add_action("เพิ่มห้องพัก", edit, primary=True)
    page.add_action("แก้ไข", edit, selected=True)
    page.delete_action("ลบ", db.delete)
    page.refresh()
    return page


def type_page(app):
    db = app.types
    page = RecordPage(app.content, "ประเภทห้อง", "กำหนดราคาต่อคืนและจำนวนผู้เข้าพักสูงสุด",
                      (Column("Type_ID", "รหัส", 90), Column("Type_Name", "ชื่อประเภท", 235),
                       Column("Daily_Rate", "บาท / คืน", 175, baht),
                       Column("Max_Guests", "จำนวนผู้เข้าพักสูงสุด", 185)),
                      "Type_ID", db.select, "ชื่อประเภทห้อง")

    def edit(row=None):
        fields = [
            Field("ชื่อประเภท", row["Type_Name"] if row else ""),
            Field("ราคาต่อคืน (บาท)", price_input(row["Daily_Rate"]) if row else ""),
            Field("จำนวนผู้เข้าพักสูงสุด", row["Max_Guests"] if row else ""),
        ]

        def save(*values):
            if row:
                db.update(row["Type_ID"], *values)
            else:
                db.insert(*values)

        form(page, "แก้ไขประเภทห้อง" if row else "เพิ่มประเภทห้อง", fields, save, on_saved=page.refresh)

    page.add_action("เพิ่มประเภทห้อง", edit, primary=True)
    page.add_action("แก้ไข", edit, selected=True)
    page.delete_action("ลบ", db.delete)
    page.refresh()
    return page


def employee_page(app):
    db = app.employees
    page = RecordPage(app.content, "พนักงาน", "จัดการข้อมูลติดต่อและบัญชีพนักงาน",
                      (Column("Employee_ID", "รหัสเข้าสู่ระบบ", 130),
                       Column("Employee_Name", "ชื่อพนักงาน", 240),
                       Column("Phone", "เบอร์โทร", 180)),
                      "Employee_ID", db.select, "รหัส ชื่อ หรือเบอร์โทร")

    def edit(row=None):
        fields = [
            Field("ชื่อพนักงาน", row["Employee_Name"] if row else ""),
            Field("เบอร์โทร", row["Phone"] if row else ""),
            Field("รหัสผ่านใหม่" if row else "รหัสผ่าน", secret=True),
        ]

        def save(*values):
            if row:
                db.update(row["Employee_ID"], *values)
            else:
                db.insert(*values)

        form(page, "แก้ไขพนักงาน" if row else "เพิ่มพนักงาน", fields, save, on_saved=page.refresh,
             hint="เว้นรหัสผ่านไว้เมื่อต้องการใช้รหัสเดิม" if row else "รหัสพนักงานในตารางใช้สำหรับเข้าสู่ระบบ")

    page.add_action("เพิ่มพนักงาน", edit, primary=True)
    page.add_action("แก้ไข", edit, selected=True)
    page.delete_action("ลบ", db.delete)
    page.refresh()
    return page


class BookingSearch(ttk.Frame):
    def __init__(self, parent, app, on_done, *, editing=None):
        super().__init__(parent)
        self.app = app
        self.on_done = on_done
        self.editing = editing
        start = date.today().isoformat()
        end = (date.today() + timedelta(days=1)).isoformat()
        self.last_dates = None
        self.retained_rates = {}
        self.customer_options = {}
        self.customer = None
        self.initial_selection = []

        if editing is not None:
            booking, rooms, _payments = app.bookings.detail(editing)
            BookingDB.require_editable(booking)
            start, end = booking["CheckIn_Date"], booking["CheckOut_Date"]
            self.retained_rates = {room["Room_ID"]: room["Booked_Daily_Rate"] for room in rooms}
            self.initial_selection = list(self.retained_rates)

        titled(self, "ค้นหาห้องว่าง" if editing is None else f"แก้ไขการจอง #{editing}",
               "เลือกวันจากปฏิทินหรือกรอกเป็น YYYY-MM-DD แล้วกดค้นหาห้องว่าง")
        search_card = card(self, (13, 10))
        search_card.pack(fill="x", pady=(0, 13))
        dates = ttk.Frame(search_card, style="White.TFrame")
        dates.grid(row=0, column=0, sticky="w")
        self.check_in = self.date_field(dates, "วันเช็กอิน", start)
        self.check_out = self.date_field(dates, "วันเช็กเอาต์", end)

        filters = ttk.Frame(search_card, style="White.TFrame")
        filters.grid(row=1, column=0, sticky="w", pady=(8, 0))
        room_types = app.types.select()
        type_names = {row["Type_Name"]: row["Type_ID"] for row in room_types}
        if "ทุกประเภท" in type_names:
            type_names = options_for(room_types, "Type_ID", lambda row: row["Type_Name"])
        self.type_options = {"ทุกประเภท": None, **type_names}
        type_frame = self.filter_group(filters, "ประเภทห้อง")
        type_entry, self.room_type = choice(type_frame, self.type_options, width=14)
        type_entry.pack(fill="x")
        type_entry.bind("<<ComboboxSelected>>", lambda _event: guard(self, self.search))
        self.guests = tk.StringVar(self, value="1")
        guest_frame = self.filter_group(filters, "คน / ห้อง")
        ttk.Entry(guest_frame, textvariable=self.guests, width=6).pack(fill="x")
        button(filters, "ค้นหา", lambda: guard(self, self.search), primary=True).pack(side="left", anchor="s")

        def arrange_filters(event):
            one_row = event.width >= dates.winfo_reqwidth() + filters.winfo_reqwidth() + 30
            if one_row:
                filters.grid_configure(row=0, column=1, pady=0)
            else:
                filters.grid_configure(row=1, column=0, pady=(8, 0))

        search_card.bind("<Configure>", arrange_filters)

        if app.actor.role != "customer" and editing is None:
            row = ttk.Frame(search_card, style="White.TFrame")
            row.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
            ttk.Label(row, text="จองให้ลูกค้า", style="Field.TLabel").pack(side="left", padx=(0, 10))
            self.customer_options = options_for(app.customers.select(), "Customer_ID", customer_name)
            widget, self.customer = choice(row, self.customer_options, width=30)
            widget.pack(side="left")

        layout = ttk.Frame(self)
        layout.pack(fill="both", expand=True)
        layout.columnconfigure(0, weight=1)
        layout.rowconfigure(0, weight=1)
        results_card = card(layout, (12, 10))
        results_card.grid(row=0, column=0, sticky="nsew")
        ttk.Label(results_card, text="ห้องว่าง", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 7))
        self.results = ttk.Label(results_card, style="WhiteMuted.TLabel", justify="left")
        self.results.pack(fill="x", pady=(0, 9))
        self.results.bind("<Configure>", lambda event: self.results.configure(wraplength=event.width))
        self.table = Table(results_card, (
            Column("Room_Number", "เลขห้อง", 72), Column("Type_Name", "ประเภทห้อง", 142),
            Column("Daily_Rate", "บาท / คืน", 105, baht, "e"),
            Column("Max_Guests", "คน / ห้อง", 82, align="center"),
        ), multiple=True, height=7)
        self.table.pack(fill="both", expand=True)
        self.table.tree.bind("<<TreeviewSelect>>", lambda _event: self.preview(), add="+")

        quote = card(layout, (14, 13))
        quote.grid(row=0, column=1, sticky="new", padx=(12, 0))
        ttk.Label(quote, text="สรุปการจอง", style="CardTitle.TLabel").pack(anchor="w")
        self.selection = ttk.Label(quote, style="WhiteMuted.TLabel", width=23, wraplength=165, justify="left")
        self.selection.pack(fill="x", pady=(7, 10))
        self.stay_length = ttk.Label(quote, style="White.TLabel")
        self.stay_length.pack(anchor="w")
        tk.Frame(quote, bg=LINE, height=1).pack(fill="x", pady=10)
        ttk.Label(quote, text="ค่าห้องรวม", style="Field.TLabel").pack(anchor="w")
        self.total = ttk.Label(quote, style="Amount.TLabel")
        self.total.pack(anchor="w", pady=(2, 10))
        action_label = "บันทึกการจอง" if editing is None else "บันทึกการแก้ไข"
        self.save_button = button(quote, action_label, lambda: guard(self, self.submit), primary=True)
        self.save_button.pack(fill="x", ipady=3)
        self.check_in.trace_add("write", lambda *_args: self.preview())
        self.check_out.trace_add("write", lambda *_args: self.preview())
        if start >= date.today().isoformat():
            self.search()
        else:
            self.results.configure(text="กรุณาเลือกวันที่ใหม่แล้วกดค้นหา")
            self.preview()

    @staticmethod
    def filter_group(parent, label):
        frame = ttk.Frame(parent, style="White.TFrame")
        frame.pack(side="left", padx=(0, 14))
        ttk.Label(frame, text=label, style="Field.TLabel").pack(anchor="w", pady=(0, 4))
        return frame

    def date_field(self, parent, label, value):
        frame = self.filter_group(parent, label)
        variable = tk.StringVar(self, value=value)
        entry = ttk.Entry(frame, textvariable=variable, width=12)
        entry.pack(side="left")
        entry.bind("<Return>", lambda _event: guard(self, self.search))
        button(frame, "ปฏิทิน", lambda: choose_date(frame, label, variable)).pack(side="left", padx=(5, 0))
        return variable

    def dates(self):
        return self.check_in.get().strip(), self.check_out.get().strip()

    def search(self):
        check_in, check_out = self.dates()
        type_name = self.room_type.get()
        type_id = self.type_options[type_name]
        rooms = self.app.rooms.search_available(
            check_in, check_out, excluding=self.editing,
            type_id=type_id, guests=self.guests.get(),
        )
        self.last_dates = check_in, check_out
        selected = [row["Room_ID"] for row in self.table.selected()] or self.initial_selection
        self.initial_selection = []
        rows = [dict(room) for room in rooms]
        for row in rows:
            row["Daily_Rate"] = self.retained_rates.get(row["Room_ID"], row["Daily_Rate"])
        self.table.set(rows, "Room_ID", selected=selected)
        if rows:
            message = f"พบ {len(rows)} ห้อง • คลิกแต่ละห้องเพื่อเลือก"
            if type_id is None:
                found_types = {row["Type_ID"] for row in rows}
                unavailable = [name for name, room_type_id in self.type_options.items()
                               if room_type_id is not None and room_type_id not in found_types]
                if unavailable:
                    message += "\nประเภทที่ไม่มีห้องว่างตามเงื่อนไข " + ", ".join(unavailable)
        elif type_id is None:
            message = "ไม่มีห้องว่างตามเงื่อนไขที่เลือก"
        else:
            message = f"ไม่มีห้อง {type_name} ว่างตามเงื่อนไขที่เลือก"
        self.results.configure(text=message)
        self.preview()

    def preview(self):
        rows = self.table.selected()
        ready = self.last_dates == self.dates() and bool(rows)
        self.save_button.state(("!disabled",) if ready else ("disabled",))
        if not ready:
            self.selection.configure(text="กดค้นหาใหม่หลังเปลี่ยนวันที่" if self.last_dates != self.dates()
                                     else "เลือกห้องจากตารางเพื่อดูราคารวม")
            self.stay_length.configure(text="0 ห้อง")
            self.total.configure(text="—")
            return
        first, last = map(date.fromisoformat, self.last_dates)
        nights = (last - first).days
        total = nights * sum(row["Daily_Rate"] for row in rows)
        room_numbers = ", ".join(row["Room_Number"] for row in rows[:5])
        if len(rows) > 5:
            room_numbers += f" และอีก {len(rows) - 5} ห้อง"
        self.selection.configure(text=f"ห้อง {room_numbers}")
        self.stay_length.configure(text=f"{len(rows)} ห้อง · {nights} คืน")
        self.total.configure(text=f"฿{baht(total)}")

    def submit(self):
        if self.last_dates != self.dates():
            raise AppError("กรุณากดค้นหาใหม่หลังเปลี่ยนวันที่")
        rooms = [row["Room_ID"] for row in self.table.selected()]
        dates = self.dates()
        if self.editing is not None:
            self.app.bookings.update(self.editing, *dates, rooms)
            self.on_done(self.editing)
        else:
            customer_id = None
            if self.customer is not None:
                customer_id = self.customer_options.get(self.customer.get())
            booking_id = self.app.bookings.insert(customer_id, *dates, rooms)
            self.on_done(booking_id)


def booking_editor(page, app, booking_id=None):
    dialog = Dialog(page, "แก้ไขการจอง" if booking_id else "สร้างการจอง", size=(790, 595))

    def saved(new_id):
        dialog.destroy()
        guard(page, page.refresh)
        messagebox.showinfo("บันทึกแล้ว", f"บันทึกการจอง #{new_id} แล้ว", parent=page)

    try:
        screen = BookingSearch(dialog.body, app, saved, editing=booking_id)
        screen.pack(fill="both", expand=True)
        dialog.present()
    except Exception:
        dialog.destroy()
        raise


PAYMENT_COLUMNS = (
    Column("Payment_ID", "รหัสชำระ", 95), Column("Payment_Date", "วันและเวลาชำระ", 180),
    Column("Payment_Method", "วิธีชำระ", 120, label_for(METHODS)),
    Column("Amount_Paid", "ยอดชำระ (฿)", 140, baht, "e"),
)


def booking_detail(page, app, booking_id):
    booking, rooms, payments = app.bookings.detail(booking_id)
    dialog = Dialog(page, f"การจอง #{booking_id}", size=(780, 660))
    body = dialog.body
    status = booking["Booking_Status"]
    heading = ttk.Frame(body)
    heading.pack(fill="x", pady=(0, 5))
    ttk.Label(heading, text=f"การจอง #{booking_id}", style="DialogTitle.TLabel").pack(side="left")
    badge = {"pending": "Pending", "cancelled": "Cancelled"}.get(status, "Neutral")
    ttk.Label(heading, text=BOOKING_STATES[status], style=f"{badge}.Badge.TLabel").pack(side="right")
    lines = [
        f'{booking["CheckIn_Date"]} ถึง {booking["CheckOut_Date"]}   •   {booking["Total_Nights"]} คืน',
        f'ลูกค้า {booking["Customer_Name"]}   •   พนักงานผู้รับรายการ {booking["Employee_Name"] or "รอรับรายการ"}',
    ]
    if booking["Actual_CheckIn_At"]:
        lines.append(f'เช็กอินจริง {booking["Actual_CheckIn_At"]}')
    if booking["Actual_CheckOut_At"]:
        lines.append(f'เช็กเอาต์จริง {booking["Actual_CheckOut_At"]}')
    for line in lines:
        ttk.Label(body, text=line, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))

    totals = ttk.Frame(body)
    totals.pack(fill="x", pady=(12, 0))
    amounts = (("ค่าห้องรวม", "Total_Price"), ("ชำระแล้ว", "Paid_Total"), ("ยอดคงเหลือ", "Balance"))
    for index, (label, key) in enumerate(amounts):
        totals.columnconfigure(index, weight=1, uniform="amounts")
        amount = card(totals, (12, 8))
        amount.grid(row=0, column=index, sticky="ew", padx=(0, 9 if index < 2 else 0))
        ttk.Label(amount, text=label, style="Field.TLabel").pack(anchor="w")
        ttk.Label(amount, text=f'฿{baht(booking[key])}', style="CardTitle.TLabel").pack(anchor="w", pady=(3, 0))
    if status == "cancelled":
        ttk.Label(body, text="ยกเลิกการจองแล้ว ยอดรับเดิมยังแสดงในประวัติ",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
    room_card = card(body, (12, 8))
    room_card.pack(fill="both", expand=True, pady=(10, 0))
    ttk.Label(room_card, text="ห้องที่จอง", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 6))
    room_table = Table(room_card, (
        Column("Room_Number", "เลขห้อง", 85), Column("Type_Name", "ประเภทห้อง", 150),
        Column("Booked_Daily_Rate", "ราคาที่จอง (฿ / คืน)", 205, baht, "e"),
    ), height=2)
    room_table.pack(fill="both", expand=True)
    room_table.set(rooms, "Room_ID")
    payment_card = card(body, (12, 8))
    payment_card.pack(fill="both", expand=True, pady=(10, 0))
    ttk.Label(payment_card, text="ประวัติการชำระเงิน", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 6))
    payment_table = Table(payment_card, PAYMENT_COLUMNS, height=2)
    payment_table.pack(fill="both", expand=True)
    payment_table.set(payments, "Payment_ID")
    button(body, "ปิด", dialog.destroy).pack(anchor="e", pady=(10, 0))
    dialog.present()


def booking_page(app):
    db = app.bookings
    staff = app.actor.role != "customer"
    title = "จัดการการจอง" if staff else "การจองของฉัน"
    status_options = {"ทุกสถานะ": None, **{label: key for key, label in BOOKING_STATES.items()}}

    def load(term):
        return db.select(term, status_options[status_choice.get()])

    columns = [Column("Booking_ID", "เลขจอง", 75)]
    if staff:
        columns.append(Column("Customer_Name", "ลูกค้า", 130))
    columns.extend((
        Column("CheckIn_Date", "เช็กอิน", 105), Column("CheckOut_Date", "เช็กเอาต์", 105),
        Column("Booking_Status", "สถานะ", 120, label_for(BOOKING_STATES)),
        Column("Room_Count", "ห้อง", 50, align="center"), Column("Total_Price", "ค่าห้อง (฿)", 103, baht, "e"),
        Column("Balance", "คงเหลือ (฿)", 103, baht, "e"),
    ))
    page = RecordPage(app.content, title, "เลือกการจองเพื่อดูห้องที่จองและประวัติชำระเงิน",
                      columns, "Booking_ID", load, "เลขจองหรือเลขห้อง" if not staff
                      else "เลขจอง ลูกค้า หรือเลขห้อง")
    status_field = ttk.Frame(page.filters, style="White.TFrame")
    status_field.pack(side="left", padx=(14, 0))
    ttk.Label(status_field, text="สถานะการจอง", style="Field.TLabel").pack(anchor="w", pady=(0, 4))
    status, status_choice = choice(status_field, status_options, width=14)
    status.pack(fill="x")
    status.bind("<<ComboboxSelected>>", lambda _event: guard(page, page.refresh))

    if staff:
        page.add_action("รับจอง", lambda: booking_editor(page, app), primary=True)
    details = page.add_action("ดูรายละเอียด", lambda row: booking_detail(page, app, row["Booking_ID"]),
                              selected=True, primary=not staff)
    page.table.tree.bind("<Double-1>", lambda event: details() if page.table.tree.identify_row(event.y) else None)

    if staff:
        def editable(row):
            return row["Booking_Status"] == "pending" and not row["Paid_Total"]

        ttk.Label(page.workflow, text="สถานะการเข้าพัก", style="Field.TLabel").pack(side="left", padx=(0, 9))
        page.add_action("แก้ไข", lambda row: booking_editor(page, app, row["Booking_ID"]),
                        selected=True, when=editable)
        page.delete_action("ลบ", db.delete, when=editable)
        page.add_action("ยืนยัน", lambda row: change_booking(page, row, db.set_status, "confirmed"),
                        selected=True, primary=True, workflow=True, when=lambda row: row["Booking_Status"] == "pending")
        page.add_action("เช็กอิน", lambda row: change_booking(page, row, app.stays.check_in),
                        selected=True, primary=True, workflow=True, when=lambda row: row["Booking_Status"] == "confirmed")
        page.add_action("เช็กเอาต์", lambda row: change_booking(page, row, app.stays.check_out),
                        selected=True, primary=True, workflow=True, when=lambda row: row["Booking_Status"] == "checked_in")
        page.add_action("ยกเลิก", lambda row: cancel_booking(page, db, row), selected=True,
                        danger=True, workflow=True, when=lambda row: row["Booking_Status"] in ("pending", "confirmed"))
    page.refresh()
    return page


def change_booking(page, row, action, *args):
    action(row["Booking_ID"], *args)
    page.refresh()


def cancel_booking(page, db, row):
    hint = " ประวัติยอดชำระจะยังคงอยู่" if row["Paid_Total"] else ""
    if messagebox.askyesno("ยืนยันการยกเลิก", f'ยกเลิกการจอง #{row["Booking_ID"]}?{hint}', parent=page):
        change_booking(page, row, db.set_status, "cancelled")


def payment_page(app):
    db = app.payments
    columns = (PAYMENT_COLUMNS[0], Column("Booking_ID", "เลขจอง", 80),
               Column("Customer_Name", "ลูกค้า", 142), *PAYMENT_COLUMNS[1:],
               Column("Balance", "คงเหลือ (฿)", 122, baht, "e"))
    page = RecordPage(app.content, "การชำระเงิน", "บันทึกมัดจำและยอดที่รับจากลูกค้า",
                      columns, "Payment_ID", lambda term: db.select(search=term), "เลขจอง เลขชำระ หรือลูกค้า")

    def edit(row=None):
        fields = []
        if row is None:
            bookings = [booking for booking in app.bookings.select()
                        if booking["Booking_Status"] in PAYABLE and booking["Balance"] > 0]
            choices = options_for(bookings, "Booking_ID", lambda booking: (
                f'{booking["Customer_Name"]} · คงเหลือ ฿{baht(booking["Balance"])}'
            ))
            if not choices:
                raise AppError("ไม่มีการจองที่ยืนยันแล้วและมียอดคงเหลือ")
            fields.append(Field("การจอง", choices=choices))
        methods = {label: code for code, label in METHODS.items()}
        fields.extend((
            Field("ยอดที่รับ (บาท)", price_input(row["Amount_Paid"]) if row else ""),
            Field("วิธีชำระ", row["Payment_Method"] if row else "cash", methods),
        ))

        def save(*values):
            if row:
                db.update(row["Payment_ID"], *values)
            else:
                db.insert(*values)

        form(page, "แก้ไขยอดชำระ" if row else "บันทึกการรับชำระ", fields, save, on_saved=page.refresh)

    def payable(row):
        return row["Booking_Status"] in PAYABLE

    page.add_action("บันทึกรับชำระ", edit, primary=True)
    page.add_action("แก้ไข", edit, selected=True, when=payable)
    page.delete_action("ลบ", db.delete, when=payable)
    page.add_action("เปิดการจอง", lambda row: booking_detail(page, app, row["Booking_ID"]), selected=True)
    page.refresh()
    return page
