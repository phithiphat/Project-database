"""Member 3 — reservations, booking detail, and booking status."""

from datetime import date

from db import BOOKING_STATES, AppError, Database, changed, stay_dates, timestamp
from p2_rooms import available_rooms


class BookingDB(Database):
    def insert(self, customer_id, check_in, check_out, room_ids):
        customer_id = self.customer_scope(customer_id)
        if customer_id is None:
            raise AppError("กรุณาเลือกลูกค้า")
        check_in, check_out = stay_dates(check_in, check_out, new=True)
        employee_id = None if self.actor.role == "customer" else self.actor.id

        with self.write() as conn:
            rates = self.room_rates(conn, check_in, check_out, room_ids)
            booking_id = conn.execute(
                """INSERT INTO Booking (Booking_Date, CheckIn_Date, CheckOut_Date,
                                        Customer_ID, Employee_ID)
                   VALUES (?, ?, ?, ?, ?)""",
                (timestamp(), check_in, check_out, customer_id, employee_id),
            ).lastrowid
            self.insert_rooms(conn, booking_id, rates)
            return booking_id

    def update(self, booking_id, check_in, check_out, room_ids):
        self.require_staff()
        check_in, check_out = stay_dates(check_in, check_out, new=True)

        with self.write() as conn:
            booking = self.get_summary(conn, booking_id)
            self.require_editable(booking)
            existing = {
                r["Room_ID"]: r["Booked_Daily_Rate"]
                for r in conn.execute(
                    "SELECT Room_ID, Booked_Daily_Rate FROM Booking_Room WHERE Booking_ID = ?",
                    (booking_id,),
                )
            }
            rates = self.room_rates(conn, check_in, check_out, room_ids, booking_id)
            rates = [(room_id, existing.get(room_id, rate)) for room_id, rate in rates]
            changed(conn.execute(
                """UPDATE Booking SET CheckIn_Date = ?, CheckOut_Date = ?,
                                      Employee_ID = COALESCE(Employee_ID, ?)
                   WHERE Booking_ID = ?""",
                (check_in, check_out, self.actor.id, booking_id),
            ))
            conn.execute("DELETE FROM Booking_Room WHERE Booking_ID = ?", (booking_id,))
            self.insert_rooms(conn, booking_id, rates)

    def delete(self, booking_id):
        self.require_staff()
        with self.write() as conn:
            self.require_editable(self.get_summary(conn, booking_id))
            changed(conn.execute("DELETE FROM Booking WHERE Booking_ID = ?", (booking_id,)))

    def select(self, search="", status=None):
        customer_id = self.customer_scope()
        term = f"%{search.strip()}%"
        with self.read() as conn:
            return conn.execute(
                """SELECT * FROM Booking_Summary
                   WHERE (? IS NULL OR Customer_ID = ?)
                     AND (? IS NULL OR Booking_Status = ?)
                     AND (CAST(Booking_ID AS TEXT) LIKE ? OR Customer_Name LIKE ?
                          OR EXISTS (
                              SELECT 1 FROM Booking_Room br JOIN Room r ON r.Room_ID = br.Room_ID
                              WHERE br.Booking_ID = Booking_Summary.Booking_ID AND r.Room_Number LIKE ?
                          ))
                   ORDER BY Booking_ID DESC""",
                (customer_id, customer_id, status, status, term, term, term),
            ).fetchall()

    def detail(self, booking_id):
        customer_id = self.customer_scope()
        with self.read() as conn:
            booking = self.get_summary(conn, booking_id, customer_id)
            rooms = conn.execute(
                """SELECT br.Room_ID, r.Room_Number, t.Type_ID, t.Type_Name, t.Max_Guests,
                          br.Booked_Daily_Rate
                   FROM Booking_Room br JOIN Room r ON r.Room_ID = br.Room_ID
                   JOIN Room_Type t ON t.Type_ID = r.Type_ID
                   WHERE br.Booking_ID = ? ORDER BY r.Room_Number""",
                (booking_id,),
            ).fetchall()
            payments = conn.execute(
                """SELECT Payment_ID, Payment_Date, Payment_Method, Amount_Paid
                   FROM Payment WHERE Booking_ID = ? ORDER BY Payment_ID""",
                (booking_id,),
            ).fetchall()
            return booking, rooms, payments

    def set_status(self, booking_id, new_status):
        self.require_staff()
        with self.write() as conn:
            booking = self.get_summary(conn, booking_id)
            current = booking["Booking_Status"]
            allowed = {"pending": ("confirmed", "cancelled"), "confirmed": ("cancelled",)}
            if new_status not in allowed.get(current, ()):
                raise AppError(f"ดำเนินการไม่ได้เมื่อสถานะเป็น {BOOKING_STATES[current]}")
            if new_status == "confirmed" and booking["CheckOut_Date"] <= date.today().isoformat():
                raise AppError("วันเช็กเอาต์ของรายการนี้ผ่านไปแล้ว")
            changed(conn.execute(
                """UPDATE Booking SET Booking_Status = ?, Employee_ID = COALESCE(Employee_ID, ?)
                   WHERE Booking_ID = ?""",
                (new_status, self.actor.id, booking_id),
            ))

    @staticmethod
    def get_summary(conn, booking_id, customer_id=None):
        row = conn.execute(
            """SELECT * FROM Booking_Summary WHERE Booking_ID = ?
               AND (? IS NULL OR Customer_ID = ?)""",
            (booking_id, customer_id, customer_id),
        ).fetchone()
        if row is None:
            raise AppError("ไม่พบการจองที่เปิดได้")
        return row

    @staticmethod
    def room_rates(conn, check_in, check_out, room_ids, excluding=None):
        requested = list(dict.fromkeys(room_ids))
        if not requested:
            raise AppError("กรุณาเลือกอย่างน้อยหนึ่งห้อง")
        rates = {
            row["Room_ID"]: row["Daily_Rate"]
            for row in available_rooms(conn, check_in, check_out, excluding=excluding)
        }
        if any(room_id not in rates for room_id in requested):
            raise AppError("ห้องที่เลือกอย่างน้อยหนึ่งห้องจองไม่ได้ในช่วงนี้ กรุณาค้นหาใหม่")
        return [(room_id, rates[room_id]) for room_id in requested]

    @staticmethod
    def insert_rooms(conn, booking_id, rates):
        conn.executemany(
            """INSERT INTO Booking_Room (Booking_ID, Room_ID, Booked_Daily_Rate)
               VALUES (?, ?, ?)""",
            [(booking_id, room_id, rate) for room_id, rate in rates],
        )

    @staticmethod
    def require_editable(booking):
        if booking["Booking_Status"] != "pending" or booking["Paid_Total"]:
            raise AppError("แก้ไขหรือลบได้เฉพาะรายการรอยืนยันที่ยังไม่ได้ชำระ")
