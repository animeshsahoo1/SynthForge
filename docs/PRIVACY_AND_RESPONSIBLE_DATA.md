# SynthForge: Privacy and Responsible-Data Note

Wells Fargo Code"IT"On Hackathon 2026 · UC08 · Submission item 24 · Dec 6, 2026

## 1. Purpose

SynthForge generates test data from schema definitions. It does not take datasets as input and does not learn from real
data. Every value comes from a seeded generator working on the declared definition.

## 2. What is excluded

| Excluded input | How the build keeps it out |
|---|---|
| Production datasets and customer or employee records | Only definitions are imported: canonical metadata JSON, JSON Schema, OpenAPI, SQL DDL and CSV data dictionary. Data files are refused. |
| Labelled confidential material | Uploads marked, for example, CONFIDENTIAL, PROD, "internal only" or "customer data" are refused. |
| Credentials and keys | Uploads matching known secret patterns are refused. |
| Live systems | There is no database connector or live-system integration. The tool runs locally. |

## 3. Safeguards

### 3.1 Upload gate (schema import and configuration import)

- **Data is refused.** SQL containing data statements such as INSERT or COPY, JSON holding a list of records, and CSV
  that is not a data dictionary.
- **Size limit.** 1 MB in the web page, 5 MB on the server (`SYNTHFORGE_MAX_UPLOAD_MB`).
- **Secrets.** Private-key blocks, cloud access key ids, code-hosting, chat and API secret keys, JSON Web Tokens and
  `password=`-style assignments.
- **Personal and financial values.** E-mail addresses outside reserved test domains, numbers that pass the card-number
  (Luhn) check, SSN-shaped numbers, and PAN, Aadhaar, GSTIN, IBAN, UPI and +91 mobile identifiers. Numbers made of only
  one or two distinct digits (such as 4111 1111 1111 1111) and the published IBAN examples are allowed.
- **Sensitive field names** such as `ssn`, `salary` or `card_number` raise a warning.
- **A refused upload is not imported.** The message names the problem, usually with the line number, and never repeats
  more than the first two characters of a matched value.

### 3.2 Generation

- **No real records are used.** Nothing is sampled, copied or reconstructed from real data.
- **E-mail** addresses always use the reserved domain `example.test`; **URLs** use `example.com`.
- **Names and companies** come from the Faker library when a field is declared as one. **Other text** is Faker
  sentences, values matching the field's pattern, or random letters.
- **Distributions are declared by the user**, not fitted to any dataset.
- **Reproducible.** Rerunning the same seed and configuration produced byte-identical files.
- **Defects are synthetic**, made from the generated record and the defect's settings.

### 3.3 Output and traceability

- Every pack carries a `SYNTHETIC_DATA_NOTICE.md` file.
- The manifest records the schema, seed, record counts, applied rules and a SHA-256 hash per output file.
- Injected defects are listed in the anomaly ledger.
- The validator re-reads the written files and reconciles what it finds with the ledger.

### 3.4 Storage and sharing

- A saved configuration holds the schema and scenario settings, not generated rows.
- Generated files are kept in a separate folder for each run.

## 4. Responsible use

- Use the output only for development, testing, demonstration and data-quality work.
- Do not present generated records as real, or treat them as evidence about real people.
- Do not edit generated files to insert real identifiers.
- Review third-party schemas before use; a fictional structure can still carry confidential naming.

## 5. Limitations

- The upload gate does not yet screen a schema typed in the designer when it is run or saved as a configuration.
- The checks are pattern-based. Some secrets pass, for example a generic bearer token or a database URL with an embedded
  password. Unlabelled confidential schemas are not detected.
- Values typed into defaults, enumerations, patterns or descriptions can reach the output.
- Random names and text can match a real person or organisation by chance.
- Phone numbers, addresses, identity numbers, card or account numbers and IP addresses have no dedicated fictional
  generator. They follow the field's pattern, so patterns should use fictional formats.
- Generated output is not scanned for sensitive values.
- Run folders are not deleted automatically.

## 6. Dependencies and licences

Main direct dependencies, with the licences declared by the installed packages.

| Package | Licence |
|---|---|
| pydantic, faker, sqlglot, PyYAML, openpyxl, fastapi, pytest | MIT |
| pyarrow | Apache-2.0 |
| uvicorn, httpx | BSD-3-Clause |
| react, react-dom, react-router-dom, @tanstack/react-query, zod | MIT |
| Build and test: vite, vitest, tailwindcss, @tailwindcss/vite, @vitejs/plugin-react, jsdom, @testing-library/*, @types/* | MIT |
| Build and test: typescript, playwright-core | Apache-2.0 |

## 7. Showing the safeguards in the demo

- Upload a data file and show it refused.
- Upload a definition containing a fake password assignment and show the refusal.
- Generate a dataset with an e-mail field and point to the `example.test` addresses.
- Open the pack and show the synthetic data notice, then the manifest's seed and file hashes.
- Rerun with the same seed and show identical hashes.
