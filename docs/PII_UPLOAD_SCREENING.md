# SynthForge: PII and Upload Screening

SynthForge accepts definitions only. Every file uploaded for import is screened first, and a file that carries record
data or recognised sensitive content is refused with the reason, so the user cannot continue with that file.

The screen works on the **shape and patterns** of a file. It does not decide whether a value belongs to a real person:
invented records are refused just like real ones, because records of any kind are not accepted.

## What is refused

| Upload | Refusal shown |
|---|---|
| CSV file of records | The CSV must be a data dictionary (field names and data types) |
| JSON list of records | The file is a list of records, not a schema definition |
| SQL with INSERT, COPY, VALUES or LOAD statements | Upload table definitions only |
| E-mail address outside the reserved test domains | Found an e-mail address; use `example.test` |
| Number that passes the card-number (Luhn) check | Found a card-like number |
| Number shaped like a social security number | Found an SSN-shaped number |
| Cloud access key id | Remove secrets before uploading |
| `password=`-style assignment | Remove secrets before uploading |
| CONFIDENTIAL or PROD label | Only fictional definitions are accepted |

The screen also checks for private keys, other API and access tokens, and PAN, Aadhaar, GSTIN, IBAN, UPI and +91 mobile
identifiers.

## How it responds

- The result comes back at once: each test upload below was answered in under 0.1 seconds on a local run.
- The file is not imported. The message names the problem, usually with the line number, and never repeats more than the
  first two characters of a matched value.
- A clean definition is accepted. A field merely *named* like sensitive data (for example `ssn` or `salary`) raises a
  warning rather than a refusal.

## What it cannot catch

These were accepted in testing:

- a person's name written as a default value;
- a street address written as a default value;
- a phone number without the +91 prefix;
- a generic bearer token.

Also:

- A database URL with an embedded password can pass.
- A confidential schema with no label or recognisable pattern is not detected.
- A schema typed in the designer is not screened when it is run or saved as a configuration.

Users remain responsible for uploading fictional or team-created definitions only.

## Test it

| Upload | Expected |
|---|---|
| A CSV with columns `id,name,city` and a few rows | Refused |
| A `.sql` file containing an `INSERT INTO` statement | Refused |
| A `.sql` file containing the comment `-- password=Sup3rSecret9` | Refused |
| A `.sql` file containing only `CREATE TABLE members(id int primary key, email varchar(60));` | Accepted |

See also [PRIVACY_AND_RESPONSIBLE_DATA.md](PRIVACY_AND_RESPONSIBLE_DATA.md).
