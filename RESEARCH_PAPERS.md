# Research Papers: what we read and how we use it

Notes for UC08 SynthForge. Each paper gets: what it is, the ideas that matter, what to skip, and where it lands in our code.

Status of the shortlist:

| # | Paper | Role in our design | Status |
|---|---|---|---|
| 1 | BART: Arocena, Glavic, Mecca, Miller, Papotti, Santoro (VLDB 2015) | **Primary.** Injection guarantee: detectable, non-overlapping errors, count control | Read in full |
| 2 | GouDa 2.0: Restat, Conrad, Kramer, Störl (arXiv 2607.20165) | **Primary.** Overall shape: schema in, no real data needed, dirty + clean twin + error log, multi-entity relationships, error taxonomy, realistic rates | Read in full |
| 3 | Schemathesis: "Deriving Semantics-Aware Fuzzers from Web API Schemas" (arXiv 2112.10328) | **Secondary.** Negation-based invalid data, format registry, API-mode expected outcomes | Read in full |
| 4 | DOMINO: Alsharif, Kapfhammer, McMinn (ICST 2018) | **Secondary.** Constraint-targeted violations, violate one and keep the rest valid, coverage metric, boundary values from schema constants | Read in full |
| 5 | table-faker (open-source tool, github.com/necatiarslan/table-faker; not a paper) | **Reference.** Seeding per value, FK fan-out options, `copy_from_fk`, name-based generator guessing, safe LLM config drafting; shows what a plain generator lacks | README and source read |

How the two primaries split the work: GouDa shapes the pipeline (what goes in, what comes out, how entities relate). BART shapes the injector inside it (how to break rows so every break is detectable and independent). Neither has a validator that reconciles with the ledger, or seed-and-hash reproducibility; those are ours.

---

## 1. BART (primary): "Messing Up with Bart: Error Generation for Evaluating Data-Cleaning Algorithms"

PDF: https://db.unibas.it/projects/bart/files/p191-arocena.pdf

### What the paper is about
BART (Benchmarking Algorithms for data Repairing and Translation) takes a clean database plus a set of rules and deliberately breaks some cells. Researchers use it to test data-cleaning algorithms against errors with known answers. Our problem is the same thing in reverse: we inject known errors, then check that our validator catches exactly those.

### The ideas that matter

1. **Detectable by construction (Definition 4).** A change only counts as an error if it actually causes a rule violation. Example from the paper: rule "same Name implies same Dept". Changing a Salary breaks nothing, so it is not a detectable error. Changing t2.Name to "John" makes two rows share a name with different departments, which is a violation. For us: a defect labelled "out of range" must really fail the range check, or the ledger lies.

2. **Pick the cell and value so the violation is guaranteed.** BART does not mutate randomly and hope. For each rule it works out which cells can be changed to force a violation.
   - It negates one condition of the rule. To break "same name AND different dept is forbidden", it finds rows with the same name and same dept, then changes one dept. Or it finds rows with different names and changes one name to match.
   - It keeps a whitelist of allowed new values and a blacklist of forbidden ones (the original value, for example). The change must break the target condition and leave the rule's other conditions intact.
   - For us: each defect type has a known recipe. To break R02 (total equals sum of lines), set the total to any value other than the sum.

3. **Changes must not interfere with each other (Task 3).** Each injected error has a "context", the set of cells that make up its violation. BART never lets two changes share a context, because a second change can silently undo the first (their example: change t4.Dept, then t4.Name, and the violation vanishes). This matches the sample convention of one defect per row. Our rule: one defect per row, and never touch a row, or a parent or child row, that is involved in another defect.

4. **Control the count, and warn when it cannot be met (Task 4).** Error percentage is relative to table size (1% of 100K rows = 1000 errors). If there are not enough eligible cells, BART injects as many as it can and logs a warning. Skipped candidates go into a queue in case they are needed later. For us: the quality report shows requested vs actual counts per defect, with a shortfall reason, for example "asked 50 broken foreign keys, only 12 child rows exist".

5. **Verify after the fact (Task 5).** After injecting, BART runs the normal detection queries over the dirty data and counts how many rules each change violates. It can keep only errors that break exactly one rule. This is the ledger-versus-validator reconciliation the FAQ asks for (Q29).

6. **Random errors are a separate, simpler category (Use-Case 2).** Typos, duplicated values, bogus values like `999` or `***`, nulls and outliers are injected without rule logic. This maps to our nulls, blanks and illegal characters.

