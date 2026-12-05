# Relational ETL data: what it is and how we build it

First of the four required demonstrations (Problem Statement section 6.2): relational ETL data. Reference packs: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/.../03_sample_packs/P01_retail_orders_valid/` (all valid) and `P02_retail_orders_mixed_quality/` (same schema, seed and volume, with defects). Schema: `01_schemas/relational_etl/retail_orders.canonical.json`.

This is the "normal" mode. It is the base that pipeline mode and API mode build on, so most of the engine is written here.

## What it is

ETL jobs (extract, transform, load) copy data between systems, usually between database tables. To test one, you need several related tables with realistic volume, correct links between them, and some bad data to see whether the job catches it or breaks.

Our tool generates those tables from a schema, with the relationships preserved, and then breaks a chosen share of them on purpose, recording every change.

## Simple example

A shop has these tables (retail orders schema):

```
suppliers --1:N--> products
customers --1:1--> loyalty_accounts
customers --1:N--> orders --1:N--> order_items
```

- `customers` have an id, name, email, country, signup date.
- `orders` belong to a customer and have a status, dates and a `total_amount`.
- `order_items` belong to an order and have `quantity`, `unit_price` and `line_total`.

Valid data (P01) follows every rule: each order points at a real customer, each `line_total` equals `quantity x unit_price`, each `total_amount` equals the sum of its lines, and a shipped order has a `shipped_date`.

The mixed-quality run (P02) takes that clean data and breaks some of it:

| Ledger finding | What we changed | Expected check that fails |
|---|---|---|
| Null value | An order's `customer_id` set to null | `required` |
| Invalid type | A quantity written as `"3.5"` | `type` |
| Illegal characters | A name becomes `Mia<>art` | `pattern` |
| Duplicate key | Two order lines with the same key | `unique` |
| Broken foreign key | An order's `customer_id` changed to an id no customer has | `foreign_key` |
| Orphan record | A customer removed, their orders left in place | `foreign_key` on the orders |
| Inconsistent combination | `status = SHIPPED` with an empty `shipped_date` | `rule:R03` |
| Value outlier (not bad) | A quantity of 18 instead of 1, with totals recalculated | none, flagged as anomaly |

The tester loads the files into their ETL job and checks that it flags exactly these.

## Schema and relationships (retail orders)

| Entity | Key | Notes |
|---|---|---|
| suppliers | `supplier_id` | Optional parent of products (REL1: a product may have no supplier) |
| products | `sku` | Category, price, discontinued flag |
| customers | `customer_id` (uuid) | Country, signup date, active flag |
| loyalty_accounts | `account_id` | One-to-one with customers (REL2) |
| orders | `order_id` (uuid) | Many per customer (REL3), required parent |
| order_items | `order_id` + `line_no` | Many per order (REL4) |

Rules in the schema:
- R01: `line_total` = `quantity x unit_price` (derived product).
- R02: `total_amount` = sum of the order's `line_total` values (derived sum across a relationship).
- R03: `shipped_date` is required when status is SHIPPED or DELIVERED, empty otherwise (conditional required).
- R04: `shipped_date` >= `order_date` (compare).

This schema covers all four relationship kinds the problem asks for: primary and foreign keys, one-to-one, one-to-many and optional parent.

## Output files (from P02)

| File | Content |
|---|---|
| `data/csv/<entity>.csv` | One CSV per entity |
| `data/json/<entity>.json` | One JSON per entity |
| `data/xlsx/retail_orders.xlsx` | One workbook with a sheet per entity |
| `anomaly_ledger.csv` | One row per deliberate change: id, rule id, case class, defect id, entity, record reference and position, field, original value, injected value, expected check, notes |
| `manifest.json` | Schema version, seed, counts, applied rules, file inventory with hashes, expected quality |
| `quality_report.md` / `.json` | Requested versus actual counts, defects by type, conformance, reconciliation result |
| `expected_results.json` | The answer key (for the sample only) |

Parquet and SQL INSERT are not written when bad data is present: text like `"3.5"` cannot go into a typed column (FAQ Q26). Parquet holds valid data only.

## How it works inside our tool

1. **Import the schema** (canonical JSON, SQL DDL, JSON Schema, and so on) into one internal model.
2. **Order the entities by dependency** (suppliers before products, customers before orders, orders before order lines).
3. **Generate clean rows per entity** from the seeded random generator, using the chosen distributions. Children draw their parent ids from rows that exist. One-to-many fan-out (lines per order) follows a configured distribution.
4. **Apply the derived rules** on the clean data (line total, order total, shipped date logic).
5. **Turn percentages into row counts.** Precedence is rule > field > entity > dataset > profile. Explicit counts are applied first, weighted rules share the rest. Row counts use `round_half_up(rows x percent / 100)`. Example: 12% of 80 orders is 10 rows, and 8% of 6 suppliers is 0.
6. **Pick rows for each defect**, never touching a row that already has one (one defect per row), and keep every other field of the row valid.
7. **Mutate and record.** Each defect writes a ledger row with the original and injected values and the check that should fail.
8. **Write the formats** the user chose.
9. **Validate** by re-reading the written files with the schema and rules, and compare findings with the ledger in both directions.
10. **Package** the manifest, ledger and report with file hashes. Rerunning with the same config and seed must give the same hashes.

## Things that are easy to get wrong

- **Orphan versus broken foreign key.** Broken: the child's key is changed. Orphan: the parent is removed and the child is untouched. The ledger needs a row for the removed parent, which is not itself a finding (P02: 38 ledger rows, 37 expected findings).
- **Defects that add or remove rows.** A duplicate adds a row and an orphan removes one, so the record count after injection differs from the requested volume. Report both numbers.
- **Outliers are not bad data.** A large quantity is valid and flagged. Its line and order totals must be recalculated so R01 and R02 still pass, and the ledger note says so.
- **Rules after mutation.** A change to `quantity` breaks `line_total` unless the defect says so. Only the intended check may fail (root cause only, FAQ Q23).
- **Small entities round to zero.** 8% of 6 suppliers is 0. The report shows requested versus actual and the reason.
- **Totals that depend on children.** `total_amount` must be computed after the lines exist.
- **Uniqueness at volume.** Generated keys must not collide by accident, or the validator will find an unplanned duplicate.

## Research support

- **DOMINO**: recipes for key defects (copy a key for a duplicate, use a non-existent parent for a broken foreign key, set null) and the rule "violate one constraint, keep the others valid". Constraint coverage line for the report.
- **BART**: detectable, non-overlapping errors, exact counts with a shortfall warning, and a post-check that the errors are found.
- **GouDa**: multi-entity generation, fan-out distributions, ledger with original and injected value, optional clean twin, extra defects such as wrong unit and near-duplicate spelling.
- **Schemathesis**: one violation function per constraint, and one normalised internal model for all importers.

See `RESEARCH_PAPERS.md`.

## Open questions

- How to present the removed parent in the ledger without counting it as a finding.
- Whether to write a clean twin of the dataset next to the dirty one by default.
- How to compute `total_amount` for orders whose lines were duplicated or removed by a defect.
- Whether to stream large entities to disk, or keep them in memory for the demo volumes.
- Which file formats to implement first (CSV and JSON, then JSON Lines and XLSX).
