# Validator Architecture - Deep Dive

## 1. Data Flow Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        MODULE 3: Output & Runner                 │
│                                                                   │
│  Valid rows from Module 1 ──┐                                    │
│                             ├──→ Rows + Ledger ──→ Writer       │
│  Defects from Module 2 ─────┘                      └──→ Files    │
│                                                                   │
│  Outputs:                                                        │
│  • data/csv/*.csv                                               │
│  • data/json/*.json                                             │
│  • data/jsonl/*.jsonl                                           │
│  • data/xlsx/*.xlsx                                             │
│  • data/sql_insert/*.sql                                        │
│  • anomaly_ledger.csv (original + injected values)              │
│  • manifest.json (with file hashes)                             │
│  • expected_results.json (from config)                          │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                   MODULE 4: Validator (YOUR MODULE)              │
│                                                                   │
│  INPUT:                                                          │
│  ├─ Written files (CSV, JSON, XLSX, etc.)                       │
│  ├─ Schema (from Module 1 canonical model)                      │
│  ├─ Config (generation_config.json with rules, defects)         │
│  └─ Anomaly ledger (what was deliberately broken)              │
│                                                                   │
│  PROCESSING:                                                     │
│  ├─ Re-read each file format                                    │
│  ├─ Unflatten structures (CSV dotted → nested)                  │
│  ├─ Run 13 semantic checks on every field                       │
│  ├─ Identify root causes (don't cascade failures)               │
│  └─ Reconcile: match findings with ledger                       │
│                                                                   │
│  OUTPUT:                                                         │
│  ├─ Finding list (entity, field, value, check failed, etc.)    │
│  ├─ Quality report (JSON + Markdown)                            │
│  ├─ Reconciliation summary (missed, unexplained)                │
│  └─ Fill manifest.results with validation metadata              │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. What Validator Receives (NOT Canonical Format)

### ❌ **NOT This:**
```
Raw in-memory rows in canonical/normalized form:
[
  {_row_id: 1, _entity: "orders", order_id: "uuid-1", customer_id: "uuid-2", ...},
  {_row_id: 2, _entity: "orders", order_id: "uuid-3", customer_id: "uuid-4", ...},
]
```

### ✅ **But This:**
Actual written files in multiple formats, exactly as Module 3 wrote them:

**CSV** (`data/csv/orders.csv`):
```
order_id,customer_id,order_date,status,shipped_date,currency,total_amount
uuid-1,uuid-2,2026-06-15,PAID,,USD,250.50
uuid-3,uuid-4,2026-07-01,SHIPPED,2026-07-05,USD,1200.00
```

**JSON** (`data/json/orders.json`):
```json
[
  {"order_id": "uuid-1", "customer_id": "uuid-2", "order_date": "2026-06-15", ...},
  {"order_id": "uuid-3", "customer_id": "uuid-4", "order_date": "2026-07-01", ...}
]
```

**Anomaly Ledger** (`anomaly_ledger.csv`):
```
ledger_id,pack_id,config_rule_id,case_class,defect_id,entity,record_ref,field,original_value,injected_value,expected_check
1,P02,D09,bad,BROKEN_FOREIGN_KEY,orders,uuid-5,customer_id,uuid-999,uuid-fake,referential_integrity
```

---

## 3. Validator Architecture Components

```
┌──────────────────────────────────────────────────────────────────┐
│                      VALIDATOR CLASS                              │
│                                                                    │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ INPUT: Output Directory + Schema + Ledger + Config        │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ STAGE 1: FILE READERS (per format)                        │  │
│  │  ├─ CSVReader → unflatten "location.city" → dict         │  │
│  │  ├─ JSONReader → load array of objects                    │  │
│  │  ├─ JSONLReader → stream line-by-line                     │  │
│  │  ├─ XLSXReader → read sheets as entity                    │  │
│  │  ├─ XMLReader → extract entity records                    │  │
│  │  ├─ SQLReader → parse INSERT, extract values              │  │
│  │  └─ ParquetReader → read columnar format                  │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ STAGE 2: SEMANTIC CHECKS (13 types)                       │  │
│  │  ├─ required (null, blank, missing)                        │  │
│  │  ├─ type (integer, decimal, date, etc.)                   │  │
│  │  ├─ enum (value in allowed list)                          │  │
│  │  ├─ pattern (regex match)                                 │  │
│  │  ├─ length (min_length, max_length)                       │  │
│  │  ├─ range (min, max)                                      │  │
│  │  ├─ array_size (min_items, max_items)                     │  │
│  │  ├─ unique (non-key unique fields)                        │  │
│  │  ├─ primary_key_unique (PK not reused)                    │  │
│  │  ├─ duplicate_record (exact copy)                         │  │
│  │  ├─ referential_integrity (FK exists)                     │  │
│  │  ├─ cardinality (1:1 relationships)                       │  │
│  │  ├─ rule:Rxx (cross-field rules)                          │  │
│  │  └─ outlier (IQR-based flagging)                          │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ STAGE 3: ROOT CAUSE FILTERING                             │  │
│  │  Eliminate cascading failures:                             │  │
│  │  • Malformed date → skip date range, date rules           │  │
│  │  • Invalid enum → skip rules using that field             │  │
│  │  • Null required field → skip downstream rules            │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ STAGE 4: RECONCILIATION                                    │  │
│  │  ├─ Match findings with ledger rows (bidirectional)       │  │
│  │  ├─ Count: missed defects (ledger not caught)             │  │
│  │  ├─ Count: unexplained findings (not in ledger)           │  │
│  │  ├─ Calculate: validity_rate = (total - bad) / total      │  │
│  │  └─ Decision: PASS if 0 missed and 0 unexplained         │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              ↓                                     │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ OUTPUT: Quality Report + Findings + Manifest Fill         │  │
│  │  ├─ findings.json (all findings with metadata)            │  │
│  │  ├─ quality_report.json (summary, checks, integrity)      │  │
│  │  ├─ quality_report.md (human-readable)                    │  │
│  │  └─ manifest.results (validity rate, reconciliation)      │  │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 4. Key Insight: Output First, Validate On Top

**This is NOT a 2-in-1 generator:**

```
❌ WRONG (integrated):
  Schema → Generate → Inject → Check all at once → Report

✅ CORRECT (modular):
  Schema ──┬──→ Generate → Inject → Write Files ──┐
           │                                       ├──→ Validator reads files
           └──────────── Ledger ───────────────────┘
           
           ↓
           
  Validate (independent, re-reads from disk)
           ↓
  Reconcile findings with ledger
           ↓
  Quality Report
```

**Why this matters:**
- Validator is **completely independent** of generation
- If Module 2 (defect engine) produces a file, Module 4 validates it
- Validator doesn't care HOW the data was generated, only IF it's correct
- This allows the mentor to run their own validator on your output

---

## 5. Data Model: What Validator Works With

### Input Models (from other modules)

**Schema** (from Module 1):
```python
class FieldDefinition:
    name: str
    type: str  # "integer", "decimal", "date", "string", etc.
    required: bool
    min: Optional[float]
    max: Optional[float]
    min_length: Optional[int]
    max_length: Optional[int]
    pattern: Optional[str]  # regex
    enum: Optional[List[str]]
    unique: bool
    description: str

class Entity:
    name: str
    primary_key: List[str]
    fields: Dict[str, FieldDefinition]

class Relationship:
    id: str  # "REL1", "REL2"
    parent: str
    child: str
    parent_key: List[str]
    child_key: List[str]
    cardinality: str  # "one_to_one", "one_to_many"
    optional_parent: bool
```

**Config** (from input):
```python
class RuleDefinition:
    rule_id: str  # "R01", "R02", "R03", "R04"
    rule_type: str  # "compare", "derived_product", etc.
    entity: str
    fields: List[str]
    operator: Optional[str]  # for compare
    definition: dict  # rule-specific params

class GenerationConfig:
    schema_id: str
    seed: int
    volume: dict  # entity → count
    distributions: dict
    profile: str
    quality_mix: dict
    defects: List[DefectDefinition]
    rules: List[RuleDefinition]
```

**Anomaly Ledger** (from Module 2/3):
```
ledger_id | pack_id | config_rule_id | case_class | defect_id | entity | record_ref | field | original_value | injected_value | expected_check
1         | P02     | D09            | bad        | BROKEN_FK | orders | uuid-5     | cust  | uuid-999       | uuid-fake      | referential_integrity
```

### Output Model (Validator produces)

**Finding** (what failed):
```python
class ValidationFinding:
    finding_id: str  # auto-generated
    entity: str
    record_ref: str  # e.g., "uuid-123" or "order_id#1"
    record_position: int
    check_name: str  # "required", "type", "range", "rule:R04", etc.
    field: Optional[str]
    value: Optional[Any]  # actual value from file
    expected: Optional[str]  # what it should be
    case_class: Literal["failure", "flag"]
    severity: Literal["critical", "major", "minor"]
    matched_ledger_id: Optional[str]  # which ledger row caused this
```

**Quality Report**:
```python
class QualityReport:
    status: str  # "PASS" or "FAIL" or "WARNINGS"
    total_records: int
    valid_records: int
    validity_rate: float  # (total - bad_findings) / total
    
    summary:
        checks_failed: int
        missed_defects: int  # ledger rows not caught
        unexplained_findings: int  # findings not in ledger
        reconciliation_status: str  # "PASS", "FAIL"
    
    defects_by_type: dict  # count per defect type
    checks: dict  # count per check type
    referential_integrity: dict  # FK violations
    rule_conformance: dict  # rule violations per rule
    outputs: list  # file list with hashes
    reproducibility: dict  # hash matching
```

---

## 6. Workflow: Step-by-Step

### Input Example (P02 mixed quality)
```
Input files:
├─ data/csv/orders.csv (8 rows, some broken)
├─ data/csv/order_items.csv (193 rows, some broken)
├─ data/csv/customers.csv (40 rows, some broken)
├─ anomaly_ledger.csv (38 rows - what was deliberately broken)
├─ manifest.json (expected counts, seed, rules)
└─ generation_config.json (what was requested)

Schema:
├─ orders (order_id PK, customer_id FK, ...)
├─ order_items (order_id+line_no PK, order_id FK, ...)
├─ customers (customer_id PK, ...)
└─ Relationships: customers ← orders ← order_items
```

### Processing Steps

**Step 1: Read Files**
```python
validator = Validator(schema, config, rules)

# Read CSV, unflatten nested structures
orders = validator.read_csv("data/csv/orders.csv")
# → List of dicts: [{order_id, customer_id, order_date, ...}, ...]

order_items = validator.read_csv("data/csv/order_items.csv")
customers = validator.read_csv("data/csv/customers.csv")

# Load ledger
ledger = validator.read_csv("anomaly_ledger.csv")
# → List of dicts: [{ledger_id, defect_id, entity, field, ...}, ...]
```

**Step 2: Validate Each Entity**
```python
# For every record in orders:
for i, order in enumerate(orders):
    findings = []
    
    # Check required fields
    if order.get("order_id") is None:
        findings.append(Finding(
            entity="orders", record_ref=order_id, field="order_id",
            check_name="required", case_class="failure"
        ))
    
    # Check type
    if not is_valid_uuid(order.get("customer_id")):
        findings.append(Finding(..., check_name="type", ...))
    
    # Check enum
    if order.get("status") not in ["NEW", "PAID", "SHIPPED", ...]:
        findings.append(Finding(..., check_name="enum", ...))
    
    # Check rule (e.g., R04: shipped_date >= order_date)
    if order["status"] in ["SHIPPED", "DELIVERED"]:
        if order.get("shipped_date") is None:
            findings.append(Finding(..., check_name="rule:R03", ...))
        elif order["shipped_date"] < order["order_date"]:
            findings.append(Finding(..., check_name="rule:R04", ...))
    
    # Check referential integrity
    if order.get("customer_id") not in customer_ids:
        findings.append(Finding(..., check_name="referential_integrity", ...))
```

**Step 3: Root Cause Filter**
```python
# If a date field is malformed (type failure):
#   • Report the type failure
#   • SKIP all date range checks on that field
#   • SKIP all rules using that field

# If a FK is null (required failure):
#   • Report the required failure
#   • SKIP the referential_integrity check on that field
#   • (null FK is "bad" because it's null, not because it's foreign)
```

**Step 4: Reconcile with Ledger**
```python
ledger_set = {(r.entity, r.record_ref, r.expected_check) for r in ledger}
findings_set = {(f.entity, f.record_ref, f.check_name) for f in findings}

missed = ledger_set - findings_set  # What we should have caught but didn't
unexplained = findings_set - ledger_set  # What we found but ledger doesn't mention

reconciliation = {
    "total_findings": len(findings),
    "total_ledger_rows": len(ledger),
    "matched": len(findings_set & ledger_set),
    "missed_defects": len(missed),
    "unexplained_findings": len(unexplained),
    "status": "PASS" if missed == 0 and unexplained == 0 else "FAIL"
}
```

**Step 5: Generate Reports**
```python
quality_report = {
    "status": "PASS" or "FAIL",
    "summary": {
        "total_records": 364,
        "valid_records": 331,
        "validity_rate": 0.9093,
        "checks_failed": 37,
        "missed_defects": 0,
        "unexplained_findings": 0,
        "reconciliation_status": "PASS"
    },
    "defects_by_type": {
        "NULL_VALUE": 2,
        "BROKEN_FOREIGN_KEY": 2,
        "INCONSISTENT_FIELD_COMBINATION": 3,
        ...
    },
    "checks": {
        "required": 2,
        "type": 3,
        "referential_integrity": 2,
        "rule:R04": 1,
        ...
    }
}

# Fill manifest.results
manifest["results"] = {
    "validity_rate": 0.9093,
    "total_checks": 37,
    "reconciliation": reconciliation
}
```

---

## 7. The Config → Validator → Ledger → Report Loop

```
GENERATE (Module 2):
  config.defects = [
    {id: "D09", defect_id: "BROKEN_FK", entity: "orders", 
     field: "customer_id", count: 2}
  ]
  
  Result: 2 orders with fake customer_ids
  
LEDGER (Module 2/3):
  2 rows:
  - ledger_id=1, defect_id=BROKEN_FK, entity=orders, record_ref=uuid-5, 
    expected_check=referential_integrity
  - ledger_id=2, defect_id=BROKEN_FK, entity=orders, record_ref=uuid-6, 
    expected_check=referential_integrity

WRITE (Module 3):
  CSV: orders.csv with uuid-5 having a fake customer_id

VALIDATE (Module 4 - YOU):
  Read orders.csv
  For order uuid-5: customer_id = "uuid-fake"
  Check: is "uuid-fake" in customers.customer_id? NO
  → Finding: entity=orders, record_ref=uuid-5, field=customer_id, 
              check=referential_integrity, case_class=failure
  
  Match with ledger: ✓ Found! ledger_id=1 matches this finding
  
REPORT (Module 4 - YOU):
  "1 referential_integrity failure found and matched with ledger"
  reconciliation.status = "PASS"
```

---

## 8. P01 vs P02 Expected Behavior

### P01 (All Valid)
```
Input:  362 records, 0 defects injected
Output: 362 records in files
Validator runs:
  Findings: 0 (every check passes)
  Ledger: empty
  Reconciliation: PASS (0 missed, 0 unexplained)
  validity_rate: 1.0
```

### P02 (Mixed Quality)
```
Input:  362 records + 38 deliberate defects
Output: 364 records (some duplicates add rows)
Validator runs:
  Findings: 37 (not 38, because 1 orphan = 1 ledger row but 0 findings)
  Ledger: 38 rows
  Reconciliation: PASS (0 missed, 0 unexplained)
  validity_rate: 331/364 = 0.9093
  
Expected findings:
  - 2 NULL_VALUE (customers.full_name)
  - 1 INVALID_TYPE (customers.email)
  - 1 ILLEGAL_CHARACTERS (customers.full_name)
  - 1 DUPLICATE_RECORD (customers)
  - ... (33 total bad findings)
  - 4 VALUE_OUTLIER (order_items.quantity) - flagged, not failures
```

---

## Summary: Answer to Your Question

> "The anomaly_injector outputs data in canonical format and validator checks against config?"

**Not quite. Here's the correction:**

1. **Anomaly Injector** (Module 2) outputs:
   - Valid rows + defect-injected rows (still in-memory, not files)
   - Anomaly ledger (original + injected values)

2. **Writer** (Module 3) outputs:
   - **Files** in multiple formats (CSV, JSON, XLSX, etc.) - NOT canonical
   - Anomaly ledger as CSV
   - Manifest and expected_results

3. **Validator** (Module 4 - YOU) **reads:**
   - The **written files** (CSV, JSON, XLSX, etc.)
   - The **anomaly ledger**
   - The **schema** (canonical model from Module 1)
   - The **config** (what was requested)

4. **Validator checks:**
   - Files against schema constraints (required, type, range, etc.)
   - Cross-field rules (R01, R02, R03, R04, etc.)
   - Referential integrity (FK → PK)
   - Against ledger (reconciliation)

5. **Validator produces:**
   - Findings (what failed)
   - Quality report (reconciliation summary)
   - Fills manifest.results

The key is: **Validator works on WRITTEN FILES, not in-memory canonical format.**