7. **Immutable relations.** Some tables can be marked untouchable. We can use this for lookup or parent tables that must stay valid.

### What to skip
- Repairability (Definition 6): it measures how hard it is to restore the original value. That is about benchmarking cleaning tools, not our goal.
- Denial constraints, symmetric constraints and the SQL group-by optimizations (Sections 5 and 6): these are for scaling to millions of rows with database queries. We can check rules row by row in Python at our demo sizes.
- NP-completeness: it only explains why the algorithm is greedy. The practical takeaway is that an aggressive request can fail, hence "warn on shortfall".
- The evaluation of repair tools (Section 9).

### Limit to know about
BART only changes values in existing rows. The conclusion says so: no inserts or deletes. Several of our defect types need more than that:
- Orphan records (remove the parent).
- Duplicates (add a row).
- Volume spikes, timestamp gaps, late and out-of-order events.

For those, BART gives the discipline (guarantee detectability, avoid interference, log everything), but we design the mechanics ourselves.

### Note on an earlier claim
We first described BART as "re-run the check after each mutation and retry on a different row". BART does not do that literally. It picks cells from queries that guarantee the violation, avoids overlapping contexts, and checks detectability after generation. The mutate, check one row, roll back and retry loop is our own simpler and stronger version for Python. It is inspired by BART, not copied from it.

### How we use it

| BART idea | Our module | What we build |
|---|---|---|
| Recipe per rule that forces a violation | Injector | One function per defect type: `apply(row)` returns the mutated row, `check(row)` says whether it now fails |
| Never overlap contexts | Injector | A set of already-touched row ids (and parent ids for FK defects); skip rows in it |
| Count control plus warn on shortfall | Injector and report | `requested`, `actual`, `shortfall_reason` per defect |
| Verify after injection | Validator | Re-read the written files, compare findings with the ledger, report mismatches in both directions |
| Random vs rule-driven errors | Defect catalog | Tag each defect `random` or `rule_driven` |
| Immutable tables | Config | Optional `protected: true` on an entity |

The paper's real lesson: an error generator is only as good as its guarantee that every injected error is detectable and independent. That guarantee is what the 20% accuracy criterion tests.

---

## 2. Schemathesis (secondary): "Deriving Semantics-Aware Fuzzers from Web API Schemas"

Hatfield-Dodds and Dygalo, arXiv 2112.10328 (Dec 2021). Read in full.

**What it is.** A tool that reads an OpenAPI or GraphQL schema and fires generated requests at a live web API to find bugs. It is built on Hypothesis (property-based testing). It is a tester of APIs, not a data generator, so most of the paper (the eight-fuzzer comparison on sixteen services, 755 bugs found, HTTP semantics checks, request sequences, performance) does not apply to us.

**Parts that apply to us**
1. **Schema to generator, one rule per constraint (section 2.2).** `{"type":"integer","minimum":0,"maximum":10}` becomes `integers(0, 10)`. JSON Schema is the common language: OpenAPI uses it directly and other formats convert to it. For our importers: normalise everything into one internal model, and generate from that.
2. **Negative data by negating the schema (section 2.2).** Invalid examples come from a variant schema: "same type, but NOT the original schema". Result: the value is invalid by construction, with almost no retries. The paper contrasts this with RESTTESTGEN, which mutates valid values crudely. This is the same idea as BART's "negate one comparison", applied to field constraints. For us: each field constraint has a `violate(constraint, rng)` function that returns a value guaranteed to break only that constraint.
3. **Schema canonicalisation (section 2.2).** Merge `allOf`, inline `$ref`, simplify to a fixpoint before generating. Only relevant if we import JSON Schema with `allOf` or `$ref`. Inline refs and skip the rest.
4. **Custom format strategies (section 2.3).** A user can register a generator for a custom `format` (their example: payment card numbers that pass a Luhn check). For us: a small registry of field "semantic types" (email, url, phone, uuid, ...), so new types are added without touching the engine.
5. **Checks decoupled from generation (section 2.3).** Test oracles run on both valid and invalid cases. This matches our validator being a separate module that re-reads written files.
6. **Hooks, checks, serialisers.** Extension points. Good wording for the README modularity story (scored 15%).
7. **Expected outcome per negative case.** The property "non-conforming requests must get a 4xx, conforming ones a 2xx" is the model for API mode: every payload we emit carries `expected_status` (200/201 or 400/422) and the violated rule id.
8. **Defect de-duplication (section 3.1).** They count a defect once per cause. This supports our "root-cause-only" ledger rule.

