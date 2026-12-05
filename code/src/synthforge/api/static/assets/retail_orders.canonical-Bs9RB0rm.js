var e=`{\r
  "canonical_version": "1.0",\r
  "schema_id": "retail_orders",\r
  "schema_version": "1.0.0",\r
  "title": "Retail orders (relational ETL)",\r
  "description": "Fictional retail order system with six related tables. Used for relational ETL and database testing.",\r
  "entities": [\r
    {\r
      "name": "suppliers",\r
      "description": "Fictional suppliers of products.",\r
      "primary_key": ["supplier_id"],\r
      "fields": [\r
        {"name": "supplier_id", "type": "string", "required": true, "pattern": "^SUP-[0-9]{3}$", "description": "Supplier key, e.g. SUP-001."},\r
        {"name": "supplier_name", "type": "string", "required": true, "min_length": 1, "max_length": 60, "semantic_type": "company.name", "description": "Fictional company name."},\r
        {"name": "country_code", "type": "category", "required": true, "enum": ["US", "GB", "IN", "DE", "FR", "SG", "AU"], "description": "ISO 3166-1 alpha-2 country code."},\r
        {"name": "website", "type": "url", "required": false, "max_length": 120, "description": "Fictional website on a reserved domain (example.com / .test)."}\r
      ]\r
    },\r
    {\r
      "name": "products",\r
      "description": "Products for sale. A product may have no supplier (optional parent).",\r
      "primary_key": ["sku"],\r
      "fields": [\r
        {"name": "sku", "type": "string", "required": true, "pattern": "^[A-Z]{3}-[0-9]{4}$", "description": "Stock keeping unit, e.g. KTL-4821."},\r
        {"name": "product_name", "type": "string", "required": true, "min_length": 1, "max_length": 60, "semantic_type": "product.name", "description": "Display name."},\r
        {"name": "category", "type": "category", "required": true, "enum": ["HOME", "GARDEN", "TOOLS", "KIDS", "OUTDOOR"], "description": "Product category."},\r
        {"name": "unit_price", "type": "decimal", "required": true, "min": 0.5, "max": 999.99, "scale": 2, "description": "List price in the order currency."},\r
        {"name": "supplier_id", "type": "string", "required": false, "pattern": "^SUP-[0-9]{3}$", "description": "Optional link to suppliers."},\r
        {"name": "is_discontinued", "type": "boolean", "required": true, "default": false, "description": "True when no longer sold."}\r
      ]\r
    },\r
    {\r
      "name": "customers",\r
      "description": "Fictional customers.",\r
      "primary_key": ["customer_id"],\r
      "fields": [\r
        {"name": "customer_id", "type": "uuid", "required": true, "description": "Surrogate key (UUID v4)."},\r
        {"name": "customer_no", "type": "integer", "required": true, "unique": true, "min": 100001, "max": 999999, "description": "Human-facing customer number, generated sequentially."},\r
        {"name": "full_name", "type": "string", "required": true, "min_length": 1, "max_length": 80, "pattern": "^[A-Za-z][A-Za-z .'-]*$", "semantic_type": "person.full_name", "description": "Fictional person name. Letters, spaces, apostrophes, dots and hyphens only."},\r
        {"name": "email", "type": "email", "required": true, "unique": true, "max_length": 120, "semantic_type": "person.email", "description": "Fictional address on a reserved domain (example.test)."},\r
        {"name": "country_code", "type": "category", "required": true, "enum": ["US", "GB", "IN", "DE", "FR", "SG", "AU"], "description": "ISO 3166-1 alpha-2 country code."},\r
        {"name": "signup_date", "type": "date", "required": true, "min": "2024-01-01", "max": "2026-11-20", "description": "Date the customer registered."},\r
        {"name": "is_active", "type": "boolean", "required": true, "default": true, "description": "False when the account is closed."}\r
      ]\r
    },\r
    {\r
      "name": "loyalty_accounts",\r
      "description": "Optional loyalty account. At most one per customer (one-to-one).",\r
      "primary_key": ["account_id"],\r
      "fields": [\r
        {"name": "account_id", "type": "string", "required": true, "pattern": "^LOY-[0-9]{6}$", "description": "Loyalty account key."},\r
        {"name": "customer_id", "type": "uuid", "required": true, "unique": true, "description": "Owning customer. Unique, so one account per customer."},\r
        {"name": "tier", "type": "category", "required": true, "enum": ["BRONZE", "SILVER", "GOLD", "PLATINUM"], "description": "Loyalty tier."},\r
        {"name": "points_balance", "type": "integer", "required": true, "min": 0, "max": 250000, "description": "Current points."},\r
        {"name": "opened_on", "type": "date", "required": true, "min": "2024-01-01", "max": "2026-11-20", "description": "Date the account was opened."}\r
      ]\r
    },\r
    {\r
      "name": "orders",\r
      "description": "Customer orders.",\r
      "primary_key": ["order_id"],\r
      "fields": [\r
        {"name": "order_id", "type": "uuid", "required": true, "description": "Order key (UUID v4)."},\r
        {"name": "customer_id", "type": "uuid", "required": true, "description": "Ordering customer."},\r
        {"name": "order_date", "type": "date", "required": true, "min": "2026-01-01", "max": "2026-12-31", "description": "Date the order was placed."},\r
        {"name": "status", "type": "category", "required": true, "enum": ["NEW", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"], "description": "Order status."},\r
        {"name": "shipped_date", "type": "date", "required": false, "min": "2026-01-01", "max": "2026-12-31", "description": "Set only when status is SHIPPED or DELIVERED (rule R03)."},\r
        {"name": "currency", "type": "category", "required": true, "enum": ["USD", "EUR", "GBP"], "description": "ISO 4217 currency."},\r
        {"name": "total_amount", "type": "decimal", "required": true, "min": 0, "max": 99999.99, "scale": 2, "description": "Sum of the order's line totals (rule R02)."}\r
      ]\r
    },\r
    {\r
      "name": "order_items",\r
      "description": "Order lines. Composite key (order_id, line_no).",\r
      "primary_key": ["order_id", "line_no"],\r
      "fields": [\r
        {"name": "order_id", "type": "uuid", "required": true, "description": "Parent order."},\r
        {"name": "line_no", "type": "integer", "required": true, "min": 1, "max": 50, "description": "Line number within the order, starting at 1."},\r
        {"name": "sku", "type": "string", "required": true, "pattern": "^[A-Z]{3}-[0-9]{4}$", "description": "Product ordered."},\r
        {"name": "quantity", "type": "integer", "required": true, "min": 1, "max": 20, "description": "Units ordered."},\r
        {"name": "unit_price", "type": "decimal", "required": true, "min": 0.5, "max": 999.99, "scale": 2, "description": "Price per unit, copied from the product at order time."},\r
        {"name": "line_total", "type": "decimal", "required": true, "min": 0, "max": 19999.8, "scale": 2, "description": "quantity x unit_price (rule R01)."}\r
      ]\r
    }\r
  ],\r
  "relationships": [\r
    {"relationship_id": "REL1", "parent": "suppliers", "parent_key": ["supplier_id"], "child": "products", "child_key": ["supplier_id"], "cardinality": "one_to_many", "optional_parent": true, "description": "A product may have no supplier."},\r
    {"relationship_id": "REL2", "parent": "customers", "parent_key": ["customer_id"], "child": "loyalty_accounts", "child_key": ["customer_id"], "cardinality": "one_to_one", "optional_parent": false, "description": "A customer has zero or one loyalty account; every account has a customer."},\r
    {"relationship_id": "REL3", "parent": "customers", "parent_key": ["customer_id"], "child": "orders", "child_key": ["customer_id"], "cardinality": "one_to_many", "optional_parent": false, "description": "Every order belongs to a customer."},\r
    {"relationship_id": "REL4", "parent": "orders", "parent_key": ["order_id"], "child": "order_items", "child_key": ["order_id"], "cardinality": "one_to_many", "optional_parent": false, "description": "Every order line belongs to an order."},\r
    {"relationship_id": "REL5", "parent": "products", "parent_key": ["sku"], "child": "order_items", "child_key": ["sku"], "cardinality": "one_to_many", "optional_parent": false, "description": "Every order line references a product."}\r
  ],\r
  "rules": [\r
    {"rule_id": "R01", "entity": "order_items", "type": "derived_product", "target": "line_total", "operands": ["quantity", "unit_price"], "description": "line_total equals quantity x unit_price."},\r
    {"rule_id": "R02", "entity": "orders", "type": "derived_sum", "target": "total_amount", "relationship": "REL4", "child_field": "line_total", "description": "total_amount equals the sum of the order's line_total values."},\r
    {"rule_id": "R03", "entity": "orders", "type": "conditional_required", "field": "shipped_date", "when": {"field": "status", "in": ["SHIPPED", "DELIVERED"]}, "otherwise": "must_be_empty", "description": "shipped_date is required when status is SHIPPED or DELIVERED, and empty otherwise."},\r
    {"rule_id": "R04", "entity": "orders", "type": "compare", "left": "shipped_date", "operator": ">=", "right": "order_date", "description": "shipped_date is on or after order_date."}\r
  ]\r
}\r
`;export{e as default};