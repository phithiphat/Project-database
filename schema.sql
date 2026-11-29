CREATE TABLE IF NOT EXISTS Customer (
    Customer_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    First_Name TEXT NOT NULL CHECK (length(trim(First_Name)) > 0),
    Last_Name TEXT NOT NULL CHECK (length(trim(Last_Name)) > 0),
    Phone TEXT NOT NULL CHECK (length(trim(Phone)) > 0),
    Email TEXT COLLATE NOCASE NOT NULL UNIQUE,
    Password_Hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Employee (
    Employee_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    Employee_Name TEXT NOT NULL CHECK (length(trim(Employee_Name)) > 0),
    Position TEXT NOT NULL DEFAULT 'employee' CHECK (Position = 'employee'),
    Phone TEXT NOT NULL CHECK (length(trim(Phone)) > 0),
    Password_Hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Room_Type (
    Type_ID INTEGER PRIMARY KEY,
    Type_Name TEXT COLLATE NOCASE NOT NULL UNIQUE,
    Daily_Rate INTEGER NOT NULL CHECK (typeof(Daily_Rate) = 'integer' AND Daily_Rate > 0),
    Max_Guests INTEGER NOT NULL CHECK (typeof(Max_Guests) = 'integer' AND Max_Guests > 0)
);

CREATE TABLE IF NOT EXISTS Room (
    Room_ID INTEGER PRIMARY KEY,
    Room_Number TEXT COLLATE NOCASE NOT NULL UNIQUE,
    Status TEXT NOT NULL DEFAULT 'available'
        CHECK (Status IN ('available', 'occupied', 'maintenance')),
    Type_ID INTEGER NOT NULL REFERENCES Room_Type(Type_ID) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS Booking (
    Booking_ID INTEGER PRIMARY KEY,
    Booking_Date TEXT NOT NULL,
    CheckIn_Date TEXT NOT NULL,
    CheckOut_Date TEXT NOT NULL,
    Booking_Status TEXT NOT NULL DEFAULT 'pending'
        CHECK (Booking_Status IN ('pending', 'confirmed', 'cancelled', 'checked_in', 'checked_out')),
    Customer_ID INTEGER NOT NULL REFERENCES Customer(Customer_ID) ON DELETE RESTRICT,
    Employee_ID INTEGER REFERENCES Employee(Employee_ID) ON DELETE RESTRICT,
    Actual_CheckIn_At TEXT,
    Actual_CheckOut_At TEXT,
    CHECK (date(CheckIn_Date) IS CheckIn_Date AND length(CheckIn_Date) = 10),
    CHECK (date(CheckOut_Date) IS CheckOut_Date AND length(CheckOut_Date) = 10),
    CHECK (CheckOut_Date > CheckIn_Date),
    CHECK ((Booking_Status IN ('checked_in', 'checked_out')) = (Actual_CheckIn_At IS NOT NULL)),
    CHECK ((Booking_Status = 'checked_out') = (Actual_CheckOut_At IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS Booking_Room (
    Booking_ID INTEGER NOT NULL REFERENCES Booking(Booking_ID) ON DELETE CASCADE,
    Room_ID INTEGER NOT NULL REFERENCES Room(Room_ID) ON DELETE RESTRICT,
    Booked_Daily_Rate INTEGER NOT NULL
        CHECK (typeof(Booked_Daily_Rate) = 'integer' AND Booked_Daily_Rate > 0),
    PRIMARY KEY (Booking_ID, Room_ID)
);

CREATE TABLE IF NOT EXISTS Payment (
    Payment_ID INTEGER PRIMARY KEY,
    Payment_Date TEXT NOT NULL,
    Amount_Paid INTEGER NOT NULL CHECK (typeof(Amount_Paid) = 'integer' AND Amount_Paid > 0),
    Payment_Method TEXT NOT NULL CHECK (Payment_Method IN ('cash', 'transfer', 'card')),
    Booking_ID INTEGER NOT NULL REFERENCES Booking(Booking_ID) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_room_type ON Room(Type_ID);
CREATE INDEX IF NOT EXISTS idx_booking_customer ON Booking(Customer_ID);
CREATE INDEX IF NOT EXISTS idx_booking_employee ON Booking(Employee_ID);
CREATE INDEX IF NOT EXISTS idx_booking_room_room ON Booking_Room(Room_ID, Booking_ID);
CREATE INDEX IF NOT EXISTS idx_payment_booking ON Payment(Booking_ID);

CREATE VIEW IF NOT EXISTS Booking_Summary AS
SELECT totals.*,
       CASE WHEN totals.Booking_Status = 'cancelled' THEN 0
            ELSE totals.Total_Price - totals.Paid_Total END AS Balance
FROM (
    SELECT b.*,
           c.First_Name || ' ' || c.Last_Name AS Customer_Name,
           e.Employee_Name,
           CAST(julianday(b.CheckOut_Date) - julianday(b.CheckIn_Date) AS INTEGER) AS Total_Nights,
           CAST(julianday(b.CheckOut_Date) - julianday(b.CheckIn_Date) AS INTEGER) *
           COALESCE((SELECT SUM(br.Booked_Daily_Rate) FROM Booking_Room br
                     WHERE br.Booking_ID = b.Booking_ID), 0) AS Total_Price,
           COALESCE((SELECT SUM(p.Amount_Paid) FROM Payment p
                     WHERE p.Booking_ID = b.Booking_ID), 0) AS Paid_Total,
           (SELECT COUNT(*) FROM Booking_Room br WHERE br.Booking_ID = b.Booking_ID) AS Room_Count
    FROM Booking b
    JOIN Customer c ON c.Customer_ID = b.Customer_ID
    LEFT JOIN Employee e ON e.Employee_ID = b.Employee_ID
) AS totals;
