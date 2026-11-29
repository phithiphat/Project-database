"""Shared SQLite connection and rules used by the five program modules."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
import hashlib
import hmac
from pathlib import Path
import re
import secrets
import sqlite3


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "data" / "hotel.sqlite3"
SCHEMA_PATH = PROJECT_DIR / "schema.sql"
ACTIVE = ("pending", "confirmed", "checked_in")
PAYABLE = ("confirmed", "checked_in", "checked_out")
ROOM_STATES = {"available": "ว่าง", "occupied": "มีผู้เข้าพัก", "maintenance": "ปิดปรับปรุง"}
BOOKING_STATES = {
    "pending": "รอยืนยัน", "confirmed": "ยืนยันแล้ว", "cancelled": "ยกเลิก",
    "checked_in": "เช็กอินแล้ว", "checked_out": "เช็กเอาต์แล้ว",
}
METHODS = {"cash": "เงินสด", "transfer": "โอนเงิน", "card": "บัตร"}
MIN_PASSWORD_LENGTH = 8


class AppError(ValueError):
    """An error that may be displayed in the interface."""


@dataclass(frozen=True)
class Actor:
    role: str
    id: int
    name: str


class Database:
    def __init__(self, path=DB_PATH, actor=None):
        self.path = Path(path)
        self.actor = actor

    def connect(self):
        """Open one SQLite connection and enable foreign keys."""
        conn = sqlite3.connect(self.path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def connection(self):
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def read(self):
        with self.connection() as conn:
            conn.execute("BEGIN")
            self.validate_session(conn)
            yield conn

    @contextmanager
    def write(self):
        with self.connection() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                self.validate_session(conn)
                yield conn
                conn.commit()
            except sqlite3.IntegrityError as exc:
                conn.rollback()
                if "FOREIGN KEY" in str(exc):
                    raise AppError("ข้อมูลนี้ถูกอ้างอิงอยู่ หรือข้อมูลที่เลือกไม่มีแล้ว") from exc
                if "UNIQUE" in str(exc):
                    raise AppError("ข้อมูลนี้มีอยู่แล้ว กรุณาตรวจสอบอีเมล ชื่อประเภท หรือเลขห้อง") from exc
                raise AppError("ข้อมูลไม่เป็นไปตามข้อกำหนดของฐานข้อมูล") from exc
            except sqlite3.OperationalError as exc:
                conn.rollback()
                if "locked" in str(exc):
                    raise AppError("ฐานข้อมูลกำลังถูกใช้งาน กรุณาลองอีกครั้ง") from exc
                raise
            except Exception:
                conn.rollback()
                raise

    def validate_session(self, conn):
        if self.actor is None:
            return
        if self.actor.role == "customer":
            query = "SELECT 1 FROM Customer WHERE Customer_ID = ?"
        else:
            self.require_staff()
            query = "SELECT 1 FROM Employee WHERE Employee_ID = ?"
        if conn.execute(query, (self.actor.id,)).fetchone() is None:
            raise AppError("บัญชีหรือสิทธิ์เปลี่ยนแล้ว กรุณาออกจากระบบและเข้าสู่ระบบอีกครั้ง")

    def require_staff(self):
        if self.actor is None or self.actor.role != "employee":
            raise AppError("รายการนี้สำหรับพนักงาน")

    def customer_scope(self, customer_id=None):
        if self.actor is None:
            raise AppError("กรุณาเข้าสู่ระบบ")
        if self.actor.role == "customer":
            if customer_id is not None and customer_id != self.actor.id:
                raise AppError("เปิดได้เฉพาะรายการของตนเอง")
            return self.actor.id
        self.require_staff()
        return customer_id

    def authenticate(self, role, login, password):
        key = login.strip()
        message = "ข้อมูลเข้าสู่ระบบหรือรหัสผ่านไม่ถูกต้อง"
        with self.read() as conn:
            if role == "customer":
                row = conn.execute(
                    """SELECT Customer_ID AS ID, First_Name || ' ' || Last_Name AS Name,
                              'customer' AS Role, Password_Hash
                       FROM Customer WHERE Email = ?""",
                    (key.casefold(),),
                ).fetchone()
            elif role == "staff":
                if not key.isascii() or not key.isdecimal() or len(key) > 12:
                    raise AppError(message)
                row = conn.execute(
                    """SELECT Employee_ID AS ID, Employee_Name AS Name,
                              'employee' AS Role, Password_Hash
                       FROM Employee WHERE Employee_ID = ?""",
                    (int(key),),
                ).fetchone()
            else:
                raise AppError(message)
        if row is None or not verify_password(password, row["Password_Hash"]):
            raise AppError(message)
        return Actor(row["Role"], row["ID"], row["Name"])

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == 2:
                return
            if version == 1:
                self.upgrade_employee_roles(conn)
                return
            if version != 0:
                raise AppError("ฐานข้อมูลเป็นรุ่นที่โปรแกรมนี้เปิดไม่ได้")
            try:
                conn.executescript("BEGIN IMMEDIATE;\n" + SCHEMA_PATH.read_text(encoding="utf-8"))
                if conn.execute("PRAGMA user_version").fetchone()[0] == 0:
                    self.seed_demo(conn)
                    conn.execute("PRAGMA user_version = 2")
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    @staticmethod
    def upgrade_employee_roles(conn):
        # Booking and Booking_Summary refer to this table by name.
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("PRAGMA legacy_alter_table = ON")
        try:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("PRAGMA user_version").fetchone()[0] == 1:
                sequence = conn.execute("SELECT seq FROM sqlite_sequence WHERE name = 'Employee'").fetchone()
                conn.execute(
                    """CREATE TABLE Employee_v2 (
                           Employee_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                           Employee_Name TEXT NOT NULL CHECK (length(trim(Employee_Name)) > 0),
                           Position TEXT NOT NULL DEFAULT 'employee' CHECK (Position = 'employee'),
                           Phone TEXT NOT NULL CHECK (length(trim(Phone)) > 0),
                           Password_Hash TEXT NOT NULL
                       )"""
                )
                conn.execute(
                    """INSERT INTO Employee_v2 (Employee_ID, Employee_Name, Phone, Password_Hash)
                       SELECT Employee_ID, Employee_Name, Phone, Password_Hash FROM Employee"""
                )
                conn.execute("DROP TABLE Employee")
                conn.execute("ALTER TABLE Employee_v2 RENAME TO Employee")
                if sequence is not None:
                    conn.execute("DELETE FROM sqlite_sequence WHERE name = 'Employee'")
                    conn.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('Employee', ?)", sequence)
                if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise AppError("อัปเดตบัญชีพนักงานไม่ได้ เพราะข้อมูลอ้างอิงในฐานข้อมูลไม่ครบ")
                conn.execute("PRAGMA user_version = 2")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.execute("PRAGMA legacy_alter_table = OFF")
            conn.execute("PRAGMA foreign_keys = ON")

    def seed_demo(self, conn):
        conn.executemany(
            """INSERT INTO Customer (First_Name, Last_Name, Phone, Email, Password_Hash)
               VALUES (?, ?, ?, ?, ?)""",
            (
                ("มินตรา", "ใจดี", "0800000101", "mintra@example.test", hash_password("Demo1234")),
                ("ภูมิ", "ทวีสุข", "0800000102", "poom@example.test", hash_password("Demo1234")),
            ),
        )
        conn.execute(
            """INSERT INTO Employee (Employee_Name, Phone, Password_Hash)
               VALUES (?, ?, ?)""",
            ("กานต์ พนักงาน", "0800000201", hash_password("Demo1234")),
        )
        conn.executemany(
            "INSERT INTO Room_Type (Type_Name, Daily_Rate, Max_Guests) VALUES (?, ?, ?)",
            (("Standard", 89000, 2), ("Deluxe", 139000, 3), ("Family", 199000, 4)),
        )
        conn.executemany(
            "INSERT INTO Room (Room_Number, Status, Type_ID) VALUES (?, ?, ?)",
            (
                ("101", "available", 1), ("102", "available", 1), ("201", "available", 2),
                ("202", "maintenance", 2), ("301", "available", 3), ("302", "available", 3),
            ),
        )
        today = date.today()
        booking_id = conn.execute(
            """INSERT INTO Booking (Booking_Date, CheckIn_Date, CheckOut_Date,
                                    Booking_Status, Customer_ID, Employee_ID)
               VALUES (?, ?, ?, 'confirmed', 1, 1)""",
            (timestamp(), today.isoformat(), (today + timedelta(days=2)).isoformat()),
        ).lastrowid
        conn.execute(
            """INSERT INTO Booking_Room (Booking_ID, Room_ID, Booked_Daily_Rate)
               VALUES (?, 3, 139000)""",
            (booking_id,),
        )
        conn.execute(
            """INSERT INTO Payment (Payment_Date, Amount_Paid, Payment_Method, Booking_ID)
               VALUES (?, 50000, 'transfer', ?)""",
            (timestamp(), booking_id),
        )


def hash_password(value):
    if len(value) < MIN_PASSWORD_LENGTH:
        raise AppError(f"รหัสผ่านต้องมีอย่างน้อย {MIN_PASSWORD_LENGTH} ตัวอักษร")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(value.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + "$" + digest.hex()


def verify_password(value, encoded):
    salt, expected = encoded.split("$", 1)
    digest = hashlib.scrypt(value.encode("utf-8"), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(digest.hex(), expected)


def timestamp():
    return datetime.now().isoformat(sep=" ", timespec="seconds")


def required(value, label):
    value = value.strip()
    if not value:
        raise AppError(f"กรุณากรอก{label}")
    return value


def positive_integer(value, label):
    value = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,9}", value) or int(value) <= 0:
        raise AppError(f"{label}ต้องเป็นจำนวนเต็มมากกว่า 0")
    return int(value)


def satang(value, label="จำนวนเงิน"):
    value = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,2})?", value) or Decimal(value) <= 0:
        raise AppError(f"{label}ต้องมากกว่า 0 และมีทศนิยมได้ไม่เกิน 2 ตำแหน่ง")
    return int(Decimal(value) * 100)


def baht(value):
    return f"{Decimal(value) / 100:,.2f}"


def price_input(value):
    return f"{Decimal(value) / 100:.2f}"


def stay_dates(check_in, check_out, *, new=False):
    try:
        first = date.fromisoformat(check_in)
        last = date.fromisoformat(check_out)
        if first.isoformat() != check_in or last.isoformat() != check_out:
            raise ValueError
    except ValueError as exc:
        raise AppError("กรุณากรอกวันที่แบบ YYYY-MM-DD เช่น 2026-12-01") from exc
    if last <= first:
        raise AppError("วันเช็กเอาต์ต้องหลังวันเช็กอิน")
    if new and first < date.today():
        raise AppError("วันเช็กอินต้องเป็นวันนี้หรือวันหลังจากนี้")
    return check_in, check_out


def changed(cursor, message="ไม่พบรายการที่เลือก"):
    if cursor.rowcount != 1:
        raise AppError(message)