**Constraint to violating value table (our own, motivated by item 2).** Note: the paper does not contain this table. It is our design.

| Constraint | Violating value | Boundary value (valid) |
|---|---|---|
| `min_length` / `max_length` | shorter / longer by one or far | exactly the limit |
| `minimum` / `maximum` | just below / far above | exactly the limit |
| `enum` | a value not in the list | each listed value |
| `pattern` | characters the pattern forbids | a minimal match |
| `required` | null, blank, or key missing | present |
| `type` | wrong JSON type | correct type |
| `format` (date, email, uuid) | malformed string | valid string |

**What to skip.** Fuzzing campaigns, state machines and request sequences, HTTP RFC checks, security (IDOR) checks, coverage-guided fuzzing, the evaluation tables, GraphQL, shrinking.

**Limits.** It only produces single invalid values from a schema. It has no volumes, percentages, ledger, seed-and-hash story across files, relationships between tables, or formats. Hypothesis is also non-deterministic across runs by design (it stops at the first failure), so we should not use it for generation. Use our own seeded RNG.

**Verdict.** Secondary but cheap to apply: it justifies (a) the per-constraint violate function, (b) normalising every import into one model, (c) the format registry, and (d) API-mode expected outcomes.

## 4. DOMINO (secondary): "Fast and Effective Test Data Generation for Relational Database Schemas"

Alsharif, Kapfhammer, McMinn, ICST 2018. PDF: https://eprints.whiterose.ac.uk/127821/1/c54.pdf. Code: SchemaAnalyst (https://github.com/schemaanalyst/schemaanalyst). Read in full.

**What it is.** A tool that reads a SQL schema (tables, primary keys, foreign keys, NOT NULL, UNIQUE, CHECK) and generates a few INSERT rows that exercise every constraint, once satisfied and once violated. The goal is to test whether the database schema's constraints are written correctly. It generates tiny test suites (a handful of rows), not volume data, so it is a test-design paper more than a data-generation one.

**Core idea.** Random search almost never produces two equal values, so it cannot violate a primary key or satisfy a foreign key. DOMINO does it directly with small operators:

| Need | Operator | What it does |
|---|---|---|
| Violate PK / UNIQUE | copy matches | Copy the key value from an earlier row of the same table |
| Satisfy PK / UNIQUE | randomise non-matches | Make sure the value differs from all others |
| Satisfy FK | copy matches | Copy a value from a row in the parent table |
| Violate FK | randomise non-matches | Use a value that exists in no parent row |
| Violate / satisfy NOT NULL | set or remove nulls | Put NULL in, or a real value |
| CHECK constraints | random value, or a value from a pool | The pool holds constants mined from the schema (e.g. `0` from `price > 0`, or `x`, `y`, `z` from `IN (x,y,z)`) |

The operators run in a loop until all constraints are right, because fixing one can break another (making a PK distinct can destroy an FK link).

**Ideas to take**
1. **Constraint-targeted violation.** Violating a unique key = copy a value, violating an FK = use a non-existent parent value, violating NOT NULL = set null. These are cheap, deterministic recipes for our duplicate-key, broken-foreign-key and null defects. It agrees with BART and Schemathesis: build the violation from knowledge of the constraint, never by random hope.
2. **"Active" coverage: violate one constraint while all others hold.** Their criterion (AICC) requires each constraint to be false while every other constraint stays true. To violate a PK without also breaking an FK, the duplicate row must still point at real parents. This is our "one defect per row, root cause only" rule with a published name. Our injector must keep every other field of the mutated row valid.
3. **Coverage as a report metric.** Their criteria count requirements: each constraint tested true and false (AICC), each sub-condition of a CHECK separately (ClauseAICC), each column unique and non-unique (AUCC), each column null and non-null (ANCC). We can print a constraint-coverage table in the quality report: for each constraint, was a valid case generated and a violating case generated? e.g. "constraints exercised both ways: 38 of 41", with the unexercised ones listed and a reason. This is our own use of their idea; the paper reports coverage per schema, not as a user-facing report line.
4. **Mine constants from the schema.** The pool of constants from CHECK, enum and range definitions gives boundary values for free (`0` from `x >= 0`). The paper found that this boundary seeding kills mutants that arbitrary "any valid value" generation misses. This is the basis for our `boundary` profile.
5. **Diversity matters.** Starting every test from default values (0, empty string) made tests similar and weaker. Use random values, and copy only where a constraint needs it. Do not fill unrelated fields with constants.
6. **Table I as a checklist.** They count constraints by type per schema (check, foreign key, not null, primary key, unique). We can print the same breakdown in our schema preview.

