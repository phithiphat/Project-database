"""Member 1 — customer records."""

import re

from db import AppError, Database, changed, hash_password, required


class CustomerDB(Database):
    def insert(self, first_name, last_name, phone, email, password):
        self.require_staff()
        contact = self.contact(first_name, last_name, phone, email)
        password_hash = hash_password(password)

        with self.write() as conn:
            return conn.execute(
                """INSERT INTO Customer (First_Name, Last_Name, Phone, Email, Password_Hash)
                   VALUES (?, ?, ?, ?, ?)""",
                (*contact, password_hash),
            ).lastrowid

    def update(self, customer_id, first_name, last_name, phone, email, password=""):
        self.require_staff()
        contact = self.contact(first_name, last_name, phone, email)
        password_hash = hash_password(password) if password else None

        with self.write() as conn:
            changed(conn.execute(
                """UPDATE Customer
                   SET First_Name = ?, Last_Name = ?, Phone = ?, Email = ?,
                       Password_Hash = COALESCE(?, Password_Hash)
                   WHERE Customer_ID = ?""",
                (*contact, password_hash, customer_id),
            ))

    def delete(self, customer_id):
        self.require_staff()
        with self.write() as conn:
            changed(conn.execute("DELETE FROM Customer WHERE Customer_ID = ?", (customer_id,)))

    def select(self, search=""):
        self.require_staff()
        term = f"%{search.strip()}%"
        with self.read() as conn:
            return conn.execute(
                """SELECT Customer_ID, First_Name, Last_Name, Phone, Email
                   FROM Customer
                   WHERE First_Name || ' ' || Last_Name LIKE ? OR Phone LIKE ? OR Email LIKE ?
                   ORDER BY Customer_ID""",
                (term, term, term),
            ).fetchall()

    @staticmethod
    def contact(first_name, last_name, phone, email):
        email = email.strip().casefold()
        if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email):
            raise AppError("กรุณากรอกอีเมลให้ถูกต้อง")
        return (required(first_name, "ชื่อ"), required(last_name, "นามสกุล"),
                required(phone, "เบอร์โทร"), email)
