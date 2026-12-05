var e=`{\r
  "catalog_version": "1.0",\r
  "defects": [\r
    {\r
      "defect_id": "NULL_VALUE",\r
      "name": "Null value",\r
      "class": "bad",\r
      "compatible_types": "all",\r
      "targeting": "field",\r
      "parameters": {},\r
      "description": "A required field is set to null. In CSV a null is an empty cell.",\r
      "example": "customers.full_name: 'Ava Hart' -> null",\r
      "expected_check": "required",\r
      "expected_outcome": "Row fails the required-field check."\r
    },\r
    {\r
      "defect_id": "BLANK_VALUE",\r
      "name": "Blank value",\r
      "class": "bad",\r
      "compatible_types": "string, text, category, email, url",\r
      "targeting": "field",\r
      "parameters": {\r
        "value": "   "\r
      },\r
      "description": "A required field contains only whitespace.",\r
      "example": "loyalty_accounts.tier: 'GOLD' -> '   '",\r
      "expected_check": "required",\r
      "expected_outcome": "Row fails the required-field check (blank is not a value)."\r
    },\r
    {\r
      "defect_id": "MISSING_FIELD",\r
      "name": "Missing field",\r
      "class": "bad",\r
      "compatible_types": "all (JSON, JSON Lines, XML only)",\r
      "targeting": "field",\r
      "parameters": {},\r
      "description": "The key is removed from the record. Not possible in CSV, where every column exists.",\r
      "example": "request body without customer_ref",\r
      "expected_check": "required",\r
      "expected_outcome": "Record fails the required-field check."\r
    },\r
    {\r
      "defect_id": "INVALID_TYPE",\r
      "name": "Invalid type",\r
      "class": "bad",\r
      "compatible_types": "integer, decimal, boolean, date, timestamp, uuid, email, url",\r
      "targeting": "field",\r
      "parameters": {\r
        "variants": {\r
          "integer": [\r
            "twelve",\r
            "3.5",\r
            "7a"\r
          ],\r
          "decimal": [\r
            "12,50"\r
          ],\r
          "boolean": [\r
            "yes"\r
          ],\r
          "uuid": [\r
            "not-a-uuid-123"\r
          ],\r
          "email": [\r
            "<local> at <domain>"\r
          ],\r
          "url": [\r
            "www example com"\r
          ]\r
        }\r
      },\r
      "description": "A value that cannot be parsed as the declared type.",\r
      "example": "order_items.quantity: 3 -> 'twelve'",\r
      "expected_check": "type",\r
      "expected_outcome": "Row fails the type check. Rules that use the field are not evaluated for that row."\r
    },\r
    {\r
      "defect_id": "MALFORMED_DATE",\r
      "name": "Malformed date or timestamp",\r
      "class": "bad",\r
      "compatible_types": "date, timestamp",\r
      "targeting": "field",\r
      "parameters": {\r
        "variants": {\r
          "date": [\r
            "2026-02-30",\r
            "24/11/2026",\r
            "2026-13-05"\r
          ],\r
          "timestamp": [\r
            "2026-11-24 25:61:00",\r
            "2026-11-24T08:15:00+0530",\r
            "24-11-2026T08:15:00Z"\r
          ]\r
        }\r
      },\r
      "description": "A date or timestamp in the wrong format or with impossible values. Valid formats are YYYY-MM-DD and YYYY-MM-DDThh:mm:ssZ.",\r
      "example": "orders.order_date: '2026-08-14' -> '2026-02-30'",\r
      "expected_check": "type",\r
      "expected_outcome": "Row fails the type check."\r
    },\r
    {\r
      "defect_id": "OUT_OF_RANGE",\r
      "name": "Out-of-range value",\r
      "class": "bad",\r
      "compatible_types": "integer, decimal, date, timestamp, array (item count)",\r
      "targeting": "field",\r
      "parameters": {\r
        "mode": "far | just_outside",\r
        "side": "above | below"\r
      },\r
      "description": "A number, date or array size outside the declared min/max. 'just_outside' gives max+1, min-1, one day out or one item too many.",\r
      "example": "order_items.quantity (1-20): 4 -> 23",\r
      "expected_check": "range (array_size for arrays)",\r
      "expected_outcome": "Row fails the range or array_size check."\r
    },\r
    {\r
      "defect_id": "EXCESSIVE_LENGTH",\r
      "name": "Excessive length",\r
      "class": "bad",\r
      "compatible_types": "string, text",\r
      "targeting": "field",\r
      "parameters": {\r
        "extra": 15\r
      },\r
      "description": "A string longer than max_length, built only from allowed characters so that only the length check fails.",\r
      "example": "products.product_name (max 60) -> 75 characters",\r
      "expected_check": "length",\r
      "expected_outcome": "Row fails the length check."\r
    },\r
    {\r
      "defect_id": "ILLEGAL_CHARACTERS",\r
      "name": "Illegal characters",\r
      "class": "bad",\r
      "compatible_types": "string with a pattern",\r
      "targeting": "field",\r
      "parameters": {\r
        "chars": "<>"\r
      },\r
      "description": "Characters outside the field's pattern replace characters in the value, keeping its length.",\r
      "example": "customers.full_name: 'Ava Hart' -> 'Av<>Hart'",\r
      "expected_check": "pattern",\r
      "expected_outcome": "Row fails the pattern check."\r
    },\r
    {\r
      "defect_id": "INVALID_ENUM",\r
      "name": "Invalid enumeration value",\r
      "class": "bad",\r
      "compatible_types": "category, array of category",\r
      "targeting": "field",\r
      "parameters": {\r
        "value": "UNKNOWN"\r
      },\r
      "description": "A value not in the allowed list. Use a near miss (e.g. 'Student' for 'STUDENT') to test case sensitivity.",\r
      "example": "orders.status: 'PAID' -> 'ON_HOLD'",\r
      "expected_check": "enum",\r
      "expected_outcome": "Row fails the enum check."\r
    },\r
    {\r
      "defect_id": "DUPLICATE_RECORD",\r
      "name": "Duplicate record",\r
      "class": "bad",\r
      "compatible_types": "entity",\r
      "targeting": "entity",\r
      "parameters": {},\r
      "description": "An exact copy of an existing record is added. In pipelines, the copy is re-delivered in a later batch with new delivery fields (ingest_time, checkpoint_id).",\r
      "example": "customers: row 12 appears again as the last row",\r
      "expected_check": "duplicate_record",\r
      "expected_outcome": "The copy fails duplicate_record. It is not also reported as a key or unique violation."\r
    },\r
    {\r
      "defect_id": "DUPLICATE_KEY",\r
      "name": "Duplicate key",\r
      "class": "bad",\r
      "compatible_types": "entity with a primary key",\r
      "targeting": "entity",\r
      "parameters": {},\r
      "description": "A record is added that reuses an existing primary key but differs in another field.",\r
      "example": "order_items: second row with the same (order_id, line_no) and a different quantity",\r
      "expected_check": "primary_key_unique",\r
      "expected_outcome": "The second occurrence fails primary_key_unique."\r
    },\r
    {\r
      "defect_id": "BROKEN_FOREIGN_KEY",\r
      "name": "Broken foreign key",\r
      "class": "bad",\r
      "compatible_types": "foreign key field",\r
      "targeting": "field + relationship",\r
      "parameters": {},\r
      "description": "A foreign key is changed to a well-formed value that does not exist in the parent.",\r
      "example": "orders.customer_id -> a new UUID with no customer",\r
      "expected_check": "referential_integrity",\r
      "expected_outcome": "Child row fails referential_integrity."\r
    },\r
    {\r
      "defect_id": "ORPHAN_RECORD",\r
      "name": "Orphan record",\r
      "class": "bad",\r
      "compatible_types": "relationship",\r
      "targeting": "relationship",\r
      "parameters": {},\r
      "description": "A parent record is removed from the output, so its unchanged children point to nothing.",\r
      "example": "remove one customer; their orders become orphans",\r
      "expected_check": "referential_integrity",\r
      "expected_outcome": "Every child of the removed parent fails referential_integrity. The removal itself is logged with expected_check 'none'."\r
    },\r
    {\r
      "defect_id": "INCONSISTENT_FIELD_COMBINATION",\r
      "name": "Inconsistent field combination",\r
      "class": "bad",\r
      "compatible_types": "cross-field or derived rule",\r
      "targeting": "rule",\r
      "parameters": {},\r
      "description": "Breaks one cross-field or derived rule while every field stays individually valid: end before start, total not equal to the sum, a conditional field missing, an age below the minimum.",\r
      "example": "orders R04: shipped_date set 2 days before order_date",\r
      "expected_check": "rule:<rule_id>",\r
      "expected_outcome": "Row fails that rule only."\r
    },\r
    {\r
      "defect_id": "LATE_OR_OUT_OF_ORDER_EVENT",\r
      "name": "Late or out-of-order event",\r
      "class": "bad",\r
      "compatible_types": "event stream",\r
      "targeting": "record + batch",\r
      "parameters": {\r
        "to_batch": "index of a later batch"\r
      },\r
      "description": "An event is delivered in a later batch than its event_time, beyond the allowed lateness.",\r
      "example": "event_time 01:20 delivered in the 06:00 batch (allowed lateness 60 min)",\r
      "expected_check": "late_arrival",\r
      "expected_outcome": "Event fails late_arrival."\r
    },\r
    {\r
      "defect_id": "MISSING_BATCH",\r
      "name": "Missing batch",\r
      "class": "bad",\r
      "compatible_types": "event stream",\r
      "targeting": "batch",\r
      "parameters": {},\r
      "description": "A whole batch (checkpoint) is never delivered. Its events are lost.",\r
      "example": "checkpoint CP-000106 (05:00-06:00) absent",\r
      "expected_check": "checkpoint_continuity",\r
      "expected_outcome": "A gap in checkpoint ids is reported once for the missing batch."\r
    },\r
    {\r
      "defect_id": "SCHEMA_DRIFT",\r
      "name": "Schema drift",\r
      "class": "bad",\r
      "compatible_types": "event stream",\r
      "targeting": "batch range",\r
      "parameters": {\r
        "to_schema": "path to the new canonical schema"\r
      },\r
      "description": "From a given batch onward, records follow a newer schema version (renamed, added or removed fields).",\r
      "example": "weight_kg renamed to weight_grams from 10:00",\r
      "expected_check": "schema_conformance",\r
      "expected_outcome": "Each drifted record fails schema_conformance against the expected version; its fields are then checked against the new version."\r
    },\r
    {\r
      "defect_id": "TIMESTAMP_GAP",\r
      "name": "Timestamp gap",\r
      "class": "anomaly",\r
      "compatible_types": "event stream",\r
      "targeting": "batch",\r
      "parameters": {\r
        "gap_minutes": 40\r
      },\r
      "description": "No events occur for a period inside a delivered batch. The data is valid but unusual.",\r
      "example": "no events between 07:50 and 08:40",\r
      "expected_check": "timestamp_continuity",\r
      "expected_outcome": "Flagged as an anomaly (not a failure)."\r
    },\r
    {\r
      "defect_id": "VOLUME_SPIKE",\r
      "name": "Volume spike",\r
      "class": "anomaly",\r
      "compatible_types": "event stream or entity",\r
      "targeting": "batch",\r
      "parameters": {\r
        "multiplier": 4\r
      },\r
      "description": "One batch holds several times the normal number of records.",\r
      "example": "07:00 batch has 160 events against a median of 40",\r
      "expected_check": "volume_profile",\r
      "expected_outcome": "Flagged as an anomaly."\r
    },\r
    {\r
      "defect_id": "DISTRIBUTION_SHIFT",\r
      "name": "Distribution shift",\r
      "class": "anomaly",\r
      "compatible_types": "numeric or category field",\r
      "targeting": "field + batch",\r
      "parameters": {\r
        "mean": 24,\r
        "stddev": 2\r
      },\r
      "description": "Values in one batch follow a different distribution, while each value stays within its valid range.",\r
      "example": "weight_kg mean moves from 6 to 24 in the 03:00 batch",\r
      "expected_check": "distribution_drift",\r
      "expected_outcome": "Flagged as an anomaly."\r
    },\r
    {\r
      "defect_id": "VALUE_OUTLIER",\r
      "name": "Value outlier",\r
      "class": "anomaly",\r
      "compatible_types": "integer, decimal",\r
      "targeting": "field",\r
      "parameters": {\r
        "min": 18,\r
        "max": 20\r
      },\r
      "description": "A valid but extreme value, far from the rest of the distribution. Derived fields are recalculated so the row stays valid.",\r
      "example": "order_items.quantity 19 where most are 1-3",\r
      "expected_check": "outlier",\r
      "expected_outcome": "Flagged as an anomaly by an IQR test; the row is still valid."\r
    },\r
    {\r
      "defect_id": "BOUNDARY_VALUE",\r
      "name": "Boundary value (valid)",\r
      "class": "boundary_valid",\r
      "compatible_types": "any constrained field or rule",\r
      "targeting": "field or rule",\r
      "parameters": {\r
        "side": "min | max | min_length | max_length | max_items | rule_edge | value"\r
      },\r
      "description": "A valid value exactly at a limit, used to prove the generator and validators treat limits as inclusive.",\r
      "example": "comments with exactly 500 characters (max 500)",\r
      "expected_check": "none",\r
      "expected_outcome": "Row must pass every check."\r
    }\r
  ]\r
}\r
`;export{e as default};