**What to skip.** The Alternating Variable Method and the hybrid DOMINO-AVM (they found it no better), fitness functions, mutation analysis, per-DBMS differences (SQLite allows NULL in PKs), statistical tests, the 34-schema experiments.

**Limits.** It generates a few rows for testing constraints, not populated datasets. It has no percentages, ledger, formats, seeds or manifest. Its CHECK solving is random guessing and only works for simple predicates; our cross-field rules (end after start, total equals sum) need their own solver or a "generate, then fix up" step.

**Verdict.** Secondary. It gives a clean justification for the injector rules (violate exactly one constraint, others valid), a coverage metric for the quality report, and a boundary-value method.

## GouDa (primary): "Extending GouDa: Generation of Universal Datasets with (and without) Errors for Data Quality Benchmarking"

arXiv 2607.20165 (July 2026). Code: https://gitlab.com/cheese-board/gouda

### What it is
A data generator from FernUniversität Hagen (Java Spring Boot backend, React GUI, two Docker containers). Unlike BART it needs no existing data. You write a "GouDa Schema Definition" (GSD): a JSON template where each field is a generator call, for example `error("MISSINGVALUE", 10, brands())` meaning "make brand names, remove 10% of them". It outputs the dirty dataset, a clean twin of the same dataset, and a log file of every injected error.

### What it supports
- Multiple entity types with 1:1, 1:N and N:M relationships. Fan-out distributions: Uniform, PoissonMax, GaussianMinMax, BetaMax, Binomial.
- Nested JSON data, and direct writing to MongoDB.
- Custom value lists and dependent-value maps (brewery gives its id, city gives its state), which make the data look realistic.
- A GUI with a drop-down of generators.
- An error taxonomy of about 20 types (below).

### Its error taxonomy (from Oliveira et al. 2005, extended)

| Level | Error types |
|---|---|
| One value in one row | missing value, syntax violation, interval violation, set violation, misspelling, inadequate value for the context, value items beyond the context, meaningless value, erroneous entry |
| Values of one column | uniqueness violation, synonyms (same thing spelled differently), outlier, missing attribute |
| Values within one row | semi-empty row, inconsistency among attribute values, irrelevant observation |
| Values across rows | redundancy about an entity (duplicates), inconsistency about an entity, bias, noise |

Their worked example recreates a public beer dataset with: missing values (5% and 10%), wrong units (`16.9 oz` instead of `16.9`, `0.038%` instead of `0.038`) and derived-value errors (the wrong state for a city).

### Real-world error rates (their Table 2)
They measured a real pharma company's systems: missing values 6.9% and 0.1%, duplicate entities 5.7%, erroneous entries 11.5% and 0.1%, inconsistent entities 0.2%. Useful as justification for realistic default rates.

### How it differs from BART and from us

| | BART | GouDa | SynthForge (ours) |
|---|---|---|---|
| Needs real/clean data first | Yes | No | No |
| Generates data | No | Yes | Yes |
| Guarantees each error is detectable | Yes (core idea) | Not stated | Required: ledger must reconcile with validator |
| Controls exact error counts | Yes | Percent rates only, randomly placed | Yes: `round_half_up(rows x pct / 100)` with precedence |
| Several defects can land on one row | No (non-overlapping contexts) | Possible: each field draws errors independently | One per row, by design |
| Clean twin plus error log | Knows the original values | Yes, built in | Ledger with original and injected values |
| Validator that re-reads output files | Detectability check after injection | No | Yes, required |
| Seed and hash-checked reproducibility | n/a | "Share the schema file" only, no seed or hashes mentioned | Same config and seed give same SHA-256 |
| Manifest, quality report, API mode, pipeline mode | No | No | Required |
| Output formats | n/a | JSON (and MongoDB) | At least 4 |

