"""Member 2 — rooms, room types, and availability for a date range."""

from datetime import date

from db import ACTIVE, ROOM_STATES, AppError, Database, changed, positive_integer, required, satang, stay_dates


def available_rooms(conn, check_in, check_out, *, excluding=None, type_id=None, guests=1):
    return conn.execute(
        """SELECT r.Room_ID, r.Room_Number, r.Status, t.Type_ID, t.Type_Name,
                  t.Daily_Rate, t.Max_Guests
           FROM Room r JOIN Room_Type t ON t.Type_ID = r.Type_ID
           WHERE r.Status <> 'maintenance' AND t.Max_Guests >= ?
             AND (? IS NULL OR t.Type_ID = ?)
             AND NOT EXISTS (
                 SELECT 1
                 FROM Booking_Room br JOIN Booking b ON b.Booking_ID = br.Booking_ID
                 WHERE br.Room_ID = r.Room_ID AND b.Booking_Status IN (?, ?, ?)
                   AND b.CheckIn_Date < ? AND b.CheckOut_Date > ?
                   AND (? IS NULL OR b.Booking_ID <> ?)
             )
           ORDER BY r.Room_Number""",
        (guests, type_id, type_id, *ACTIVE, check_out, check_in, excluding, excluding),
    ).fetchall()


class RoomDB(Database):
    def insert(self, room_number, type_id, status="available"):
        self.require_staff()
        if status not in ("available", "maintenance"):
            raise AppError("ห้องใหม่ต้องมีสถานะว่างหรือปิดปรับปรุง")
        with self.write() as conn:
            return conn.execute(
                "INSERT INTO Room (Room_Number, Type_ID, Status) VALUES (?, ?, ?)",
                (required(room_number, "เลขห้อง"), type_id, status),
            ).lastrowid

    def update(self, room_id, room_number, type_id, status):
        self.require_staff()
        if status not in ROOM_STATES:
            raise AppError("กรุณาเลือกสถานะห้อง")
        with self.write() as conn:
            room = conn.execute("SELECT Status FROM Room WHERE Room_ID = ?", (room_id,)).fetchone()
            if room is None:
                raise AppError("ไม่พบห้องที่เลือก")
            if (room["Status"] == "occupied") != (status == "occupied"):
                raise AppError("สถานะมีผู้เข้าพักเปลี่ยนได้จากการเช็กอินและเช็กเอาต์")
            if status == "maintenance" and self.has_active_booking(conn, room_id):
                raise AppError("ห้องนี้มีการจองที่ยังมีผล จึงปิดปรับปรุงไม่ได้")
            changed(conn.execute(
                "UPDATE Room SET Room_Number = ?, Type_ID = ?, Status = ? WHERE Room_ID = ?",
                (required(room_number, "เลขห้อง"), type_id, status, room_id),
            ))

    def delete(self, room_id):
        self.require_staff()
        with self.write() as conn:
            changed(conn.execute("DELETE FROM Room WHERE Room_ID = ?", (room_id,)))

    def select(self, search=""):
        self.require_staff()
        term = f"%{search.strip()}%"
        with self.read() as conn:
            return conn.execute(
                """SELECT r.Room_ID, r.Room_Number, r.Status, t.Type_ID, t.Type_Name,
                          t.Daily_Rate, t.Max_Guests
                   FROM Room r JOIN Room_Type t ON t.Type_ID = r.Type_ID
                   WHERE r.Room_Number LIKE ? OR t.Type_Name LIKE ?
                   ORDER BY r.Room_Number""",
                (term, term),
            ).fetchall()

    def search_available(self, check_in, check_out, *, excluding=None, type_id=None, guests=1):
        if excluding is None:
            self.customer_scope()
        else:
            self.require_staff()
        check_in, check_out = stay_dates(check_in, check_out, new=True)
        guests = positive_integer(guests, "จำนวนผู้เข้าพักต่อห้อง")
        with self.read() as conn:
            return available_rooms(conn, check_in, check_out, excluding=excluding,
                                   type_id=type_id, guests=guests)

    @staticmethod
    def has_active_booking(conn, room_id):
        return conn.execute(
            """SELECT 1 FROM Booking_Room br JOIN Booking b ON b.Booking_ID = br.Booking_ID
               WHERE br.Room_ID = ? AND b.Booking_Status IN (?, ?, ?) AND b.CheckOut_Date > ?
               LIMIT 1""",
            (room_id, *ACTIVE, date.today().isoformat()),
        ).fetchone() is not None


class RoomTypeDB(Database):
    def insert(self, name, daily_rate, max_guests):
        self.require_staff()
        values = self.values(name, daily_rate, max_guests)
        with self.write() as conn:
            return conn.execute(
                """INSERT INTO Room_Type (Type_Name, Daily_Rate, Max_Guests)
                   VALUES (?, ?, ?)""",
                values,
            ).lastrowid

    def update(self, type_id, name, daily_rate, max_guests):
        self.require_staff()
        values = self.values(name, daily_rate, max_guests)
        with self.write() as conn:
            changed(conn.execute(
                """UPDATE Room_Type SET Type_Name = ?, Daily_Rate = ?, Max_Guests = ?
                   WHERE Type_ID = ?""",
                (*values, type_id),
            ))

    def delete(self, type_id):
        self.require_staff()
        with self.write() as conn:
            changed(conn.execute("DELETE FROM Room_Type WHERE Type_ID = ?", (type_id,)))

    def select(self, search=""):
        self.customer_scope()
        with self.read() as conn:
            return conn.execute(
                """SELECT Type_ID, Type_Name, Daily_Rate, Max_Guests FROM Room_Type
                   WHERE Type_Name LIKE ? ORDER BY Type_Name""",
                (f"%{search.strip()}%",),
            ).fetchall()

    @staticmethod
    def values(name, daily_rate, max_guests):
        return (required(name, "ชื่อประเภทห้อง"), satang(daily_rate, "ราคาต่อคืน"),
                positive_integer(max_guests, "จำนวนผู้เข้าพักสูงสุด"))
