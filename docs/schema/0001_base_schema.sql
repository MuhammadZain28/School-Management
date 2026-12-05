
-- =========================================================
-- SCHOOL MANAGEMENT SYSTEM
-- PostgreSQL Database Schema
-- =========================================================

-- =========================================================
-- 1. ACADEMIC YEARS
-- =========================================================

CREATE TABLE academic_years (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    year_name VARCHAR(20) NOT NULL UNIQUE,

    start_date DATE NOT NULL,
    end_date DATE NOT NULL,

    is_current BOOLEAN NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_academic_year_dates
        CHECK (end_date > start_date)
);

-- Only one current academic year
CREATE UNIQUE INDEX uq_current_academic_year
ON academic_years (is_current)
WHERE is_current = TRUE;


-- =========================================================
-- 2. CLASSES
-- =========================================================

CREATE TABLE classes (
    id SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    class_name VARCHAR(30) NOT NULL UNIQUE,

    sort_order SMALLINT NOT NULL UNIQUE,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT chk_class_sort_order
        CHECK (sort_order BETWEEN 1 AND 10)
);


-- Initial classes: 1 to 10

INSERT INTO classes (class_name, sort_order)
VALUES
    ('Class 1', 1),
    ('Class 2', 2),
    ('Class 3', 3),
    ('Class 4', 4),
    ('Class 5', 5),
    ('Class 6', 6),
    ('Class 7', 7),
    ('Class 8', 8),
    ('Class 9', 9),
    ('Class 10', 10);


-- =========================================================
-- 3. STUDENTS
-- =========================================================

CREATE TABLE students (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    admission_no VARCHAR(50) NOT NULL UNIQUE,

    full_name VARCHAR(150) NOT NULL,

    father_name VARCHAR(150) NOT NULL,

    contact_number VARCHAR(30),

    address TEXT,

    date_of_birth DATE,

    gender VARCHAR(20),

    admission_date DATE NOT NULL,

    status VARCHAR(20) NOT NULL DEFAULT 'active',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_student_gender
        CHECK (
            gender IS NULL OR
            gender IN ('male', 'female', 'other')
        ),

    CONSTRAINT chk_student_status
        CHECK (
            status IN ('active', 'left', 'graduated')
        )
);


-- =========================================================
-- 4. STUDENT ENROLLMENTS
-- =========================================================

CREATE TABLE student_enrollments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    student_id BIGINT NOT NULL,

    class_id SMALLINT NOT NULL,

    academic_year_id BIGINT NOT NULL,

    monthly_fee NUMERIC(12,2) NOT NULL DEFAULT 0,

    admission_fee NUMERIC(12,2) NOT NULL DEFAULT 0,

    enrollment_date DATE NOT NULL,

    status VARCHAR(20) NOT NULL DEFAULT 'active',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_enrollment_student
        FOREIGN KEY (student_id)
        REFERENCES students(id),

    CONSTRAINT fk_enrollment_class
        FOREIGN KEY (class_id)
        REFERENCES classes(id),

    CONSTRAINT fk_enrollment_academic_year
        FOREIGN KEY (academic_year_id)
        REFERENCES academic_years(id),

    CONSTRAINT uq_student_academic_year
        UNIQUE (student_id, academic_year_id),

    CONSTRAINT uq_enrollment_student
        UNIQUE (id, student_id),

    CONSTRAINT chk_monthly_fee
        CHECK (monthly_fee >= 0),

    CONSTRAINT chk_admission_fee
        CHECK (admission_fee >= 0),

    CONSTRAINT chk_enrollment_status
        CHECK (
            status IN ('active', 'promoted', 'left', 'completed')
        )
);


-- =========================================================
-- 5. FEE TYPES
-- =========================================================

CREATE TABLE fee_types (
    id SMALLINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    name VARCHAR(100) NOT NULL UNIQUE,

    frequency VARCHAR(20) NOT NULL DEFAULT 'ad_hoc',

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_fee_frequency
        CHECK (
            frequency IN (
                'once',
                'monthly',
                'yearly',
                'ad_hoc'
            )
        )
);


-- Initial fee types

INSERT INTO fee_types (name, frequency)
VALUES
    ('Admission Fee', 'once'),
    ('Monthly Fee', 'monthly'),
    ('Paper Money', 'ad_hoc'),
    ('Other Charges', 'ad_hoc'),
    ('Book Charges', 'ad_hoc');


-- =========================================================
-- 6. BOOKS
-- =========================================================

