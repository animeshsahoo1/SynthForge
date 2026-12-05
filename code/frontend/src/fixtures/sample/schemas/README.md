# Schemas

Four fictional schemas, one per use case. **Each folder describes one model in more than one format.** The files in a folder say the same thing, so you can test that your importer reads each format into the same model.

| Folder | Native format (what you'd import) | Canonical JSON | Used by pack |
| --- | --- | --- | --- |
| `relational_etl/` | `retail_orders.sql` (SQL DDL) | `retail_orders.canonical.json` | P01, P02 |
| `event_pipeline/` | `shipment_event.v1.schema.json`, `shipment_event.v2.schema.json` (JSON Schema) | `shipment_event.v1.canonical.json`, `shipment_event.v2.canonical.json` | P03 (v1; v2 from batch 10 to show schema drift) |
| `api_contract/` | `appointments.openapi.yaml` (OpenAPI 3.0) | `appointments.canonical.json` | P04 |
| `web_form/` | `event_registration.data_dictionary.csv` + `event_registration.template.csv` (CSV with data dictionary) | `event_registration.canonical.json` | P05 |

**Why the packs point to the canonical file:** canonical JSON is the neutral model a generator works from, with every constraint, relationship and rule in one place. Some rules can't be written in SQL, JSON Schema or OpenAPI, so in those files they appear as comments, descriptions or `x-rules`. In your tool, importing any of these formats should produce the same model.

## What each schema contains

| Schema | Entities | Relationships | Rules |
| --- | --- | --- | --- |
| retail_orders | suppliers, products, customers, loyalty_accounts, orders, order_items | REL1 optional parent, REL2 one-to-one, REL3-REL5 one-to-many | R01 line_total = quantity × unit_price; R02 order total = sum of lines; R03 shipped_date only when SHIPPED/DELIVERED; R04 shipped on or after ordered |
| shipment_event | shipment_events (nested `location` object, `tags` array) | none | R01 ingest_time ≥ event_time |
| appointments | appointment_request (nested `vehicle`, `add_ons` array), appointment_created (the response) | none | R01 end after start; R02 at most 240 minutes |
| event_registration | registrations (`sessions` array) | none | R01 company required for PROFESSIONAL/SPEAKER; R02 student_id only for STUDENT; R03 age ≥ 16 on event date; R04 submitted on or before event date |

Between them they use every data type in requirement 3. The canonical format is described in `How_To_Use_Data.md` (package root), Part D.
