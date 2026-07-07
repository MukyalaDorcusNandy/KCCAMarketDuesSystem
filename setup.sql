-- ============================================================
-- KCCA MARKET DUES SYSTEM - Full Database Setup Script
-- Run this entire script in SQL Server Management Studio
-- ============================================================

CREATE DATABASE kcca_market_dues;
GO

USE kcca_market_dues;
GO

-- ============================================================
-- TABLE 1: users
-- ============================================================
CREATE TABLE users (
    user_id       INT IDENTITY(1,1) PRIMARY KEY,
    full_name     NVARCHAR(100) NOT NULL,
    username      NVARCHAR(50)  NOT NULL UNIQUE,
    password_hash NVARCHAR(255) NOT NULL,
    role          NVARCHAR(20)  NOT NULL CHECK (role IN ('Admin', 'Tax Collector')),
    phone         NVARCHAR(20),
    is_active     BIT DEFAULT 1,
    created_at    DATETIME DEFAULT GETDATE()
);
GO

-- ============================================================
-- TABLE 2: markets
-- ============================================================
CREATE TABLE markets (
    market_id    INT IDENTITY(1,1) PRIMARY KEY,
    market_name  NVARCHAR(100) NOT NULL,
    location     NVARCHAR(150),
    is_active    BIT DEFAULT 1,
    created_by   INT FOREIGN KEY REFERENCES users(user_id),
    created_at   DATETIME DEFAULT GETDATE()
);
GO

-- ============================================================
-- TABLE 3: dues_rates
-- ============================================================
CREATE TABLE dues_rates (
    rate_id       INT IDENTITY(1,1) PRIMARY KEY,
    category_name NVARCHAR(100) NOT NULL,
    daily_rate    DECIMAL(10,2) NOT NULL,
    description   NVARCHAR(200),
    is_active     BIT DEFAULT 1,
    created_by    INT FOREIGN KEY REFERENCES users(user_id),
    created_at    DATETIME DEFAULT GETDATE()
);
GO

-- ============================================================
-- TABLE 4: sellers
-- ============================================================
CREATE TABLE sellers (
    seller_id           INT IDENTITY(1,1) PRIMARY KEY,
    full_name           NVARCHAR(100) NOT NULL,
    nin                 NVARCHAR(20)  NOT NULL UNIQUE,
    phone               NVARCHAR(20),
    stall_number        NVARCHAR(20)  NOT NULL UNIQUE,
    market_zone         NVARCHAR(50),
    market_id           INT FOREIGN KEY REFERENCES markets(market_id),
    goods_type          NVARCHAR(100),
    dues_amount         DECIMAL(10,2) NOT NULL DEFAULT 5000.00,
    is_active           BIT DEFAULT 1,
    registration_status NVARCHAR(20) DEFAULT 'Approved',
    registered_by       INT FOREIGN KEY REFERENCES users(user_id),
    flagged_by          INT FOREIGN KEY REFERENCES users(user_id),
    registered_at       DATETIME DEFAULT GETDATE()
);
GO

-- ============================================================
-- TABLE 5: payments
-- ============================================================
CREATE TABLE payments (
    payment_id      INT IDENTITY(1,1) PRIMARY KEY,
    seller_id       INT NOT NULL FOREIGN KEY REFERENCES sellers(seller_id),
    amount_paid     DECIMAL(10,2) NOT NULL,
    payment_date    DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE),
    payment_time    TIME NOT NULL DEFAULT CAST(GETDATE() AS TIME),
    payment_status  NVARCHAR(20) DEFAULT 'Verified' CHECK (payment_status IN ('Verified', 'Flagged', 'Partial')),
    collected_by    INT NOT NULL FOREIGN KEY REFERENCES users(user_id),
    notes           NVARCHAR(255),
    created_at      DATETIME DEFAULT GETDATE()
);
GO

-- ============================================================
-- TABLE 6: receipts
-- ============================================================
CREATE TABLE receipts (
    receipt_id     INT IDENTITY(1,1) PRIMARY KEY,
    receipt_number NVARCHAR(20)  NOT NULL UNIQUE,
    payment_id     INT NOT NULL FOREIGN KEY REFERENCES payments(payment_id),
    seller_id      INT NOT NULL FOREIGN KEY REFERENCES sellers(seller_id),
    amount         DECIMAL(10,2) NOT NULL,
    issued_by      INT NOT NULL FOREIGN KEY REFERENCES users(user_id),
    issued_at      DATETIME DEFAULT GETDATE()
);
GO

