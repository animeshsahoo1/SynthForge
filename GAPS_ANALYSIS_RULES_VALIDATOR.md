# SynthForge Rules & Validator Module - Gaps Analysis

**Module Owner:** Person 4 (Riju)  
**Last Updated:** 2026-12-05  
**Build Stage:** Baseline (Stage 1) → Good-to-have (Stage 2)

---

## Executive Summary

The Rules and Validator module (Module 4) is responsible for:
1. **Rule Engine**: Defining, enforcing, and validating cross-field rules
2. **Validator**: Re-reading generated files and checking for correctness
3. **Reconciliation**: Matching validator findings with the anomaly ledger
4. **Quality Report**: Generating JSON and Markdown reports with results

This document identifies gaps across architecture, implementation, testing, and integration.

---

## 1. Requirements Overview

### Core Requirements (Baseline - Stage 1)
| Req # | Requirement | Status | Notes |
|---|---|---|---|
| 8 (partial) | Inconsistent field combinations (requires at least `compare` rule) | ⚠️ CRITICAL | Only baseline needs `compare`; other 5 rule types are Stage 2 |
| 10 (baseline) | At least one rule type (`compare`) | ⚠️ CRITICAL | End-after-start, timestamp checks |
| 15 | Post-generation checks (validator) | ⚠️ CRITICAL | Re-read files, check counts, validity, FK, schema, rules |
| Implicit | Reconciliation | ⚠️ CRITICAL | Match findings with ledger, report missed/unexplained |
| Implicit | Quality report | ⚠️ CRITICAL | JSON + Markdown with requested vs actual |
| Implicit | Reproducibility proof | ⚠️ CRITICAL | Hash verification for identical reruns |

### Good-to-Have Requirements (Stage 2)
| Req # | Requirement | Status | Notes |
|---|---|---|---|
| 10 (full) | 6 more rule types | 📋 STAGE 2 | Derived product, sum, conditional required, min age, max duration, status-dependent |
| 12 | API mode checks | 📋 STAGE 2 | Expected status, contract validation for requests/responses |
| 13 | Pipeline mode checks | 📋 STAGE 2 | Late arrival, checkpoint continuity, schema drift, distribution drift, timestamp gaps |

---

## 2. Architecture Gaps

### 2.1 Rule Framework Design
**Current State:** Not documented in code  
**Required Components:**

```
✓ NEEDED: Rule Model (Pydantic)
├─ rule_id (string, e.g., "R01", "R02")
├─ rule_type (string: compare, derived_product, derived_sum, ...)
├─ entity (string)
├─ fields (list of field names)
├─ definition (rule-specific parameters)
├─ severity (failure vs flag vs boundary)
└─ description (human-readable)

✓ NEEDED: Rule Functions (per rule type)
├─ check(row, schema) → pass/fail/flag
├─ violate(row, schema) → inject a defect for testing
└─ enforce(rows, schema) → ensure rule is preserved after mutations
```

**Gap:** No base `Rule` class or factory pattern for different rule types.

### 2.2 Validator Architecture
**Current State:** Not documented in code  
**Required Components:**

```
✓ NEEDED: Validator Class
├─ __init__(schema, rules, formats)
├─ validate_file(filepath) → list of findings
├─ validate_dataset(output_dir) → all findings + summary
├─ get_root_cause_only() → filter duplicates
└─ report() → reconciliation summary

✓ NEEDED: Check Registry
├─ For each file format (CSV, JSON, XLSX, etc.)
├─ For each data type (integer, decimal, date, etc.)
├─ For each constraint (required, range, enum, pattern, etc.)
└─ For each rule type (rule:R01, rule:R02, etc.)
```

**Gap:** No clear separation between file-format readers and semantic checks.

### 2.3 Reconciliation Logic
**Current State:** Not documented  
**Required Components:**

```
✓ NEEDED: Reconciler Class
├─ __init__(ledger, validator_findings)
├─ match_findings() → findings explained by ledger rows
├─ find_missed_defects() → ledger rows not caught by validator
├─ find_unexplained_findings() → validator findings not in ledger
└─ summary() → counts, rates, pass/fail decision
```

**Gap:** No logic to match ledger rows with validator findings bidirectionally.

---

