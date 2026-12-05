# Web application form data: what it is and how we build it

Fourth of the four required demonstrations (Problem Statement section 6.2): web application form data. Reference pack: `docs/Data and FAQs/UC08_SynthForge_Sample_Data/.../03_sample_packs/P05_event_registration_boundary/`. Schema: `01_schemas/web_form/event_registration.canonical.json` (also available as a CSV data dictionary and a CSV template).

## What it is

A web form (a sign-up page, a booking form, an application) validates what people type. A tester wants to check that the form accepts everything it should and rejects everything it shouldn't. The most important test inputs are at the **edges**: exactly at a limit (must pass) and just outside it (must fail).

Our tool generates a batch of form submissions: ordinary ones, ones exactly on a limit, and ones just past a limit or breaking a rule. It lists which is which.

This mode is a single table, so it is the simplest of the four. It is also where the `boundary` profile is shown.

## Simple example

An event registration form says:
- `first_name` has 1 to 40 characters.
- `comments` has at most 500 characters.
- A person picks at most 3 `sessions`.
- Date of birth is 1940-01-01 or later, and the attendee must be at least 16 on the event date.
- A professional must give a company, and a student must give a student id.

Generated cases (from sample pack P05):

| At the limit (must pass) | Just outside (must fail) | Failing check |
|---|---|---|
| `first_name` = `Y` (1 character) | `first_name` of 41 characters | `length` |
| `comments` of 500 characters | `comments` of 501 characters | `length` |
| 3 sessions | 4 sessions | `array_size` |
| `date_of_birth` 1940-01-01 | `date_of_birth` 1939-12-31 | `range` |
| Age exactly 16 on the event day | Age 16 minus one day | `rule:R03` |
| `last_name` of 40 characters | `last_name` blank | `required` |
| Phone `+1-555-0100` | `attendee_type` written `Student` (wrong case) | `enum` |
| Submitted at 23:59:59 on the event day | Professional with no company | `rule:R01` |

The sample run: 30 registrations, of which 9 are boundary-valid, 9 are bad and 12 are ordinary. The validator found exactly the 9 bad rows and none of the boundary rows.

## The schema

One entity, `registrations`, with these fields: `registration_id`, `first_name`, `last_name`, `email`, `phone`, `date_of_birth`, `attendee_type`, `company`, `student_id`, `website`, `sessions` (array), `dietary_requirement`, `consent_marketing`, `comments`, `submitted_at`, `event_date`.

Rules:
- R01: `company` is required for PROFESSIONAL and SPEAKER attendees (conditional required).
- R02: `student_id` is required for STUDENT attendees and empty for everyone else.
- R03: the attendee is at least 16 on `event_date` (minimum age).
- R04: the form is submitted on or before `event_date`, compared by date.

All contact values are fictional: `example.test` emails, `+1-555-01xx` phones.

## Output files (from P05)

| File | Content |
|---|---|
| `data/csv/registrations.csv` | One row per submission. `sessions` joined with `\|` (for example `S1\|S4`) |
| `data/json/registrations.json` | Same data, `sessions` as a list |
| `data/xlsx/registrations.xlsx` | Same data as a workbook |
| `anomaly_ledger.csv` | One row per deliberately set value, including the boundary-valid ones, whose `expected_check` is `none` |
| `manifest.json` | Schema version, seed, counts, rules, file hashes |
| `quality_report.md` / `.json` | Requested versus actual, defects by type, conformance, reconciliation |
| `expected_results.json` | The answer key (for the sample only) |

Case classes in the ledger: `boundary_valid` (must pass, any validator that flags it treats limits as exclusive, which is wrong), `bad` (must fail), and ordinary rows that are not listed.

## How it works inside our tool

1. **Import the schema.** The form comes in as canonical JSON, or as a CSV data dictionary (one row per field with type, required flag, limits, pattern, allowed values). The data dictionary is a good first importer because it is flat.
2. **Generate ordinary valid submissions** with realistic distributions (attendee types, sessions, dates).
3. **Derive boundary values from the schema.** For each limit (min and max length, min and max value, array size, date bounds, age threshold) produce the exact limit value, which is valid, and the value just outside, which is invalid.
4. **Place them.** Boundary-valid and just-outside cases replace a configured number of rows. Keep every other field valid so only one thing is tested at a time.
5. **Apply the cross-field rules** (conditional required, minimum age, date comparison) both ways: a case satisfying each at its edge and a case violating it.
6. **Record every deliberate value** in the ledger with the original value, the injected value, the limit tested and the expected check.
7. **Write** CSV, JSON and XLSX.
8. **Validate** by re-reading the files and checking that every `bad` row fails and every `boundary_valid` row passes.

## What is different from the other modes

- **Boundary cases are valid data.** They are in the ledger so a tester knows they must pass, but they are not defects. The report counts them separately.
- **Pairs.** Each limit produces two cases, one just inside and one just outside.
- **Cross-field rules dominate.** Three of the four rules depend on another field (attendee type, event date). A cross-field boundary needs coordinated values, such as a birth date computed from the event date.
- **Arrays and flattening.** `sessions` must be written as `S1|S4` in CSV and as a list in JSON, with the same content.
- **Text length edge cases.** Length limits count characters, so multi-byte characters need a decision.
- **One table only**, no relationships, so there are no key defects here.

## Research support

- **DOMINO**: take limits from the constants in the schema's rules (for example the `0` in `x >= 0`). Their experiments found that this seeding catches errors that arbitrary valid values miss. It is the basis of the `boundary` profile.
- **Schemathesis**: one violation function per constraint (too short, too long, just below, just above, not in the list, wrong pattern, missing) and the matching boundary value, from one shared table.
- **BART**: each bad row breaks exactly one thing and the validator confirms it.
- **GouDa**: original and injected value in the ledger.

See `RESEARCH_PAPERS.md`.

## Open questions

- How to compute dependent boundaries (age 16 on the event date) when the event date varies by row.
- Whether the form should also be exported as a JSON payload for an API call, linking this mode to API mode.
- Whether to count multi-byte characters as one character or by bytes.
- How many boundary cases per limit to generate by default, and how to show them in the preview.
- Whether the UI should show boundary pairs as a small table per field.