-- ============================================================
-- TRIGGER: Auto-generate receipt number (KCCA-YYYY-NNNNN)
-- ============================================================
CREATE TRIGGER trg_generate_receipt_number
ON receipts
INSTEAD OF INSERT
AS
BEGIN
    DECLARE @year       NVARCHAR(4) = CAST(YEAR(GETDATE()) AS NVARCHAR(4));
    DECLARE @count      INT;
    SELECT @count = COUNT(*) + 1 FROM receipts;
    DECLARE @receipt_no NVARCHAR(20) = 'KCCA-' + @year + '-' + RIGHT('00000' + CAST(@count AS NVARCHAR), 5);

    INSERT INTO receipts (receipt_number, payment_id, seller_id, amount, issued_by, issued_at)
    SELECT @receipt_no, payment_id, seller_id, amount, issued_by, GETDATE()
    FROM inserted;
END;
GO

-- ============================================================
-- VIEWS
-- ============================================================
CREATE VIEW vw_daily_collections AS
SELECT
    p.payment_date,
    COUNT(p.payment_id)  AS total_payments,
    SUM(p.amount_paid)   AS total_collected,
    u.full_name          AS collected_by
FROM payments p
JOIN users u ON p.collected_by = u.user_id
GROUP BY p.payment_date, u.full_name;
GO

CREATE VIEW vw_seller_payment_status AS
SELECT
    s.seller_id,
    s.full_name    AS seller_name,
    s.stall_number,
    s.market_zone,
    s.dues_amount,
    CASE WHEN p.payment_id IS NOT NULL THEN 'Paid' ELSE 'Unpaid' END AS status_today,
    p.amount_paid,
    r.receipt_number
FROM sellers s
LEFT JOIN payments p ON s.seller_id = p.seller_id
    AND p.payment_date = CAST(GETDATE() AS DATE)
LEFT JOIN receipts r ON p.payment_id = r.payment_id;
GO

CREATE VIEW vw_receipt_details AS
SELECT
    r.receipt_number,
    r.issued_at,
    s.full_name    AS seller_name,
    s.stall_number,
    s.market_zone,
    p.amount_paid,
    p.payment_date,
    p.payment_status,
    u.full_name    AS issued_by
FROM receipts r
JOIN payments p ON r.payment_id = p.payment_id
JOIN sellers  s ON r.seller_id  = s.seller_id
JOIN users    u ON r.issued_by   = u.user_id;
GO

-- ============================================================
-- SEED DATA: Users
-- ============================================================
INSERT INTO users (full_name, username, password_hash, role, phone)
VALUES
    ('Justus Banyenzaki', 'admin',         'admin123', 'Admin',         '0758235980'),
    ('Dorcus Mukyala',    'taxcollector1', 'tax123',   'Tax Collector', '0705149116'),
    ('John Ssemanda',     'taxcollector2', 'tax12',    'Tax Collector', '0705149116');
GO

-- ============================================================
-- SEED DATA: Markets
-- ============================================================
INSERT INTO markets (market_name, location, created_by)
VALUES
    ('Nakasero Market', 'Nakasero, Kampala',           1),
    ('Owino Market',    'St. Balikuddembe, Kampala',   1),
    ('Kalerwe Market',  'Kalerwe, Kampala',             1),
    ('Nakawa Market',   'Nakawa, Kampala',              1);
GO

-- ============================================================
-- SEED DATA: Dues Rates
-- ============================================================
INSERT INTO dues_rates (category_name, daily_rate, description, created_by)
VALUES
    ('Vegetables & Matooke', 2000.00, 'Fresh produce, matooke, greens',    1),
    ('Fruits',               2500.00, 'All types of fruits',               1),
    ('Fish & Seafood',       3000.00, 'Fresh and dried fish',              1),
    ('Meat & Poultry',       3500.00, 'Beef, goat, chicken',               1),
    ('Cereals & Grains',     2000.00, 'Maize, rice, beans, millet',        1),
    ('Clothing & Textiles',  5000.00, 'Garments, fabrics, shoes',          1),
    ('Electronics',          8000.00, 'Phones, gadgets, accessories',      1),
    ('Household Items',      4000.00, 'Utensils, furniture, plastics',     1),
    ('Cosmetics & Saloon',   4500.00, 'Beauty products, hair products',    1),
    ('General Merchandise',  3000.00, 'Mixed goods',                       1);
GO

PRINT 'KCCA Market Dues Database setup completed successfully!';
GO
