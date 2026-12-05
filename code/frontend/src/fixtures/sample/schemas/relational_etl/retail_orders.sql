-- Retail orders (relational ETL) - schema version 1.0.0
-- Fictional schema for the UC08 SynthForge challenge. ANSI-style SQL DDL.
-- The same model is given in retail_orders.canonical.json.
-- Cross-table rules that SQL cannot express as a CHECK are listed as comments (R02).

CREATE TABLE suppliers (
    supplier_id     VARCHAR(7)   NOT NULL,                -- pattern ^SUP-[0-9]{3}$
    supplier_name   VARCHAR(60)  NOT NULL,
    country_code    CHAR(2)      NOT NULL CHECK (country_code IN ('US','GB','IN','DE','FR','SG','AU')),
    website         VARCHAR(120),                         -- optional URL
    CONSTRAINT pk_suppliers PRIMARY KEY (supplier_id)
);

CREATE TABLE products (
    sku              VARCHAR(8)    NOT NULL,              -- pattern ^[A-Z]{3}-[0-9]{4}$
    product_name     VARCHAR(60)   NOT NULL,
    category         VARCHAR(10)   NOT NULL CHECK (category IN ('HOME','GARDEN','TOOLS','KIDS','OUTDOOR')),
    unit_price       DECIMAL(6,2)  NOT NULL CHECK (unit_price BETWEEN 0.50 AND 999.99),
    supplier_id      VARCHAR(7),                          -- optional parent (REL1)
    is_discontinued  BOOLEAN       NOT NULL DEFAULT FALSE,
    CONSTRAINT pk_products PRIMARY KEY (sku),
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id)
);

CREATE TABLE customers (
    customer_id   CHAR(36)      NOT NULL,                 -- UUID v4
    customer_no   INTEGER       NOT NULL CHECK (customer_no BETWEEN 100001 AND 999999),
    full_name     VARCHAR(80)   NOT NULL,                 -- pattern ^[A-Za-z][A-Za-z .'-]*$
    email         VARCHAR(120)  NOT NULL,
    country_code  CHAR(2)       NOT NULL CHECK (country_code IN ('US','GB','IN','DE','FR','SG','AU')),
    signup_date   DATE          NOT NULL CHECK (signup_date BETWEEN DATE '2024-01-01' AND DATE '2026-11-20'),
    is_active     BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_no UNIQUE (customer_no),
    CONSTRAINT uq_customers_email UNIQUE (email)
);

CREATE TABLE loyalty_accounts (
    account_id      VARCHAR(10)  NOT NULL,                -- pattern ^LOY-[0-9]{6}$
    customer_id     CHAR(36)     NOT NULL,
    tier            VARCHAR(8)   NOT NULL CHECK (tier IN ('BRONZE','SILVER','GOLD','PLATINUM')),
    points_balance  INTEGER      NOT NULL CHECK (points_balance BETWEEN 0 AND 250000),
    opened_on       DATE         NOT NULL CHECK (opened_on BETWEEN DATE '2024-01-01' AND DATE '2026-11-20'),
    CONSTRAINT pk_loyalty_accounts PRIMARY KEY (account_id),
    CONSTRAINT uq_loyalty_customer UNIQUE (customer_id),                       -- one-to-one (REL2)
    CONSTRAINT fk_loyalty_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE orders (
    order_id      CHAR(36)       NOT NULL,                -- UUID v4
    customer_id   CHAR(36)       NOT NULL,
    order_date    DATE           NOT NULL CHECK (order_date BETWEEN DATE '2026-01-01' AND DATE '2026-12-31'),
    status        VARCHAR(10)    NOT NULL CHECK (status IN ('NEW','PAID','SHIPPED','DELIVERED','CANCELLED')),
    shipped_date  DATE                    CHECK (shipped_date BETWEEN DATE '2026-01-01' AND DATE '2026-12-31'),
    currency      CHAR(3)        NOT NULL CHECK (currency IN ('USD','EUR','GBP')),
    total_amount  DECIMAL(7,2)   NOT NULL CHECK (total_amount BETWEEN 0 AND 99999.99),
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
    -- R03: shipped_date required when status is SHIPPED or DELIVERED, empty otherwise
    CONSTRAINT r03_shipped_date_by_status CHECK (
        (status IN ('SHIPPED','DELIVERED') AND shipped_date IS NOT NULL)
        OR (status NOT IN ('SHIPPED','DELIVERED') AND shipped_date IS NULL)
    ),
    -- R04: shipped_date on or after order_date
    CONSTRAINT r04_shipped_after_order CHECK (shipped_date IS NULL OR shipped_date >= order_date)
    -- R02 (not expressible as CHECK): total_amount = SUM(order_items.line_total) for the order
);

CREATE TABLE order_items (
    order_id    CHAR(36)      NOT NULL,
    line_no     INTEGER       NOT NULL CHECK (line_no BETWEEN 1 AND 50),
    sku         VARCHAR(8)    NOT NULL,
    quantity    INTEGER       NOT NULL CHECK (quantity BETWEEN 1 AND 20),
    unit_price  DECIMAL(6,2)  NOT NULL CHECK (unit_price BETWEEN 0.50 AND 999.99),
    line_total  DECIMAL(7,2)  NOT NULL CHECK (line_total BETWEEN 0 AND 19999.80),
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_items_order FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT fk_items_product FOREIGN KEY (sku) REFERENCES products (sku),
    -- R01: line_total = quantity x unit_price
    CONSTRAINT r01_line_total CHECK (line_total = quantity * unit_price)
);
