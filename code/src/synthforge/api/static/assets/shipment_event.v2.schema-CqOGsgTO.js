var e=`{\r
  "$schema": "https://json-schema.org/draft/2020-12/schema",\r
  "$id": "https://example.test/schemas/shipment_event/2.0.0",\r
  "title": "Shipment tracking event 2.0.0",\r
  "description": "Fictional schema for the UC08 SynthForge challenge. Rule R01: ingest_time >= event_time (not expressible in JSON Schema). x-scale gives the number of decimal places for decimal fields (multipleOf is avoided because of floating-point precision).",\r
  "type": "object",\r
  "properties": {\r
    "event_id": {\r
      "type": "string",\r
      "format": "uuid",\r
      "description": "Unique event key. A re-delivered event keeps its event_id."\r
    },\r
    "shipment_id": {\r
      "type": "string",\r
      "pattern": "^SHP-[0-9]{8}$",\r
      "description": "Shipment the event belongs to."\r
    },\r
    "event_type": {\r
      "type": "string",\r
      "enum": [\r
        "PICKED_UP",\r
        "IN_TRANSIT",\r
        "OUT_FOR_DELIVERY",\r
        "DELIVERED",\r
        "EXCEPTION"\r
      ],\r
      "description": "What happened."\r
    },\r
    "event_time": {\r
      "type": "string",\r
      "format": "date-time",\r
      "x-minimum": "2026-01-01T00:00:00Z",\r
      "x-maximum": "2026-12-31T23:59:59Z",\r
      "description": "When the event happened at the source (UTC)."\r
    },\r
    "ingest_time": {\r
      "type": "string",\r
      "format": "date-time",\r
      "x-minimum": "2026-01-01T00:00:00Z",\r
      "x-maximum": "2026-12-31T23:59:59Z",\r
      "description": "When the pipeline received the event (UTC). Delivery field."\r
    },\r
    "sequence_no": {\r
      "type": "integer",\r
      "minimum": 1,\r
      "maximum": 50,\r
      "description": "Order of the event within its shipment."\r
    },\r
    "carrier_code": {\r
      "type": "string",\r
      "enum": [\r
        "CX1",\r
        "CX2",\r
        "CX3",\r
        "CX4"\r
      ],\r
      "description": "Fictional carrier."\r
    },\r
    "weight_grams": {\r
      "type": "integer",\r
      "minimum": 100,\r
      "maximum": 70000,\r
      "description": "Parcel weight in grams. Replaces weight_kg in 2.0.0."\r
    },\r
    "location": {\r
      "type": "object",\r
      "properties": {\r
        "city": {\r
          "type": "string",\r
          "pattern": "^[A-Za-z][A-Za-z .'-]*$",\r
          "minLength": 1,\r
          "maxLength": 40,\r
          "description": "Fictional or generic city name."\r
        },\r
        "country_code": {\r
          "type": "string",\r
          "enum": [\r
            "US",\r
            "GB",\r
            "IN",\r
            "DE",\r
            "FR",\r
            "SG",\r
            "AU"\r
          ],\r
          "description": "ISO 3166-1 alpha-2."\r
        },\r
        "lat": {\r
          "type": "number",\r
          "minimum": -90,\r
          "maximum": 90,\r
          "description": "Latitude.",\r
          "x-scale": 4\r
        },\r
        "lon": {\r
          "type": "number",\r
          "minimum": -180,\r
          "maximum": 180,\r
          "description": "Longitude.",\r
          "x-scale": 4\r
        }\r
      },\r
      "required": [\r
        "city",\r
        "country_code",\r
        "lat",\r
        "lon"\r
      ],\r
      "additionalProperties": false,\r
      "description": "Where the event happened."\r
    },\r
    "tags": {\r
      "type": "array",\r
      "items": {\r
        "type": "string",\r
        "enum": [\r
          "FRAGILE",\r
          "PRIORITY",\r
          "RETURN",\r
          "OVERSIZE"\r
        ]\r
      },\r
      "minItems": 0,\r
      "maxItems": 4,\r
      "description": "Handling tags."\r
    },\r
    "temperature_c": {\r
      "type": "number",\r
      "minimum": -30,\r
      "maximum": 60,\r
      "description": "Parcel temperature. New optional field in 2.0.0.",\r
      "x-scale": 1\r
    },\r
    "checkpoint_id": {\r
      "type": "string",\r
      "pattern": "^CP-[0-9]{6}$",\r
      "description": "Pipeline checkpoint (batch) that delivered the event. Delivery field."\r
    },\r
    "schema_version": {\r
      "type": "string",\r
      "enum": [\r
        "2.0.0"\r
      ],\r
      "description": "Record schema version."\r
    }\r
  },\r
  "required": [\r
    "event_id",\r
    "shipment_id",\r
    "event_type",\r
    "event_time",\r
    "ingest_time",\r
    "sequence_no",\r
    "carrier_code",\r
    "weight_grams",\r
    "location",\r
    "checkpoint_id",\r
    "schema_version"\r
  ],\r
  "additionalProperties": false\r
}\r
`;export{e as default};