### What to take
1. **Clean twin plus ground truth.** Make sure every ledger row stores the original value and the injected value, not only the row and defect id. Optionally also write the clean version of the dataset (same seed, defects off) and hash it. This makes the demo easy to explain: "left: dirty, right: what it should have been".
2. **Extra defect types for the catalog (FAQ Q24 allows custom ones).** Cheap and realistic additions:
   - Wrong unit: `12.0 oz`, `0.038%`.
   - Dependent-value error: wrong state for a city. This is our "inconsistent field combinations".
   - Misspelling or near-duplicate spelling (`Against The Grain` vs `Against the Grain`), which is the synonym error.
   - Semi-empty row: a row where most optional fields are blank.
   Give each an id, parameters and an expected check.
3. **Map our 17 defect types onto their four levels** in the README. It shows we know the standard classification and gives a reason for the grouping in the scenario builder UI.
4. **Realistic default rates.** Use Table 2 to set the `mixed_quality` preset (a few percent missing, about 5% duplicates) and cite it.
5. **Fan-out distribution for 1:N.** Reuse our distribution set (uniform, normal, skewed, weighted) to decide how many children each parent gets. N:M is not required, but a junction table covers it if time allows.
6. **Dependent-value lookup maps.** An optional `lookup` on a field (city gives state) is a cheap way to make data look real beyond what rules express.

### What not to take
- The GSD design: generator calls and error calls written inside field strings. It mixes schema and defects in one file. We keep the schema, the generation config and the defect config separate, which is what the scoring (levels, precedence, reuse) rewards.
- Independent per-field random errors. That is how you get a row with two defects and a ledger that cannot be reconciled cleanly.
- Java, Spring Boot, MongoDB and the two-container setup. We use one container.
- MAR and MNAR missingness (future work in the paper).

### Where it is weak, and where we can win
The paper says nothing about a validator, a manifest, hash-checked reproducibility, API mode, pipeline mode or multiple output formats, and it gives no guarantee that an injected error is actually detectable. It does exactly one thing we need (generate and inject) and none of the things that score 20% on accuracy plus 10% on reproducibility. Our README related-work line: "GouDa and BART inject errors; SynthForge adds a validator that re-reads the written files and must reconcile with the ledger, plus seed-and-hash reproducibility."

### Verdict
A primary reference, alongside BART. It matches our situation best: no real data is needed, a schema goes in, and dirty data, a clean twin and an error log come out, across related entities. It adds the taxonomy, the clean-twin idea and realistic rates. Its weak point is injection control (random per-field errors, no detectability guarantee), so the injector itself follows BART.

## 5. table-faker (open-source tool, not a paper): README and source read

Repo: https://github.com/necatiarslan/table-faker. Apache-2.0, PyPI package `tablefaker`, version 1.11.1, about 19 stars, 124 commits, active in 2026. A shallow copy without `.git` sits in `table-faker/` in the repo root. It is for reading only: nothing imports it, nothing was installed or run, and deleting that one folder removes it. Links here point to GitHub so they survive the deletion. Paths below are relative to the repo (for example `tablefaker/tablefaker.py`).

What was read: the whole README, `tablefaker.py` (674 lines), `config.py` (468), `util.py`, `plugin_loader.py`, the head of the LLM and semantic-view modules, `skills/tablefaker/SKILL.md`, `requirements.txt`, the test list, the determinism test and the webstore sample. Not read in detail: the LLM modules' bodies, the website folder, most tests.

### What it is
A Python library and CLI. You write a YAML (or JSON) file with `tables`, and each column has a `data` field holding a Python expression, usually a Faker call. It builds one pandas DataFrame per table and exports it. About 2,800 lines of code and about 2,000 lines of tests. Dependencies: faker, pyyaml, pandas, numpy, openpyxl, pyarrow, psutil (plus optional deltalake and openai).

