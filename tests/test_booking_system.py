from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from db import SCHEMA_PATH, AppError, Database, hash_password
from p1_customers import CustomerDB
from p2_rooms import RoomDB, RoomTypeDB
from p3_bookings import BookingDB
from p4_payments import PaymentDB
from p5_employees import EmployeeDB, StayDB


class BookingSystemTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.db = Database(self.path)
        self.db.initialize()
        self.staff = self.db.authenticate("staff", "1", "Demo1234")
        self.customer = self.db.authenticate("customer", "mintra@example.test", "Demo1234")
        self.bookings = BookingDB(self.path, self.staff)
        self.rooms = RoomDB(self.path, self.staff)
        self.payments = PaymentDB(self.path, self.staff)
        self.stays = StayDB(self.path, self.staff)
        self.start = date.today()

    def day(self, offset):
        return (self.start + timedelta(days=offset)).isoformat()

    def test_accounts_scope_and_reopening(self):
        self.db.initialize()
        with self.db.read() as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        with self.assertRaises(AppError):
            self.db.authenticate("staff", "1", "incorrect")
        other = self.db.authenticate("customer", "poom@example.test", "Demo1234")
        view = BookingDB(self.path, other)
        self.assertEqual(view.select(), [])
        with self.assertRaises(AppError):
            view.detail(1)
        with self.assertRaises(AppError):
            view.insert(self.customer.id, self.day(0), self.day(1), [1])
        with self.assertRaises(AppError):
            RoomDB(self.path, other).insert("901", 1)

    def test_customer_room_type_room_and_employee_crud(self):
        args = (self.path, self.staff)
        customers = CustomerDB(*args)
        customer_id = customers.insert("Jane", "Demo", "0800000009", "Jane@example.test", "Pass1234")
        customers.update(customer_id, "Jane", "Updated", "0800000009", "jane@example.test")
        self.assertEqual(customers.select("Updated")[0]["Customer_ID"], customer_id)
        self.assertEqual(self.db.authenticate("customer", "JANE@EXAMPLE.TEST", "Pass1234").id, customer_id)
        customers.delete(customer_id)
        with self.assertRaises(AppError):
            customers.delete(1)

        types = RoomTypeDB(*args)
        type_id = types.insert("Demo room", "1200.75", "3")
        types.update(type_id, "Demo updated", "1400.05", "4")
        room_id = self.rooms.insert("901", type_id)
        self.rooms.update(room_id, "902", type_id, "maintenance")
        self.assertEqual(self.rooms.select("902")[0]["Status"], "maintenance")
        self.assertEqual(types.select("Demo")[0]["Daily_Rate"], 140005)
        with self.assertRaises(AppError):
            types.delete(type_id)
        self.rooms.delete(room_id)
        types.delete(type_id)

        employees = EmployeeDB(*args)
        employee_id = employees.insert("Demo staff", "0800000999", "Pass1234")
        second_staff = self.db.authenticate("staff", str(employee_id), "Pass1234")
        self.assertEqual(second_staff.role, self.staff.role)
        employees.update(employee_id, "Demo updated", "0800000999")
        self.assertEqual(employees.select("Demo updated")[0]["Position"], "employee")
        self.assertEqual(len(EmployeeDB(self.path, second_staff).select()), 2)
        with self.assertRaises(AppError):
            EmployeeDB(self.path, self.customer).select()
        employees.delete(employee_id)
        with self.assertRaises(AppError):
            EmployeeDB(self.path, second_staff).select()
        with self.assertRaises(AppError):
            employees.delete(self.staff.id)

    def test_legacy_staff_and_admin_roles_merge_with_history_and_passwords(self):
        old = Database(self.path.with_name("legacy.sqlite3"))
        schema = SCHEMA_PATH.read_text(encoding="utf-8").replace(
            "CHECK (Position = 'employee')", "CHECK (Position IN ('employee', 'admin'))"
        )
        with old.connection() as conn:
            conn.executescript("BEGIN;\n" + schema)
            old.seed_demo(conn)
            conn.execute(
                """INSERT INTO Employee (Employee_ID, Employee_Name, Position, Phone, Password_Hash)
                   VALUES (7, 'Original admin', 'admin', '0899999999', ?)""",
                (hash_password("Legacy1234"),),
            )
            conn.execute("UPDATE Booking SET Employee_ID = 7 WHERE Booking_ID = 1")
            conn.execute("UPDATE sqlite_sequence SET seq = 12 WHERE name = 'Employee'")
            conn.execute("PRAGMA user_version = 1")
            conn.commit()

        old.initialize()
        old.initialize()
        staff = old.authenticate("staff", "1", "Demo1234")
        former_admin = old.authenticate("staff", "7", "Legacy1234")
        self.assertEqual((staff.role, former_admin.role), ("employee", "employee"))
        employees = EmployeeDB(old.path, staff)
        self.assertEqual([row["Position"] for row in employees.select()], ["employee", "employee"])
        self.assertEqual(employees.insert("New staff", "0800000111", "NewPass99"), 13)
        booking, _, payments = BookingDB(old.path, former_admin).detail(1)
        self.assertEqual((booking["Employee_ID"], booking["Employee_Name"]), (7, "Original admin"))
        self.assertEqual(len(payments), 1)
        with old.read() as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_multi_room_price_snapshot_edit_and_delete(self):
        customer_bookings = BookingDB(self.path, self.customer)
        booking_id = customer_bookings.insert(None, self.day(3), self.day(5), [1, 3])
        summary, rooms, _payment = customer_bookings.detail(booking_id)
        self.assertEqual((summary["Employee_ID"], summary["Total_Nights"], summary["Total_Price"]),
                         (None, 2, 456000))
        self.assertEqual([row["Room_ID"] for row in rooms], [1, 3])
        RoomTypeDB(self.path, self.staff).update(1, "Standard", "950", "2")
        self.bookings.update(booking_id, self.day(4), self.day(7), [1, 2])
        summary, rooms, _payment = self.bookings.detail(booking_id)
        self.assertEqual(summary["Total_Price"], 552000)
        self.assertEqual([row["Booked_Daily_Rate"] for row in rooms], [89000, 95000])
        self.assertEqual(self.bookings.select("101", "pending")[0]["Booking_ID"], booking_id)
        self.bookings.delete(booking_id)
        with self.db.read() as conn:
            query = "SELECT 1 FROM Booking_Room WHERE Booking_ID = ?"
            self.assertEqual(conn.execute(query, (booking_id,)).fetchall(), [])

    def test_search_boundaries_validation_and_atomic_insert(self):
        self.assertNotIn(3, {row["Room_ID"] for row in self.rooms.search_available(self.day(1), self.day(2))})
        self.assertIn(3, {row["Room_ID"] for row in self.rooms.search_available(self.day(2), self.day(3))})
        for dates, room_ids in [
            ((self.day(0), self.day(0)), [1]),
            ((self.day(-1), self.day(0)), [1]),
            (("2026-2-03", self.day(3)), [1]),
            ((self.day(0), self.day(1)), [4]),
            ((self.day(0), self.day(1)), [1, 3]),
        ]:
            with self.subTest(dates=dates, rooms=room_ids), self.assertRaises(AppError):
                self.bookings.insert(1, *dates, room_ids)
        self.assertEqual(len(self.bookings.select()), 1)
        with self.db.write() as conn:
            conn.execute(
                """CREATE TRIGGER test_second_room_failure BEFORE INSERT ON Booking_Room
                   WHEN NEW.Room_ID = 2
                   BEGIN SELECT RAISE(ABORT, 'test rollback'); END"""
            )
        with self.assertRaises(AppError):
            self.bookings.insert(1, self.day(0), self.day(1), [1, 2])
        self.assertEqual(len(self.bookings.select()), 1)
        self.assertIn(1, {row["Room_ID"] for row in self.rooms.search_available(self.day(0), self.day(1))})

    def test_concurrent_reservations_only_one_wins(self):
        waiting = Barrier(2)

        def reserve():
            repository = BookingDB(self.path, self.staff)
            waiting.wait(timeout=5)
            try:
                repository.insert(1, self.day(8), self.day(9), [1])
                return True
            except AppError as exc:
                self.assertIn("ห้องที่เลือก", str(exc))
                return False

        with ThreadPoolExecutor(max_workers=2) as threads:
            first = threads.submit(reserve)
            second = threads.submit(reserve)
            self.assertEqual(sorted([first.result(), second.result()]), [False, True])

    def test_stay_and_partial_payments(self):
        booking_id = self.bookings.insert(1, self.day(0), self.day(2), [1, 2])
        with self.assertRaises(AppError):
            self.rooms.update(1, "101", 1, "maintenance")
        with self.assertRaises(AppError):
            self.stays.check_in(booking_id)
        self.bookings.set_status(booking_id, "confirmed")
        part = self.payments.insert(booking_id, "500", "transfer")
        self.payments.update(part, "600.50", "card")
        extra = self.payments.insert(booking_id, "0.50", "cash")
        self.payments.delete(extra)
        with self.assertRaises(AppError):
            self.payments.insert(booking_id, "3000", "cash")
        self.stays.check_in(booking_id)
        self.assertEqual([r["Status"] for r in self.rooms.select("10")], ["occupied", "occupied"])
        with self.assertRaises(AppError):
            self.bookings.set_status(booking_id, "cancelled")
        self.stays.check_out(booking_id)
        self.assertEqual([r["Status"] for r in self.rooms.select("10")], ["available", "available"])
        self.payments.insert(booking_id, "2959.50", "cash")
        summary, _, payments = self.bookings.detail(booking_id)
        self.assertEqual((summary["Paid_Total"], summary["Balance"]), (356000, 0))
        self.assertTrue(summary["Actual_CheckIn_At"] and summary["Actual_CheckOut_At"])
        self.assertEqual(len(payments), 2)
        self.assertEqual(len(self.payments.select(booking_id=booking_id)), 2)

    def test_paid_cancellation_retains_paid_records_and_frees_room(self):
        self.bookings.set_status(1, "cancelled")
        summary, _, payment = self.bookings.detail(1)
        self.assertEqual((summary["Booking_Status"], summary["Paid_Total"], summary["Balance"]),
                         ("cancelled", 50000, 0))
        self.assertEqual(len(payment), 1)
        with self.assertRaises(AppError):
            self.payments.delete(payment[0]["Payment_ID"])
        self.assertIn(3, {row["Room_ID"] for row in self.rooms.search_available(self.day(0), self.day(1))})
        self.bookings.insert(1, self.day(0), self.day(1), [3])


if __name__ == "__main__":
    unittest.main()
