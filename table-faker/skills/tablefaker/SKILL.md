---
name: tablefaker
description: Generate Tablefaker YAML (version 1) for synthetic tables, foreign keys, seeds, and CSV/Parquet/SQL/JSON/Excel/Delta exports. Use when the user asks for fake or synthetic table data, Tablefaker configs, or YAML schemas for this repo.
---

# Skill: Tablefaker YAML Generator

Generate YAML that matches this repository's Tablefaker runtime. Output must be concrete and executable (`version: 1`). Do not invent schema keys.

Use this skill when the user asks to generate a dataset YAML, parent/child tables, FKs, seeded fake data, or exports to pandas/CSV/Parquet/SQL/JSON/Excel/Delta Lake.

## Config keys
```yaml
version: 1
config:
  locale: en_US
  seed: 42
  infer_entity_attrs_by_name: true
  python_import:
    - dateutil
    - faker_education
  community_providers:
    - faker_education(SchoolProvider)
```

- `config.seed` makes repeated runs deterministic (Python `random`, NumPy, and Faker).
- `config.infer_entity_attrs_by_name: true` enables `data: auto` (see naming rule below).
- `python_import` imports modules available in `data` expressions.
- `community_providers` uses `module(ClassName)`, not `module.ClassName`.

## Table-level fields
```yaml
tables:
  - table_name: person
    row_count: 100
    start_row_id: 10
    export_file_count: 3
    export_file_row_count: 50
    export_file_name: person_export
```

- `row_count` is optional; **defaults to 10** if omitted.
- `start_row_id` sets the starting `row_id`. It **defaults to 1**.
- If `export_file_count > 1`, it **overrides** `export_file_row_count` (`ceil(row_count / export_file_count)`).
- Otherwise `export_file_row_count` splits output into files of that many rows.
- `export_file_name` is the output filename stem without the extension.

## Column-level fields
```yaml
columns:
  - column_name: id
    data: row_id
    is_primary_key: true
  - column_name: age
    data: fake.random_int(18, 90)
    type: int32
    null_percentage: 0.1
    parquet_type: int32
```

- Each column requires `column_name` and `data`.
- `data` may be a Faker call, random expression, literal, `row_id`, `None`, a column reference, `auto`, or a multiline Python block.
- Mark the parent key with `is_primary_key: true`. The second argument of `foreign_key` must be that column. A non-primary-key parent column raises at generation time.
- Use one primary key per table. Composite keys are not stored as a pair, and `copy_from_fk` cannot look up a parent by two columns.
- `null_percentage` is forbidden on primary-key columns. Write it as `0.0`–`1.0`. The runtime also accepts `0`–`100` and strings such as `"10%"`.
- `type` controls pandas dtype casting.
- `parquet_type` sets the Arrow/Parquet schema on parquet export only; ignored for other formats.
- `description` is accepted.

Do not invent keys such as `unique`, `index`, `references`, or SQL types as `data`.

## Data-expression rules
Evaluation context:

- `fake`, `random`, `datetime`, `date`, `timedelta`, `time`, `timezone`, `tzinfo`, `UTC`, `MINYEAR`, `MAXYEAR`, `math`, `string`, `row_id`
- `foreign_key(parent_table, parent_pk_column, distribution="uniform", param=None, parent_attr=None, weights=None, is_unique=False)` — `parent_pk_column` must have `is_primary_key: true`
- `copy_from_fk(parent_table, foreign_key_column, parent_attr)` — `foreign_key_column` is the **child** FK column; its value must equal a parent primary-key value

```yaml
- column_name: full_name
  data: first_name + " " + last_name
- column_name: height
  data: r"170 cm"
- column_name: weight
  data: 150
- column_name: today
  data: datetime.today().strftime('%Y-%m-%d')
- column_name: discount_eligibility
  data: |
    if age < 25 or age > 60:
      return True
    else:
      return False
```

- Hardcoded strings use `r"..."`; numbers are bare literals.
- Multiline `data: |` blocks **must `return`** a value.

## Relationships

Parent tables must appear **before** child tables. Two-phase evaluation changes **when** expressions run, not table order and not output column order. Phase A runs primary keys, `foreign_key` calls, and expressions that do not name other columns. Phase B runs expressions that reference other columns, including `copy_from_fk`.

### Parent/child FK and copy-from-parent
```yaml
tables:
  - table_name: customers
    row_count: 10
    columns:
      - column_name: customer_id
        data: row_id
        is_primary_key: true
      - column_name: email
        data: fake.email()

  - table_name: orders
    row_count: 50
    columns:
      - column_name: order_id
        data: row_id
        is_primary_key: true
      - column_name: customer_id
        data: foreign_key("customers", "customer_id")
      - column_name: customer_email
        data: copy_from_fk("customers", "customer_id", "email")
```