### How it works inside (from the code)
1. `Config` loads the file and checks only that `tables`, `table_name`, `columns`, `column_name` and `data` exist. No type checks, no unknown-key checks (`config.py`, `validate_config`).
2. The seed (if set) goes into `random.seed`, `np.random.seed` and `Faker.seed` once at the start.
3. For each table, every column's `data` string is compiled with `compile()` and run per row with `exec()` in a shared namespace that holds `fake`, `random`, `datetime`, `math`, `row_id`, `foreign_key` and `copy_from_fk`.
4. Rows are built in two phases: phase A runs primary keys, foreign keys and expressions that mention no other column; phase B runs the rest. "Mentions another column" is a substring test of column names against the expression text (`generate_fake_row`).
5. Rows are put in a list of dicts, converted to a DataFrame, cast with `convert_dtypes()` and `astype(type)`.
6. `null_percentage` is applied afterwards: `int(row_count * pct)` random rows get `None` via `np.random.choice(..., replace=False)`.
7. Export: `df.to_csv`, `to_json`, `to_excel`, `pyarrow` for Parquet (with an optional per-column Arrow type map), a hand-written SQL INSERT writer, optional Delta Lake. Large tables can be written in chunks (`export_file_row_count`), generating one chunk at a time.
8. Parent tables are generated first (YAML order). Primary key values are cached in `primary_key_cache`, and full parent rows in `parent_rows`, so `foreign_key` can sample a real key and `copy_from_fk` can copy an attribute from the same parent row.

### What it can do
| Area | What it offers |
|---|---|
| Values | Any Faker function (292 listed in `BUILT_IN_FUNCTIONS.md`), the `random` module (27 functions, including gauss, lognormvariate, expovariate, betavariate, paretovariate), `datetime`, `math`, expressions over other columns, multi-line Python blocks |
| Relationships | `foreign_key(parent, pk)`, `copy_from_fk(...)`, name-based `data: auto` (turns `customer_email` into a copy from the `customer_id` parent), `is_unique=True` for one-to-one with a clear error when the child has more rows than the parent |
| FK fan-out | Uniform, zipf (power law) and weighted-by-parent-attribute |
| Nulls | `null_percentage` as `0.1`, `10` or `"10%"`. Refused on primary keys |
| Reproducibility | Seed on every random source, a determinism test suite (same seed same data, different seeds differ, chunked export equals single-file export, unique values across tables) |
| Output | pandas, CSV, JSON, Excel, Parquet (explicit Arrow types, decimal128, timestamps), SQL INSERT, Delta Lake, file splitting |
| Config helpers | `csv_to_yaml` and `avro_to_yaml` (column-name rules such as `email` to `fake.email()`, nullable Avro unions to 10% nulls), a relationships-YAML generator |
| Extensibility | `python_import` modules, `@tf_expose` functions, community Faker providers, `get_table()` to read other generated tables |
| Extras | Optional LLM client that writes descriptions and "semantic view" metrics (OpenAI-compatible API, needs a key), an agent skill file |

### What it cannot do (against our requirements)
| Our requirement | table-faker |
|---|---|
| Inject defects, anomalies, bad data (reqs 7 to 9, 20% of the score) | No. Only `null_percentage`, and nulls are put on random rows after generation with no record of which rows |
| Anomaly ledger | No |
| Manifest with hashes and file inventory (req 14) | No. Output files are named with a timestamp (`get_temp_filename`), so even the file names differ between runs |
| Post-generation validation and reconciliation (req 15) | No |
| API mode (req 12) | No |
| Pipeline mode (req 13) | No. Only splitting output into files |
| Profiles, quality mix at several levels (reqs 6, 7) | No |
| Importers for SQL DDL, JSON Schema, OpenAPI (req 2) | No. CSV column list and Avro only |
| Constraints in the schema (range, length, pattern, enum, uniqueness) and cross-field rules (reqs 1, 10) | No. A column is only an expression, so nothing can be validated against it |
| Date range, volume, distribution settings per field (req 5) | Volume yes. Distributions only for foreign keys, otherwise you write `random.gauss(...)` yourself |
| Saved, versioned, cloned configs (req 16) | Plain files, no versioning |
| Guided web UI, preview, dashboard | No |
| Upload checks for production data (req 17) | No |
| Composite primary keys | No (README TODO). Our `order_items` table needs one |
| Dependency ordering of tables | No. Parents must come first in the YAML |
| Streaming high volume | Partly. Chunked export keeps each DataFrame small, but `parent_rows` and `generated_rows` keep every row of every table in memory |
| Byte-identical files | No (see below) |