CREATE TABLE books (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    class_id SMALLINT NOT NULL,

    book_name VARCHAR(150) NOT NULL,

    individual_price NUMERIC(12,2) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_book_class
        FOREIGN KEY (class_id)
        REFERENCES classes(id),

    CONSTRAINT chk_book_price
        CHECK (individual_price >= 0),

    CONSTRAINT uq_book_class_name
        UNIQUE (class_id, book_name),

    CONSTRAINT uq_book_class
        UNIQUE (id, class_id)
);


-- =========================================================
-- 7. BOOK PACKAGES
-- =========================================================

CREATE TABLE book_packages (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    class_id SMALLINT NOT NULL,

    academic_year_id BIGINT NOT NULL,

    package_name VARCHAR(150) NOT NULL,

    package_price NUMERIC(12,2) NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_package_class
        FOREIGN KEY (class_id)
        REFERENCES classes(id),

    CONSTRAINT fk_package_academic_year
        FOREIGN KEY (academic_year_id)
        REFERENCES academic_years(id),

    CONSTRAINT chk_package_price
        CHECK (package_price >= 0),

    CONSTRAINT uq_package_class_year
        UNIQUE (class_id, academic_year_id, package_name),

    CONSTRAINT uq_package_class
        UNIQUE (id, class_id)
);


-- =========================================================
-- 8. BOOK PACKAGE ITEMS
-- =========================================================

CREATE TABLE book_package_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    package_id BIGINT NOT NULL,

    book_id BIGINT NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_package_item_package
        FOREIGN KEY (package_id)
        REFERENCES book_packages(id),

    CONSTRAINT fk_package_item_book
        FOREIGN KEY (book_id)
        REFERENCES books(id),

    CONSTRAINT uq_package_book
        UNIQUE (package_id, book_id)
);


-- =========================================================
-- 9. FEE INVOICES
-- =========================================================

CREATE TABLE fee_invoices (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    invoice_no VARCHAR(50) NOT NULL UNIQUE,

    student_id BIGINT NOT NULL,

    enrollment_id BIGINT NOT NULL,

    invoice_date DATE NOT NULL DEFAULT CURRENT_DATE,

    due_date DATE,

    billing_month SMALLINT,

    billing_year SMALLINT,

    status VARCHAR(20) NOT NULL DEFAULT 'draft',

    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_invoice_enrollment
        FOREIGN KEY (enrollment_id, student_id)
        REFERENCES student_enrollments(id, student_id),

    CONSTRAINT chk_invoice_billing_month
        CHECK (
            billing_month IS NULL OR
            billing_month BETWEEN 1 AND 12
        ),

    CONSTRAINT chk_invoice_billing_year
        CHECK (
            billing_year IS NULL OR
            billing_year BETWEEN 2000 AND 2200
        ),

    CONSTRAINT chk_invoice_due_date
        CHECK (
            due_date IS NULL OR
            due_date >= invoice_date
        ),

    CONSTRAINT chk_invoice_status
        CHECK (
            status IN ('draft', 'issued', 'paid', 'cancelled')
        )
);


-- Only one monthly invoice per student per enrollment/month
CREATE UNIQUE INDEX uq_monthly_student_invoice
ON fee_invoices (
    enrollment_id,
    billing_year,
    billing_month
)
WHERE billing_month IS NOT NULL
  AND status <> 'cancelled';


-- =========================================================
-- 10. FEE INVOICE ITEMS
-- =========================================================

CREATE TABLE fee_invoice_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    invoice_id BIGINT NOT NULL,

    fee_type_id SMALLINT NOT NULL,

    description VARCHAR(255) NOT NULL,

    quantity INTEGER NOT NULL DEFAULT 1,

    unit_price NUMERIC(12,2) NOT NULL,

    amount NUMERIC(14,2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,

    book_id BIGINT,

    package_id BIGINT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_invoice_item_invoice
        FOREIGN KEY (invoice_id)
        REFERENCES fee_invoices(id),

    CONSTRAINT fk_invoice_item_fee_type
        FOREIGN KEY (fee_type_id)
        REFERENCES fee_types(id),

    CONSTRAINT fk_invoice_item_book
        FOREIGN KEY (book_id)
        REFERENCES books(id),

    CONSTRAINT fk_invoice_item_package
        FOREIGN KEY (package_id)
        REFERENCES book_packages(id),

    CONSTRAINT chk_invoice_item_quantity
        CHECK (quantity > 0),

    CONSTRAINT chk_invoice_item_price
        CHECK (unit_price >= 0),

    CONSTRAINT chk_invoice_item_book_package
        CHECK (
            NOT (
                book_id IS NOT NULL
                AND package_id IS NOT NULL
            )
        )
);


