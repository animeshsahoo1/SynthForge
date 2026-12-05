-- Community library loans (relational ETL demo) - schema version 1.0.0
-- Fictional schema written by team T38 for the SynthForge demo. ANSI-style SQL DDL.
-- The same model, with every rule, is given in library_loans.canonical.json.
-- Cross-table and conditional rules that SQL cannot express as a CHECK are listed as comments (R02, R03).

CREATE TABLE publishers (
    publisher_id    VARCHAR(7)   NOT NULL,                -- pattern ^PUB-[0-9]{3}$
    publisher_name  VARCHAR(60)  NOT NULL,
    country_code    CHAR(2)      NOT NULL CHECK (country_code IN ('US','GB','IN','DE','FR','CA','AU')),
    website         VARCHAR(120),                         -- optional URL
    CONSTRAINT pk_publishers PRIMARY KEY (publisher_id)
);

CREATE TABLE books (
    book_id         VARCHAR(8)    NOT NULL,               -- pattern ^BK-[0-9]{5}$
    title           VARCHAR(80)   NOT NULL,
    genre           VARCHAR(10)   NOT NULL CHECK (genre IN ('FICTION','HISTORY','SCIENCE','CHILDREN','BIOGRAPHY','TRAVEL')),
    daily_fee       DECIMAL(4,2)  NOT NULL CHECK (daily_fee BETWEEN 0.10 AND 5.00),
    published_year  INTEGER       NOT NULL CHECK (published_year BETWEEN 1950 AND 2026),
    publisher_id    VARCHAR(7),                           -- optional parent (REL1)
    is_reference    BOOLEAN       NOT NULL DEFAULT FALSE,
    CONSTRAINT pk_books PRIMARY KEY (book_id),
    CONSTRAINT fk_books_publisher FOREIGN KEY (publisher_id) REFERENCES publishers (publisher_id)
);

CREATE TABLE members (
    member_id   CHAR(36)      NOT NULL,                   -- UUID v4
    member_no   INTEGER       NOT NULL CHECK (member_no BETWEEN 500001 AND 999999),
    full_name   VARCHAR(80)   NOT NULL,                   -- pattern ^[A-Za-z][A-Za-z .'-]*$
    email       VARCHAR(120)  NOT NULL,
    joined_on   DATE          NOT NULL CHECK (joined_on BETWEEN DATE '2023-01-01' AND DATE '2026-11-30'),
    is_active   BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_members PRIMARY KEY (member_id),
    CONSTRAINT uq_members_no UNIQUE (member_no),
    CONSTRAINT uq_members_email UNIQUE (email)
);

CREATE TABLE library_cards (
    card_id    VARCHAR(10)  NOT NULL,                     -- pattern ^LC-[0-9]{7}$
    member_id  CHAR(36)     NOT NULL,
    tier       VARCHAR(7)   NOT NULL CHECK (tier IN ('BASIC','PLUS','PREMIUM')),
    max_loans  INTEGER      NOT NULL CHECK (max_loans BETWEEN 1 AND 20),
    issued_on  DATE         NOT NULL CHECK (issued_on BETWEEN DATE '2023-01-01' AND DATE '2026-11-30'),
    CONSTRAINT pk_library_cards PRIMARY KEY (card_id),
    CONSTRAINT uq_cards_member UNIQUE (member_id),                              -- one-to-one (REL2)
    CONSTRAINT fk_cards_member FOREIGN KEY (member_id) REFERENCES members (member_id)
);

CREATE TABLE loans (
    loan_id      CHAR(36)      NOT NULL,                  -- UUID v4
    member_id    CHAR(36)      NOT NULL,
    loaned_on    DATE          NOT NULL CHECK (loaned_on BETWEEN DATE '2026-01-01' AND DATE '2026-12-31'),
    due_on       DATE          NOT NULL CHECK (due_on BETWEEN DATE '2026-01-01' AND DATE '2027-02-28'),
    returned_on  DATE                   CHECK (returned_on BETWEEN DATE '2026-01-01' AND DATE '2027-02-28'),
    status       VARCHAR(8)    NOT NULL CHECK (status IN ('ACTIVE','RETURNED','OVERDUE','LOST')),
    fee_total    DECIMAL(7,2)  NOT NULL CHECK (fee_total BETWEEN 0 AND 9999.99),
    CONSTRAINT pk_loans PRIMARY KEY (loan_id),
    CONSTRAINT fk_loans_member FOREIGN KEY (member_id) REFERENCES members (member_id),
    -- R02 (not expressible as CHECK): fee_total = SUM(loan_items.line_fee) for the loan
    -- R03 (conditional): returned_on is required when status is RETURNED, empty otherwise
    -- R04: due_on on or after loaned_on
    CONSTRAINT r04_due_after_loan CHECK (due_on >= loaned_on),
    -- R05: returned_on on or after loaned_on
    CONSTRAINT r05_returned_after_loan CHECK (returned_on IS NULL OR returned_on >= loaned_on)
);

CREATE TABLE loan_items (
    loan_id         CHAR(36)      NOT NULL,
    line_no         INTEGER       NOT NULL CHECK (line_no BETWEEN 1 AND 10),
    book_id         VARCHAR(8)    NOT NULL,
    days            INTEGER       NOT NULL CHECK (days BETWEEN 1 AND 42),
    daily_fee       DECIMAL(4,2)  NOT NULL CHECK (daily_fee BETWEEN 0.10 AND 5.00),
    line_fee        DECIMAL(6,2)  NOT NULL CHECK (line_fee BETWEEN 0 AND 210.00),
    item_condition  VARCHAR(7)    NOT NULL CHECK (item_condition IN ('GOOD','WORN','DAMAGED')),
    CONSTRAINT pk_loan_items PRIMARY KEY (loan_id, line_no),
    CONSTRAINT fk_items_loan FOREIGN KEY (loan_id) REFERENCES loans (loan_id),
    CONSTRAINT fk_items_book FOREIGN KEY (book_id) REFERENCES books (book_id),
    -- R01: line_fee = days x daily_fee
    CONSTRAINT r01_line_fee CHECK (line_fee = days * daily_fee)
);