### Findings from the code that matter to us
1. **Configs are code.** Every `data` value goes through `exec`, and `python_import` can load any `.py` file or module by path (`plugin_loader.py`). A config from someone else can run anything on the machine. We share and upload configs (reqs 16, 17), so our rule language must be a restricted evaluator or a declarative format.
2. **Reproducibility is only partly solved.** Same seed gives the same values (their tests cover this), but: output file names contain timestamps; Excel output goes through pandas and openpyxl, which store creation times; examples use `datetime.today()`. It never compares hashes. Our manifest-with-hashes requirement needs fixed names, fixed timestamps and a content-hash fallback.
3. **A good seeding idea.** Foreign-key picks do not use the shared random stream. Each pick builds its own `random.Random` from an MD5 of (row id, table, column, distribution, parameters) in `_stable_seed`. A value then depends only on its row and column, not on how many random numbers earlier code consumed. That makes results stable when columns or chunks change. A weakness: the key has no child-table name, so two child tables with the same row id and parent pick the same parent.
4. **Hidden stream consumption.** Multi-line blocks get a random function name from the global `random` (`random.choices(string.ascii_lowercase, k=5)`), which shifts the random stream. Deterministic, but it is the kind of coupling to avoid.
5. **Null injection ignores rules.** Nulls are applied after derived columns are computed, so `full_name` stays filled when `first_name` becomes null. The count is `int(rows * pct)` (rounds down), not round-half-up as the sample pack uses (FAQ Q19). It can null foreign key columns without saying so. None of this is recorded.
6. **Column dependencies are guessed.** Phase A or B is decided by checking whether another column's name appears as a substring of the expression text. A column called `id` makes any expression containing "id" (for example "valid") a phase B column. `infer_entity_attrs_by_name` parses `foreign_key(...)` by finding the first `)`, so nested parentheses break it.
7. **Performance traps.** A progress bar is printed for every row, and `print_sys_stats` calls `psutil.cpu_percent(interval=1)`, which sleeps one second per table or file. The SQL writer uses `iterrows` and puts all rows in one INSERT statement. These matter for the high-volume profile.
8. **Tests worth copying in spirit:** "chunked export equals single-file export", "same seed same output", "different seeds differ", "unique foreign key exhausted raises", "zipf top-10 share exceeds uniform" (a statistical test of a distribution), "primary key with null_percentage raises".
9. **The agent skill file** (`skills/tablefaker/SKILL.md`) shows a safe way to use an LLM: give it the exact allowed keys, tell it not to invent any, and let it only draft a config, never generate data. That fits FAQ Q5 (AI optional and must not break repeatability).
10. **The LLM modules call an external API** with schema descriptions. We must not send anything like that anywhere. Not relevant to us beyond that.

### What to borrow as ideas (we do not copy code; Apache-2.0 would require attribution if we did)
- FK fan-out options: zipf and "weighted by parent attribute", next to uniform. The code is about 40 lines and easy to write ourselves.
- `copy_from_fk`: copy a parent's value into a child row. Good for denormalised fields.
- `is_unique` one-to-one with a clear error. We should also report impossible requests (for example one-to-one with more children than parents) in the preview.
- Per-value seeding from a hash of (seed, entity, field, row), so values do not depend on generation order. This also makes chunked or parallel generation reproducible.
- `null_percentage` parsing for `0.1`, `10` and `"10%"`.
- Name-based generator guessing for importers (`email` gives an email generator, `*_phone` gives a phone generator, nullable fields get default nulls). Useful for our CSV data-dictionary importer.
- Explicit Parquet column types (decimal, timestamp units).
- Output split by row count.
- Safe LLM use: only draft configs from a fixed key list.

### Verdict
A good reference for the "generate valid related tables" layer. It is not a base for us, because:
- All the scored differentiators are missing (injection, ledger, manifest, validation, API and pipeline modes, UI, profiles, constraints).
- Its design (arbitrary `exec` configs, pandas in memory, timestamped file names, no composite keys) works against several of our requirements.
- Building on it would mean replacing most of it, and a wrapper around someone else's generator is easy to challenge in a demo.

Related-work line for the README: "table-faker generates related tables from YAML expressions; SynthForge adds declarative constraints, injected defects with a ledger, validation that reconciles with it, a manifest with content hashes, and API and pipeline modes, without executing user code."

---

## Related work, not built on

- SDV, SynthCity: ML generators that need real data, which the brief forbids.
- Faker, Mimesis, Mockaroo, Datafaker: value generators only. We use Faker for fictional values.
- Data Lake Error Generator, REIN: error-injection tools, not read.

None of the tools we found combine schema in, seeded run, exact ledger, a reconciling validator and a manifest.
