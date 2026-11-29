"""Member 4 — payment entries and outstanding balances."""

from db import METHODS, PAYABLE, AppError, Database, changed, satang, timestamp
from p3_bookings import BookingDB


class PaymentDB(Database):
    def insert(self, booking_id, amount, method):
        self.require_staff()
        amount = self.payment_values(amount, method)
        with self.write() as conn:
            booking = self.payable_booking(conn, booking_id)
            if amount > booking["Balance"]:
                raise AppError("ยอดชำระสูงกว่ายอดคงเหลือ")
            return conn.execute(
                """INSERT INTO Payment (Payment_Date, Amount_Paid, Payment_Method, Booking_ID)
                   VALUES (?, ?, ?, ?)""",
                (timestamp(), amount, method, booking_id),
            ).lastrowid

    def update(self, payment_id, amount, method):
        self.require_staff()
        amount = self.payment_values(amount, method)
        with self.write() as conn:
            payment = self.get_payment(conn, payment_id)
            booking = self.payable_booking(conn, payment["Booking_ID"])
            if amount > booking["Balance"] + payment["Amount_Paid"]:
                raise AppError("ยอดชำระรวมจะสูงกว่าค่าห้อง")
            changed(conn.execute(
                "UPDATE Payment SET Amount_Paid = ?, Payment_Method = ? WHERE Payment_ID = ?",
                (amount, method, payment_id),
            ))

    def delete(self, payment_id):
        self.require_staff()
        with self.write() as conn:
            payment = self.get_payment(conn, payment_id)
            self.payable_booking(conn, payment["Booking_ID"])
            changed(conn.execute("DELETE FROM Payment WHERE Payment_ID = ?", (payment_id,)))

    def select(self, booking_id=None, search=""):
        self.require_staff()
        term = f"%{search.strip()}%"
        with self.read() as conn:
            return conn.execute(
                """SELECT p.*, b.Customer_Name, b.Booking_Status, b.Total_Price,
                          b.Paid_Total, b.Balance
                   FROM Payment p JOIN Booking_Summary b ON b.Booking_ID = p.Booking_ID
                   WHERE (? IS NULL OR p.Booking_ID = ?)
                     AND (CAST(p.Booking_ID AS TEXT) LIKE ? OR b.Customer_Name LIKE ?
                          OR CAST(p.Payment_ID AS TEXT) LIKE ?)
                   ORDER BY p.Payment_ID DESC""",
                (booking_id, booking_id, term, term, term),
            ).fetchall()

    @staticmethod
    def payment_values(amount, method):
        if method not in METHODS:
            raise AppError("กรุณาเลือกวิธีชำระเงิน")
        return satang(amount)

    @staticmethod
    def get_payment(conn, payment_id):
        payment = conn.execute("SELECT * FROM Payment WHERE Payment_ID = ?", (payment_id,)).fetchone()
        if payment is None:
            raise AppError("ไม่พบรายการชำระเงินที่เลือก")
        return payment

    @staticmethod
    def payable_booking(conn, booking_id):
        booking = BookingDB.get_summary(conn, booking_id)
        if booking["Booking_Status"] not in PAYABLE:
            raise AppError("บันทึกหรือแก้ไขการชำระได้สำหรับการจองที่ยืนยันแล้วหรือเข้าพักแล้ว")
        return booking
