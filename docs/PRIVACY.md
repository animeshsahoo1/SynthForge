# Privacy note

**Principle: definitions in, fictional data out.** SynthForge never needs real records, so it refuses them.

## 1. Private by construction

- Data is generated only from schema definitions (field types, limits, patterns, relationships, rules).
- There is no feature to load, mask, sample or learn from an existing dataset.
- Contact-like values are fictional by design: emails on `example.test`, websites on `example.com`,
  phone numbers in `+1-555-0100` to `+1-555-0199`.
- Every output pack contains `SYNTHETIC_DATA_NOTICE.md`.

## 2. Upload gate (definitions only)

Accepted: canonical JSON schema, JSON Schema, OpenAPI, SQL DDL, CSV data dictionary, SynthForge configs.
Every upload passes `synthforge.privacy.check_upload` first. A blocked upload gets a reason and a line number;
the matched value is never shown back, stored or logged.

| Check | Blocks |
|---|---|
| Size limit (`SYNTHFORGE_MAX_UPLOAD_MB`, default 5 MB) | Large files, which are usually data |
| SQL data statements | `INSERT`, `COPY … FROM`, `VALUES (…)`, `LOAD DATA`, `REPLACE` / `MERGE INTO` (comments ignored) |
| Record-shaped JSON | A list of records, JSON without any schema key, or more than 20 record-like `examples` |
| CSV shape | CSV without a field-name column and a data-type column (a raw data file, not a data dictionary) |
| Labels | `CONFIDENTIAL`, `PROD`, "internal only", "production extract", "customer data" |
| Credentials | Private keys, cloud access keys, code-hosting and chat tokens, API secret keys, JWTs, `password=` style assignments |
| Personal values | Emails outside reserved test domains, numbers that pass the card-number (Luhn) check, SSN-shaped numbers |
| Indian identifiers | PAN, Aadhaar (must pass its Verhoeff check digit, and be grouped `1234 5678 9012` or on a line naming Aadhaar), `+91` / `0091` mobile numbers, GSTIN (check character), UPI ids on known handles |
| Bank ids | IBANs that pass the mod-97 check and country length (the standard documentation examples are allowed) |

IFSC branch codes only give a warning (they are public). Sensitive field **names** (`ssn`, `salary`, `iban`,
`card_number`, `password`, `pan_number`, `aadhaar_no`, `gstin`, `upi_id`, …) only give a warning: a fictional
definition may legitimately describe such fields, and their values are always generated, never copied.

## 3. Handling

- Uploaded text is used only to build the schema model; it is not written to logs.
- No outbound network calls during generation; no language model receives a schema.
- Output stays on the machine running SynthForge, in the run folder.

## 4. Limits (what the checks cannot do)

- No automatic check can reliably tell real data from realistic fake data.
- A definition that contains a few real-looking values (in descriptions, enum lists or defaults) can pass
  if they do not match the patterns above, for example real names used as category values.
- To avoid false alarms, bare 10-digit numbers (limits like `9999999999` are common) are not treated as mobile
  numbers, and a bare 12-digit number counts as Aadhaar only next to the word; such values can pass.
- Pattern checks can produce false alarms (a fictional test number that happens to pass the Luhn check);
  the message explains what was found so the author can change it.
- The gate protects against accidental uploads, not a determined attempt to disguise data.

We rely first on the design: because the tool never needs records, any record-like upload is refused.