- Use `copy_from_fk` to copy another attribute from the same parent row. `foreign_key("customers", "email")` fails unless `email` itself is `is_primary_key: true`.

### Distribution-aware foreign keys
`distribution` is `uniform` (default), `zipf`, or `weighted_parent`. Omitted `zipf` `param` defaults to `1.2`. `weighted_parent` requires both `parent_attr` and `weights`.

```yaml
- column_name: customer_id
  data: foreign_key("customers", "customer_id", distribution="zipf", param=1.1)
- column_name: customer_id
  data: foreign_key(
    "customers",
    "customer_id",
    distribution="weighted_parent",
    parent_attr="rating",
    weights={"5": 3, "4": 2, "3": 1}
  )
```

### Unique foreign key (one-to-one)
```yaml
- table_name: managers
  row_count: 20
  columns:
    - column_name: manager_id
      data: row_id
      is_primary_key: true
    - column_name: dept_id
      data: foreign_key("departments", "dept_id", is_unique=True)
```

- `is_unique=True` uses each parent key at most once in that child table.
- Child `row_count` cannot exceed parent `row_count` or generation raises.

### Auto attribute inference
Requires `config.infer_entity_attrs_by_name: true`.

Naming: child column `<prefix>_<attr>` plus sibling `<prefix>_id` that is a `foreign_key(...)` rewrites `data: auto` to `copy_from_fk("<parent>","<prefix>_id","<attr>")`. Example: `customer_email` + `customer_id` → parent column `email`.

Unresolved `auto` raises. Do not use `data: auto` without inference and that naming pattern.

```yaml
config:
  infer_entity_attrs_by_name: true

tables:
  - table_name: customers
    row_count: 10
    columns:
      - column_name: customer_id
        data: row_id
        is_primary_key: true
      - column_name: email
        data: fake.email()
  - table_name: orders
    row_count: 50
    columns:
      - column_name: customer_id
        data: foreign_key("customers", "customer_id")
      - column_name: customer_email
        data: auto
```

## Export
Formats: pandas DataFrame, SQL insert script, CSV, Parquet, JSON, Excel, Delta Lake.

```python
import tablefaker
tablefaker.to_pandas("schema.yaml")
tablefaker.to_csv("schema.yaml", "./out")
tablefaker.to_parquet("schema.yaml", "./out")
```

```bash
tablefaker --config schema.yaml
tablefaker --config schema.yaml --file_type parquet --target ./out
```

Parquet: `parquet_type` is applied at export; `type` still sets pandas dtype. Common values: `int8`/`int16`/`int32`/`int64`, `uint8`–`uint64`, `float16`/`float32`/`float64`/`double`, `string`/`utf8`/`large_string`, `binary`/`large_binary`, `bool`/`boolean`, `date32`/`date64`, `timestamp[s|ms|us|ns]`, `time32[s|ms]`, `time64[us|ns]`, `decimal128(precision, scale)`.

## Pitfalls
- Parent tables before child tables; do not FK a table defined later.
- `foreign_key` targets a single `is_primary_key` column. Do not mark two columns as primary keys and expect one FK to identify the row.
- PK columns cannot have `null_percentage`.
- Prefer short `data` expressions; use `|` only when a `return` block is needed.
- Set `config.seed` for reproducibility. `fake.unique.*` works with a fixed seed.
- Phase B can use values computed in phase A even when the YAML column order is not topological.

## Reference example
Runnable subset of `tests/test_table.yaml`.

```yaml
version: 1
config:
  locale: en_US
  seed: 123
  python_import:
    - dateutil
    - faker_education
  community_providers:
    - faker_education(SchoolProvider)

tables:
  - table_name: person
    row_count: 100
    start_row_id: 10
    columns:
      - column_name: id
        data: row_id
        is_primary_key: true
      - column_name: first_name
        data: fake.first_name()
      - column_name: last_name
        data: fake.last_name()
      - column_name: full_name
        data: first_name + " " + last_name
      - column_name: age
        data: fake.random_int(18, 90)
        type: int32
      - column_name: gender
        data: random.choice(["male", "female"])
        null_percentage: 0.5
      - column_name: today
        data: datetime.today().strftime('%Y-%m-%d')
      - column_name: discount_eligibility
        data: |
          if age < 25 or age > 60:
            return True
          else:
            return False

  - table_name: employee
    row_count: 10
    columns:
      - column_name: id
        data: row_id
      - column_name: person_id
        data: foreign_key("person", "id")
      - column_name: full_name
        data: copy_from_fk("person", "person_id", "full_name")
      - column_name: salary
        data: None
        type: float
      - column_name: height
        data: r"170 cm"
      - column_name: school
        data: fake.school_district()
```

Favor YAML that matches current project tests. Full fixture: `tests/test_table.yaml`.