-- =========================================================
-- 11. PAYMENTS
-- =========================================================

CREATE TABLE payments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    invoice_id BIGINT NOT NULL UNIQUE,

    receipt_no VARCHAR(50) NOT NULL UNIQUE,

    amount_paid NUMERIC(14,2) NOT NULL,

    payment_method VARCHAR(30) NOT NULL DEFAULT 'cash',

    payment_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    notes TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_payment_invoice
        FOREIGN KEY (invoice_id)
        REFERENCES fee_invoices(id),

    CONSTRAINT chk_payment_amount
        CHECK (amount_paid > 0),

    CONSTRAINT chk_payment_method
        CHECK (
            payment_method IN (
                'cash',
                'bank_transfer',
                'card',
                'other'
            )
        )
);


-- =========================================================
-- 12. TEACHERS
-- =========================================================

CREATE TABLE teachers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    full_name VARCHAR(150) NOT NULL,

    phone VARCHAR(30),

    email VARCHAR(150),

    address TEXT,

    salary NUMERIC(12,2) NOT NULL DEFAULT 0,

    joining_date DATE,

    status VARCHAR(20) NOT NULL DEFAULT 'active',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_teacher_salary
        CHECK (salary >= 0),

    CONSTRAINT chk_teacher_status
        CHECK (
            status IN ('active', 'inactive', 'resigned')
        )
);


-- =========================================================
-- 13. STUDENT ATTENDANCE
-- =========================================================

CREATE TABLE student_attendance (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    enrollment_id BIGINT NOT NULL,

    attendance_date DATE NOT NULL,

    status VARCHAR(20) NOT NULL,

    remarks TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_attendance_enrollment
        FOREIGN KEY (enrollment_id)
        REFERENCES student_enrollments(id),

    CONSTRAINT uq_student_attendance
        UNIQUE (enrollment_id, attendance_date),

    CONSTRAINT chk_student_attendance_status
        CHECK (
            status IN ('present', 'absent', 'late', 'leave')
        )
);


-- =========================================================
-- 14. TEACHER ATTENDANCE
-- =========================================================

CREATE TABLE teacher_attendance (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    teacher_id BIGINT NOT NULL,

    attendance_date DATE NOT NULL,

    status VARCHAR(20) NOT NULL,

    remarks TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_teacher_attendance_teacher
        FOREIGN KEY (teacher_id)
        REFERENCES teachers(id),

    CONSTRAINT uq_teacher_attendance
        UNIQUE (teacher_id, attendance_date),

    CONSTRAINT chk_teacher_attendance_status
        CHECK (
            status IN ('present', 'absent', 'late', 'leave')
        )
);


-- =========================================================
-- INDEXES
-- =========================================================

CREATE INDEX idx_students_name
ON students(full_name);

CREATE INDEX idx_students_status
ON students(status);

CREATE INDEX idx_enrollments_class_year
ON student_enrollments(class_id, academic_year_id);

CREATE INDEX idx_enrollments_student
ON student_enrollments(student_id);

CREATE INDEX idx_books_class
ON books(class_id);

CREATE INDEX idx_packages_class_year
ON book_packages(class_id, academic_year_id);

CREATE INDEX idx_invoices_student
ON fee_invoices(student_id);

CREATE INDEX idx_invoices_enrollment
ON fee_invoices(enrollment_id);

CREATE INDEX idx_invoices_date
ON fee_invoices(invoice_date);

CREATE INDEX idx_invoices_status
ON fee_invoices(status);

CREATE INDEX idx_invoice_items_invoice
ON fee_invoice_items(invoice_id);

CREATE INDEX idx_payments_date
ON payments(payment_date);

CREATE INDEX idx_attendance_date
ON student_attendance(attendance_date);

CREATE INDEX idx_attendance_enrollment_date
ON student_attendance(enrollment_id, attendance_date);

CREATE INDEX idx_teacher_attendance_date
ON teacher_attendance(attendance_date);

CREATE INDEX idx_teacher_attendance_teacher_date
ON teacher_attendance(teacher_id, attendance_date);


-- =========================================================
-- END OF BASE SCHEMA
-- =========================================================
