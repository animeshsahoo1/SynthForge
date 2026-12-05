var e=`-- Retail orders (relational ETL) - schema version 1.0.0\r
-- Fictional schema for the UC08 SynthForge challenge. ANSI-style SQL DDL.\r
-- The same model is given in retail_orders.canonical.json.\r
-- Cross-table rules that SQL cannot express as a CHECK are listed as comments (R02).\r
\r
CREATE TABLE suppliers (\r
    supplier_id     VARCHAR(7)   NOT NULL,                -- pattern ^SUP-[0-9]{3}$\r
    supplier_name   VARCHAR(60)  NOT NULL,\r
    country_code    CHAR(2)      NOT NULL CHECK (country_code IN ('US','GB','IN','DE','FR','SG','AU')),\r
    website         VARCHAR(120),                         -- optional URL\r
    CONSTRAINT pk_suppliers PRIMARY KEY (supplier_id)\r
);\r
\r
CREATE TABLE products (\r
    sku              VARCHAR(8)    NOT NULL,              -- pattern ^[A-Z]{3}-[0-9]{4}$\r
    product_name     VARCHAR(60)   NOT NULL,\r
    category         VARCHAR(10)   NOT NULL CHECK (category IN ('HOME','GARDEN','TOOLS','KIDS','OUTDOOR')),\r
    unit_price       DECIMAL(6,2)  NOT NULL CHECK (unit_price BETWEEN 0.50 AND 999.99),\r
    supplier_id      VARCHAR(7),                          -- optional parent (REL1)\r
    is_discontinued  BOOLEAN       NOT NULL DEFAULT FALSE,\r
    CONSTRAINT pk_products PRIMARY KEY (sku),\r
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers (supplier_id)\r
);\r
\r
CREATE TABLE customers (\r
    customer_id   CHAR(36)      NOT NULL,                 -- UUID v4\r
    customer_no   INTEGER       NOT NULL CHECK (customer_no BETWEEN 100001 AND 999999),\r
    full_name     VARCHAR(80)   NOT NULL,                 -- pattern ^[A-Za-z][A-Za-z .'-]*$\r
    email         VARCHAR(120)  NOT NULL,\r
    country_code  CHAR(2)       NOT NULL CHECK (country_code IN ('US','GB','IN','DE','FR','SG','AU')),\r
    signup_date   DATE          NOT NULL CHECK (signup_date BETWEEN DATE '2024-01-01' AND DATE '2026-11-20'),\r
    is_active     BOOLEAN       NOT NULL DEFAULT TRUE,\r
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),\r
    CONSTRAINT uq_customers_no UNIQUE (customer_no),\r
    CONSTRAINT uq_customers_email UNIQUE (email)\r
);\r
\r
CREATE TABLE loyalty_accounts (\r
    account_id      VARCHAR(10)  NOT NULL,                -- pattern ^LOY-[0-9]{6}$\r
    customer_id     CHAR(36)     NOT NULL,\r
    tier            VARCHAR(8)   NOT NULL CHECK (tier IN ('BRONZE','SILVER','GOLD','PLATINUM')),\r
    points_balance  INTEGER      NOT NULL CHECK (points_balance BETWEEN 0 AND 250000),\r
    opened_on       DATE         NOT NULL CHECK (opened_on BETWEEN DATE '2024-01-01' AND DATE '2026-11-20'),\r
    CONSTRAINT pk_loyalty_accounts PRIMARY KEY (account_id),\r
    CONSTRAINT uq_loyalty_customer UNIQUE (customer_id),                       -- one-to-one (REL2)\r
    CONSTRAINT fk_loyalty_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)\r
);\r
\r
CREATE TABLE orders (\r
    order_id      CHAR(36)       NOT NULL,                -- UUID v4\r
    customer_id   CHAR(36)       NOT NULL,\r
    order_date    DATE           NOT NULL CHECK (order_date BETWEEN DATE '2026-01-01' AND DATE '2026-12-31'),\r
    status        VARCHAR(10)    NOT NULL CHECK (status IN ('NEW','PAID','SHIPPED','DELIVERED','CANCELLED')),\r
    shipped_date  DATE                    CHECK (shipped_date BETWEEN DATE '2026-01-01' AND DATE '2026-12-31'),\r
    currency      CHAR(3)        NOT NULL CHECK (currency IN ('USD','EUR','GBP')),\r
    total_amount  DECIMAL(7,2)   NOT NULL CHECK (total_amount BETWEEN 0 AND 99999.99),\r
    CONSTRAINT pk_orders PRIMARY KEY (order_id),\r
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id),\r
    -- R03: shipped_date required when status is SHIPPED or DELIVERED, empty otherwise\r
    CONSTRAINT r03_shipped_date_by_status CHECK (\r
        (status IN ('SHIPPED','DELIVERED') AND shipped_date IS NOT NULL)\r
        OR (status NOT IN ('SHIPPED','DELIVERED') AND shipped_date IS NULL)\r
    ),\r
    -- R04: shipped_date on or after order_date\r
    CONSTRAINT r04_shipped_after_order CHECK (shipped_date IS NULL OR shipped_date >= order_date)\r
    -- R02 (not expressible as CHECK): total_amount = SUM(order_items.line_total) for the order\r
);\r
\r
CREATE TABLE order_items (\r
    order_id    CHAR(36)      NOT NULL,\r
    line_no     INTEGER       NOT NULL CHECK (line_no BETWEEN 1 AND 50),\r
    sku         VARCHAR(8)    NOT NULL,\r
    quantity    INTEGER       NOT NULL CHECK (quantity BETWEEN 1 AND 20),\r
    unit_price  DECIMAL(6,2)  NOT NULL CHECK (unit_price BETWEEN 0.50 AND 999.99),\r
    line_total  DECIMAL(7,2)  NOT NULL CHECK (line_total BETWEEN 0 AND 19999.80),\r
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),\r
    CONSTRAINT fk_items_order FOREIGN KEY (order_id) REFERENCES orders (order_id),\r
    CONSTRAINT fk_items_product FOREIGN KEY (sku) REFERENCES products (sku),\r
    -- R01: line_total = quantity x unit_price\r
    CONSTRAINT r01_line_total CHECK (line_total = quantity * unit_price)\r
);\r
`;export{e as default};