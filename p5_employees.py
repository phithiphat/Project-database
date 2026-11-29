"""Member 5 — employee records, check-in, and check-out."""

from datetime import date

from db import AppError, Database, changed, hash_password, required, timestamp
from p3_bookings import BookingDB


class EmployeeDB(Database):
    def insert(self, name, phone, password):
        self.require_staff()
        name = required(name, "ชื่อพนักงาน")
        phone = required(phone, "เบอร์โทร")
        password_hash = hash_password(password)
        with self.write() as conn:
            return conn.execute(
                """INSERT INTO Employee (Employee_Name, Phone, Password_Hash)
                   VALUES (?, ?, ?)""",
                (name, phone, password_hash),
            ).lastrowid

    def update(self, employee_id, name, phone, password=""):
        self.require_staff()
        name = required(name, "ชื่อพนักงาน")
        phone = required(phone, "เบอร์โทร")
        password_hash = hash_password(password) if password else None

        with self.write() as conn:
            changed(conn.execute(
                """UPDATE Employee SET Employee_Name = ?, Phone = ?,
                                       Password_Hash = COALESCE(?, Password_Hash)
                   WHERE Employee_ID = ?""",
                (name, phone, password_hash, employee_id),
            ))

    def delete(self, employee_id):
        self.require_staff()
        if employee_id == self.actor.id:
            raise AppError("ลบบัญชีที่กำลังใช้งานอยู่ไม่ได้")
        with self.write() as conn:
            changed(conn.execute("DELETE FROM Employee WHERE Employee_ID = ?", (employee_id,)))

    def select(self, search=""):
        self.require_staff()
        term = f"%{search.strip()}%"
        with self.read() as conn:
            return conn.execute(
                """SELECT Employee_ID, Employee_Name, Position, Phone
                   FROM Employee
                   WHERE Employee_Name LIKE ? OR Phone LIKE ? OR CAST(Employee_ID AS TEXT) LIKE ?
                   ORDER BY Employee_ID""",
                (term, term, term),
            ).fetchall()


class StayDB(Database):
    def check_in(self, booking_id):
        self.require_staff()
        with self.write() as conn:
            booking = BookingDB.get_summary(conn, booking_id)
            if booking["Booking_Status"] != "confirmed":
                raise AppError("เช็กอินได้เฉพาะรายการที่ยืนยันแล้ว")
            if not booking["CheckIn_Date"] <= date.today().isoformat() < booking["CheckOut_Date"]:
                raise AppError("เช็กอินได้ตั้งแต่วันเข้าพักจนถึงก่อนวันเช็กเอาต์ที่จอง")
            count = self.change_room_status(conn, booking_id, "available", "occupied")
            if not count or count != booking["Room_Count"]:
                raise AppError("ห้องที่จองยังไม่พร้อมเข้าพัก กรุณาตรวจสอบสถานะห้อง")
            changed(conn.execute(
                """UPDATE Booking
                   SET Booking_Status = 'checked_in', Actual_CheckIn_At = ?,
                       Employee_ID = COALESCE(Employee_ID, ?)
                   WHERE Booking_ID = ?""",
                (timestamp(), self.actor.id, booking_id),
            ))

    def check_out(self, booking_id):
        self.require_staff()
        with self.write() as conn:
            booking = BookingDB.get_summary(conn, booking_id)
            if booking["Booking_Status"] != "checked_in":
                raise AppError("เช็กเอาต์ได้เฉพาะรายการที่เช็กอินแล้ว")
            count = self.change_room_status(conn, booking_id, "occupied", "available")
            if not count or count != booking["Room_Count"]:
                raise AppError("สถานะห้องไม่ตรงกับการเข้าพัก กรุณาตรวจสอบห้อง")
            changed(conn.execute(
                """UPDATE Booking SET Booking_Status = 'checked_out', Actual_CheckOut_At = ?
                   WHERE Booking_ID = ?""",
                (timestamp(), booking_id),
            ))

    @staticmethod
    def change_room_status(conn, booking_id, before, after):
        return conn.execute(
            """UPDATE Room SET Status = ?
               WHERE Status = ? AND Room_ID IN (SELECT Room_ID FROM Booking_Room WHERE Booking_ID = ?)""",
            (after, before, booking_id),
        ).rowcount
