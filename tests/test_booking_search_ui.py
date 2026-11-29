from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch

from main import HotelApp
from widgets import Dialog


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)


class BookingSearchUITest(unittest.TestCase):
    def setUp(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        root.withdraw()
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(root.destroy)
        self.root = root
        self.app = HotelApp(root, Path(directory.name) / "ui.sqlite3")
        self.app.database.initialize()
        root.geometry("900x610+30000+30000")
        root.deiconify()
        root.update()

    def button(self, parent, title):
        return next(w for w in descendants(parent)
                    if isinstance(w, ttk.Button) and w.cget("text") == title)

    def choose(self, parent, variable, target):
        entry = next(w for w in descendants(parent)
                     if isinstance(w, ttk.Entry) and str(w.cget("textvariable")) == str(variable))
        self.assertTrue(entry.winfo_viewable())
        self.assertIs(entry.master, self.root.nametowidget(entry.pack_info()["in"]))
        calendar_button = self.button(entry.master, "ปฏิทิน")
        self.assertTrue(calendar_button.winfo_viewable())
        current = date.fromisoformat(entry.get())
        calendar_button.invoke()
        self.root.update()
        calendar = self.root.grab_current()
        self.assertIsInstance(calendar, Dialog)
        month_count = (target.year - current.year) * 12 + target.month - current.month
        for _ in range(abs(month_count)):
            self.button(calendar, "›" if month_count > 0 else "‹").invoke()
        self.button(calendar, str(target.day)).invoke()
        self.root.update()
        self.assertEqual(entry.get(), target.isoformat())

    def test_customer_can_pick_dates_and_search(self):
        actor = self.app.database.authenticate("customer", "mintra@example.test", "Demo1234")
        self.app.start_session(actor)
        page = self.app.content.winfo_children()[0]
        self.root.update()
        self.assertNotIn("3", page.table.rows)  # room 201 is already booked
        check_in = date.today() + timedelta(days=3)
        check_out = check_in + timedelta(days=2)
        self.choose(page, page.check_in, check_in)
        self.choose(page, page.check_out, check_out)
        self.button(page, "ค้นหา").invoke()
        self.root.update()
        self.assertEqual(page.last_dates, (check_in.isoformat(), check_out.isoformat()))
        self.assertIn("3", page.table.rows)

    def test_customer_can_select_deluxe_when_no_deluxe_rooms_are_available(self):
        actor = self.app.database.authenticate("customer", "mintra@example.test", "Demo1234")
        self.app.start_session(actor)
        page = self.app.content.winfo_children()[0]
        self.root.update()
        self.assertIn("Deluxe", page.results.cget("text"))
        self.assertNotIn("Deluxe", {row["Type_Name"] for row in page.table.rows.values()})

        selector = next(w for w in descendants(page) if isinstance(w, ttk.Combobox))
        selector.current(selector.cget("values").index("Deluxe"))
        selector.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertFalse(page.table.rows)
        self.assertIn("ไม่มีห้อง Deluxe ว่าง", page.results.cget("text"))
        self.assertTrue(page.save_button.instate(("disabled",)))

        check_in = date.today() + timedelta(days=2)
        page.check_in.set(check_in.isoformat())
        page.check_out.set((check_in + timedelta(days=1)).isoformat())
        self.button(page, "ค้นหา").invoke()
        self.assertEqual([r["Room_Number"] for r in page.table.rows.values()], ["201"])

    def test_staff_calendar_returns_control_to_booking_dialog(self):
        actor = self.app.database.authenticate("staff", "1", "Demo1234")
        self.app.start_session(actor)
        self.root.update()
        self.assertIn("employees", self.app.nav)
        self.button(self.app.content, "รับจอง").invoke()
        self.root.update()
        booking = self.root.grab_current()
        self.assertIsInstance(booking, Dialog)
        page = booking.body.winfo_children()[0]
        self.choose(page, page.check_in, date.today() + timedelta(days=1))
        self.assertIs(self.root.grab_current(), booking)
        booking.destroy()

    def test_click_to_select_multiple_rooms_and_staff_booking_actions(self):
        actor = self.app.database.authenticate("customer", "mintra@example.test", "Demo1234")
        self.app.start_session(actor)
        page = self.app.content.winfo_children()[0]
        self.root.update()
        tree = page.table.tree

        def click_room(room_id):
            x, y, w, h = tree.bbox(room_id, "pick")
            tree.event_generate("<Button-1>", x=x + w // 2, y=y + h // 2)
            self.root.update()

        click_room("1")
        click_room("2")
        self.assertEqual(tree.selection(), ("1", "2"))
        self.assertEqual(tree.set("2", "pick"), "✓")
        self.assertEqual(page.total.cget("text"), "฿1,780.00")
        click_room("2")
        self.assertEqual(tree.set("2", "pick"), "☐")
        self.assertEqual(page.total.cget("text"), "฿890.00")
        click_room("2")

        with patch("main.messagebox.showinfo"):
            self.button(page, "บันทึกการจอง").invoke()
        self.root.update()
        staff = self.app.database.authenticate("staff", "1", "Demo1234")
        self.app.start_session(staff)
        page = self.app.content.winfo_children()[0]
        self.root.update()
        confirm = self.button(page, "ยืนยัน")
        check_in = self.button(page, "เช็กอิน")
        check_out = self.button(page, "เช็กเอาต์")
        self.assertTrue(confirm.instate(("disabled",)))
        page.table.tree.selection_set("2")
        self.root.update()
        self.assertFalse(confirm.instate(("disabled",)))
        self.assertTrue(check_in.instate(("disabled",)))
        confirm.invoke()
        self.root.update()
        self.assertTrue(confirm.instate(("disabled",)))
        self.assertFalse(check_in.instate(("disabled",)))
        check_in.invoke()
        self.root.update()
        self.assertFalse(check_out.instate(("disabled",)))
        check_out.invoke()
        self.assertEqual(page.table.rows["2"]["Booking_Status"], "checked_out")