## 3. Stage 1 (Baseline) Gaps

### 3.1 Rule Implementation: `compare`
**Deadline:** ~6:00 PM (critical path; defect engine depends on it)

| Component | Status | Details |
|---|---|---|
| **Rule definition in schema** | ✗ MISSING | Define `compare` in canonical schema with two fields and an operator |
| **check() function** | ✗ MISSING | Verify field1 op field2 (e.g., shipped_date >= order_date) |
| **violate() function** | ✗ MISSING | Break the rule by swapping/altering values |
| **Test: P02 R04 (shipped_date >= order_date)** | ✗ MISSING | Verify 1 ledger entry for rule violation |
| **Example schema** | ✗ MISSING | Add `compare` rule to web form schema (Riju's demo schema) |

**Gap:** No `compare` rule implementation; defect engine cannot inject INCONSISTENT_FIELD_COMBINATION for this rule.

### 3.2 Validator: File Reader & Checker
**Deadline:** Midnight

| Component | Status | Details |
|---|---|---|
| **CSV reader** | ✗ MISSING | Unflatten dotted columns, unpack `\|` arrays |
| **JSON reader** | ✗ MISSING | Load entities as list of dicts, handle nesting |
| **JSONL reader** | ✗ MISSING | Stream line-by-line, parse each as dict |
| **SQL INSERT reader** | ✗ MISSING | Parse INSERT statements; validate data types |
| **XML reader** | ✗ MISSING | Parse XML structure; extract entity records |
| **XLSX reader** | ✗ MISSING | Read sheets by entity; handle type coercion |

**Gap:** No file readers; validator cannot process output from Module 3 (writers).

### 3.3 Validator: Semantic Checks

| Check Class | Status | Details |
|---|---|---|
| **required** | ✗ MISSING | Null, blank, missing key (JSON/XML) |
| **type** | ✗ MISSING | Integer, decimal, boolean, date, timestamp, UUID, email, URL, category |
| **enum** | ✗ MISSING | Value in allowed list |
| **pattern** | ✗ MISSING | Regex match (if field has `pattern` in schema) |
| **length** | ✗ MISSING | Between `min_length` and `max_length` |
| **range** | ✗ MISSING | Between `min` and `max` (numeric, date) |
| **array_size** | ✗ MISSING | Between `min_items` and `max_items` |
| **unique** | ✗ MISSING | Value not repeated in a unique field |
| **primary_key_unique** | ✗ MISSING | PK not reused by different record |
| **duplicate_record** | ✗ MISSING | Exact copy of an earlier record |
| **referential_integrity** | ✗ MISSING | FK value exists in parent table |
| **cardinality** | ✗ MISSING | For 1:1 relationships, only one child per parent |
| **rule:Rxx** | ✗ MISSING | Cross-field rule validation (e.g., rule:R04) |
| **outlier** | ✗ MISSING | IQR-based outlier flagging (not a failure, flagged only) |

**Gap:** No semantic checks implemented; validator produces no findings.

### 3.4 Validator: Output & Report
**Deadline:** Midnight

| Component | Status | Details |
|---|---|---|
| **Finding model (Pydantic)** | ✗ MISSING | check_name, entity, record_ref, field, value, reason, case_class |
| **Root cause filter** | ✗ MISSING | Don't report cascading failures (e.g., malformed date + date rules) |
| **Reconciliation report** | ✗ MISSING | Missed defects, unexplained findings, validity rate |
| **JSON report** | ✗ MISSING | Findings, summary, metadata |
| **Markdown report** | ✗ MISSING | Human-readable sections: summary, checks, integrity, rules, reconciliation |
| **Manifest `results` fill** | ✗ MISSING | P03, 4 says "3 writes null, 4 fills it" |

**Gap:** No reporting structure; cannot fill manifest or produce quality_report.json/md.

### 3.5 Testing

| Test | Status | Context |
|---|---|---|
| **P01 valid dataset** | ✗ MISSING | Should produce 0 findings; validity_rate = 1.0 |
| **P02 mixed quality** | ✗ MISSING | Should find all 33 bad rows + 4 anomalies; reconciliation PASS, 0 missed, 0 unexplained |
| **compare rule (P02 R04)** | ✗ MISSING | Shipped date >= order date; 1 violation in ledger, 1 finding |
| **Property test: determinism** | ✗ MISSING | Same input data + same validator = same findings |
| **Performance: large dataset** | ✗ MISSING | 100k rows validate in <30s |

**Gap:** No test suite; cannot verify correctness against P01/P02.

---

## 4. Stage 2 (Good-to-Have) Gaps

### 4.1 Additional Rule Types

| Rule Type | Used in | Details | Status |
|---|---|---|---|
| **derived_product** | P01 R01 (line_total = qty × price) | Check product, inject error | ✗ MISSING |
| **derived_sum** | P01 R02 (total_amount = Σ line_total) | Check sum, inject discrepancy | ✗ MISSING |
| **conditional_required** | P01 R03 (shipped_date required if status IN SHIPPED, DELIVERED) | Check presence based on condition | ✗ MISSING |
| **max_duration_minutes** | Optional; event streams | Check time delta < max | ✗ MISSING |
| **min_age** | Optional; date fields | Check birthdate gives age >= min | ✗ MISSING |
| **status_dependent** | Optional; enum-based rules | Check field values based on status | ✗ MISSING |

**Gap:** Only `compare` is baseline; Stage 2 adds 5 more rule types.

### 4.2 API Mode Checks

| Check | Status | Details |
|---|---|---|
| **expected_status** | ✗ MISSING | Requests → expected response status (200, 400, 404) |
| **contract_check** | ✗ MISSING | Response body matches OpenAPI schema |
| **batch_validation** | ✗ MISSING | Invalid item count, per-item failures, total failures |

**Gap:** No API-specific checks; Stage 2 requirement.

### 4.3 Pipeline Mode Checks

| Check | Status | Details |
|---|---|---|
| **late_arrival** | ✗ MISSING | Event timestamp < batch ingest_date by X hours |
| **checkpoint_continuity** | ✗ MISSING | Missing batch, duplicate batch ids |
| **schema_conformance** | ✗ MISSING | v1 vs v2 drift detection (rename, add, remove, type change) |
| **distribution_drift** | ✗ MISSING | Mean, stddev change per batch |
| **timestamp_continuity** | ✗ MISSING | Gaps in event timestamps > X minutes |

**Gap:** No streaming/pipeline checks; Stage 2 requirement.

---

## 5. Integration Gaps

### 5.1 Module 1 ↔ Module 4 (Schema & Data ↔ Validator)
**Interface:** Schema model  
**Gap:** 
- Module 4 must read the canonical schema (Pydantic model from Module 1)
- Module 4 must know about all field types, constraints, and relationships
- **TODO:** Agree on schema model structure and validation rules

### 5.2 Module 2 ↔ Module 4 (Defect Engine ↔ Validator)
**Interface:** Rule registry & ledger  
**Gap:**
- Module 2 uses Module 4's `check`, `violate`, `enforce` functions for rule-based defects
- Module 2 writes the anomaly ledger; Module 4 reads it
- **TODO:** Finalize rule function signatures and defect targeting logic

### 5.3 Module 3 ↔ Module 4 (Output & Runner ↔ Validator)
**Interface:** File format & manifest  
**Gap:**
- Module 3 writes output files and manifest; Module 4 re-reads files
- Module 4 fills `manifest.results` after validation
- **TODO:** Agree on file layout conventions and manifest schema

### 5.4 Module 5 ↔ Module 4 (UX & App ↔ Validator)
**Interface:** REST endpoints  
**Gap:**
- Module 5 calls `validate(output_dir)` as a separate step
- Module 5 displays quality report in the UI
- **TODO:** Define `/validate` and `/quality_report` endpoints

---

## 6. Data Model Gaps

### 6.1 Rule Model (Pydantic)

**Needed:**
```python
class RuleDefinition(BaseModel):
    rule_id: str  # e.g., "R01", "R02", "R04"
    rule_type: Literal["compare", "derived_product", "derived_sum", ...]
    entity: str
    fields: List[str]  # ["field1", "field2"]
    operator: Optional[str]  # e.g., ">=" for compare
    description: str
```

**Status:** ✗ MISSING  
**Needed By:** 6:00 PM (baseline)

### 6.2 Finding Model (Pydantic)

**Needed:**
```python
class ValidationFinding(BaseModel):
    finding_id: str  # auto-generated
    entity: str
    record_ref: str  # e.g., "uuid-123" or "order_id#1"
    record_position: int
    check_name: str  # e.g., "required", "type", "rule:R04"
    field: Optional[str]
    value: Optional[Any]
    expected: Optional[str]
    case_class: Literal["failure", "flag", "boundary_valid"]
    severity: Literal["critical", "major", "minor"]
```

**Status:** ✗ MISSING  
**Needed By:** Midnight

### 6.3 Reconciliation Result Model (Pydantic)

**Needed:**
```python
class ReconciliationResult(BaseModel):
    total_findings: int
    findings_explained_by_ledger: int
    missed_defects: int  # ledger rows not caught
    unexplained_findings: int  # validator findings not in ledger
    validity_rate: float  # (total - bad_findings) / total
    status: Literal["PASS", "FAIL", "WARNINGS"]
```

**Status:** ✗ MISSING  
**Needed By:** Midnight

---

## 7. Specific Test Gaps

### 7.1 Baseline Tests (must pass by midnight)

| Test | Input | Expected Output | Status |
|---|---|---|---|
| `test_p01_valid_no_findings` | P01 files | 0 findings, validity = 1.0 | ✗ MISSING |
| `test_p02_all_findings_match_ledger` | P02 files + ledger | 33 bad findings + 4 anomalies, reconciliation PASS | ✗ MISSING |
| `test_compare_rule_shipped_date` | P02 orders with broken R04 | 1 rule:R04 finding per broken row | ✗ MISSING |
| `test_duplicate_key_detection` | P02 order_items | Duplicate order_items detected | ✗ MISSING |
| `test_broken_fk_detection` | P02 orders with fake customer_id | referential_integrity failures | ✗ MISSING |
| `test_root_cause_only` | File with malformed date | type failure, not cascading date_range failures | ✗ MISSING |

**Status:** ✗ ALL MISSING  
**Needed By:** Midnight

### 7.2 Stage 2 Tests (by 3:00 AM)

| Test | Input | Expected Output | Status |
|---|---|---|---|
| `test_derived_product_rule` | Order items with broken line_total | rule:R01 findings | ✗ MISSING |
| `test_derived_sum_rule` | Orders with broken total_amount | rule:R02 findings | ✗ MISSING |
| `test_conditional_required_rule` | Orders with inconsistent shipped_date | rule:R03 findings | ✗ MISSING |
| `test_api_mode_contract` | P04 requests + responses | Contract violations detected | ✗ MISSING |
| `test_pipeline_mode_late_arrival` | P03 events out of order | late_arrival flags | ✗ MISSING |

**Status:** ✗ ALL MISSING  
**Needed By:** 3:00 AM

---

## 8. Documentation Gaps

| Document | Current State | Needed By | Status |
|---|---|---|---|
| **Rule system design** | Not written | 6:00 PM | ✗ MISSING |
| **Validator architecture** | Not written | Midnight | ✗ MISSING |
| **Reconciliation algorithm** | Not written | Midnight | ✗ MISSING |
| **API endpoint docs** | Not written | Midnight | ✗ MISSING |
| **Example reports** | Not written | Midnight | ✗ MISSING |

---

## 9. Known Open Questions

| Question | Impact | Answer Needed From |
|---|---|---|
| **Rule evaluation order?** | Ordering of checks | FAQ or mentor |
| **Cascading failures handling?** | Report precision | FAQ Q23 (root cause only) |
| **One defect per row always?** | Ledger logic | FAQ Q20 (yes, but allow more as optional) |
| **How to handle derived field mutations?** | Rule enforcement | Research papers (DOMINO, BART, GouDa) |
| **Validity rate formula?** | Report calculation | Conventions (FAQ Q17) |
| **What if rule fields are invalid?** | Rule evaluation | FAQs (skip rule if any field invalid) |

---

## 10. Timeline & Dependencies

```
Sat 5 Dec
4:00-4:45 PM  → Agree on rule/finding models and function signatures
4:45-6:00 PM  → Implement compare rule check/violate/enforce
6:00-10:30 PM → Build validator reader/checks alone; test against P01/P02
10:30-12:00   → Connect: test with Module 3 output, fill manifest.results

Sun 6 Dec
12:00-2:30 AM → Add Stage 2 rules (derived_product, derived_sum, conditional_required, min_age, max_duration, status_dependent)
2:30-3:00 AM  → Add API and pipeline mode checks; test against P03/P04
3:00-5:45 AM  → Docs: quality report, evaluation summary, demo walkthrough
5:45 AM       → Final push
```

---

## 11. Success Criteria

### Stage 1 (Baseline) - Midnight
- [ ] `compare` rule implemented and tested
- [ ] All 13 semantic checks (required, type, enum, pattern, length, range, array_size, unique, PK, duplicate, FK, cardinality, outlier) implemented
- [ ] Validator re-reads P01 and P02 files; produces correct findings
- [ ] Reconciliation: P02 findings match ledger (0 missed, 0 unexplained)
- [ ] Quality report (JSON + Markdown) generated and filled into manifest
- [ ] Tests: P01 (0 findings), P02 (33 bad + 4 anomalies), determinism, performance
- [ ] Can be called from Module 3 runner and Module 5 API

### Stage 2 (Good-to-Have) - 3:00 AM
- [ ] 5 more rule types (derived_product, sum, conditional_required, min_age, max_duration) implemented
- [ ] API mode checks (expected_status, contract, batch)
- [ ] Pipeline mode checks (late_arrival, checkpoint_continuity, schema_conformance, distribution_drift, timestamp_continuity)
- [ ] Tests: P03 and P04 reproduce expected results
- [ ] All four demos work end-to-end

---

## 12. Checklist for Implementation

### Pre-Build Agreement (45 min, 4:00-4:45 PM)
- [ ] Rule model signature agreed with Module 2 (defect engine)
- [ ] Finding model agreed with Module 5 (UX/API)
- [ ] File format and manifest agreed with Module 3 (output/runner)
- [ ] Schema model from Module 1 available and understood

### Build Phase 1: `compare` Rule (by 6:00 PM)
- [ ] Rule definition in schema model
- [ ] `check(row, schema)` function
- [ ] `violate(row, schema)` function
- [ ] Test on web form schema (Riju's demo)
- [ ] Ready for Module 2 to use

### Build Phase 2: Validator Alone (4:45 PM - 10:30 PM)
- [ ] File readers (CSV, JSON, JSONL, XML, XLSX, SQL, Parquet)
- [ ] All 13 semantic checks
- [ ] Finding model and storage
- [ ] Root cause filtering
- [ ] Test P01 (0 findings) and P02 (33 bad + 4 anomalies, reconcile)
- [ ] Performance: 100k rows in <30 s

### Build Phase 3: Connect & Report (10:30 PM - Midnight)
- [ ] Validator called from Module 3 runner
- [ ] Manifest `results` filled
- [ ] Quality report (JSON + Markdown) generated
- [ ] All Stage 1 tests green

### Stage 2: Rules & Modes (12:00-3:00 AM)
- [ ] Derived rules (product, sum, conditional)
- [ ] Optional rules (min_age, max_duration)
- [ ] API checks
- [ ] Pipeline checks
- [ ] P03 and P04 tests green

### Ship Phase (3:00-5:45 AM)
- [ ] Evaluation summary document
- [ ] README section on rules and validation
- [ ] Demo walkthrough
- [ ] All tests at ≥75% coverage

---

## 13. References

- **Problem Statement:** `docs/Data and FAQs/Problem_Statement.md`
- **Sample Packs:** `docs/Data and FAQs/UC08_SynthForge_Sample_Data/03_sample_packs/P01, P02, P03, P04, P05`
- **Build Plan:** `BUILD_PLAN.md` (Section 4, Module 4)
- **Tech Stack:** `TECH_STACK.md` (Tables 2, 3, 15)
- **FAQs:** `docs/Data and FAQs/FAQ.md` (Q17-Q24, Q37)
- **ETL Reference:** `test_understanding/ETL_Understanding.md` (Section 7-8)
- **Research Papers:** `RESEARCH_PAPERS.md` (DOMINO, BART, GouDa, Schemathesis)

---

**Last updated:** 2026-12-05 | **Next review:** After baseline agreement (4:45 PM)
