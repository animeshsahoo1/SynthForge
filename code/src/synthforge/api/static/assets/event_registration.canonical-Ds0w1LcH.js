var e=`{\r
  "canonical_version": "1.0",\r
  "schema_id": "event_registration",\r
  "schema_version": "1.0.0",\r
  "title": "Event registration form (web application)",\r
  "description": "Fictional web form for registering to a technology event. The same model is given as a CSV template plus data dictionary.",\r
  "entities": [\r
    {\r
      "name": "registrations",\r
      "description": "One row per submitted form.",\r
      "primary_key": [\r
        "registration_id"\r
      ],\r
      "fields": [\r
        {\r
          "name": "registration_id",\r
          "type": "string",\r
          "required": true,\r
          "pattern": "^REG-[0-9]{6}$",\r
          "description": "Form submission key."\r
        },\r
        {\r
          "name": "first_name",\r
          "type": "string",\r
          "required": true,\r
          "min_length": 1,\r
          "max_length": 40,\r
          "pattern": "^[A-Za-z][A-Za-z .'-]*$",\r
          "description": "Given name. Letters, spaces, apostrophes, dots, hyphens."\r
        },\r
        {\r
          "name": "last_name",\r
          "type": "string",\r
          "required": true,\r
          "min_length": 1,\r
          "max_length": 40,\r
          "pattern": "^[A-Za-z][A-Za-z .'-]*$",\r
          "description": "Family name. Same character rules as first_name."\r
        },\r
        {\r
          "name": "email",\r
          "type": "email",\r
          "required": true,\r
          "unique": true,\r
          "max_length": 100,\r
          "description": "Fictional address on a reserved domain (example.test)."\r
        },\r
        {\r
          "name": "phone",\r
          "type": "string",\r
          "required": false,\r
          "pattern": "^\\\\+1-555-01[0-9]{2}$",\r
          "description": "Optional. Fictional numbers only, in the reserved +1-555-0100 to +1-555-0199 range."\r
        },\r
        {\r
          "name": "date_of_birth",\r
          "type": "date",\r
          "required": true,\r
          "min": "1940-01-01",\r
          "max": "2010-12-31",\r
          "description": "Attendee must be at least 16 on event_date (rule R03)."\r
        },\r
        {\r
          "name": "attendee_type",\r
          "type": "category",\r
          "required": true,\r
          "enum": [\r
            "STUDENT",\r
            "PROFESSIONAL",\r
            "SPEAKER"\r
          ],\r
          "description": "Drives rules R01 and R02."\r
        },\r
        {\r
          "name": "company",\r
          "type": "string",\r
          "required": false,\r
          "min_length": 1,\r
          "max_length": 80,\r
          "description": "Required for PROFESSIONAL and SPEAKER (rule R01)."\r
        },\r
        {\r
          "name": "student_id",\r
          "type": "string",\r
          "required": false,\r
          "pattern": "^STU-[0-9]{5}$",\r
          "description": "Required for STUDENT, empty otherwise (rule R02)."\r
        },\r
        {\r
          "name": "website",\r
          "type": "url",\r
          "required": false,\r
          "max_length": 120,\r
          "description": "Optional personal or company site (reserved domains only)."\r
        },\r
        {\r
          "name": "sessions",\r
          "type": "array",\r
          "required": true,\r
          "items": {\r
            "type": "category",\r
            "enum": [\r
              "S1",\r
              "S2",\r
              "S3",\r
              "S4",\r
              "S5",\r
              "S6"\r
            ]\r
          },\r
          "min_items": 1,\r
          "max_items": 3,\r
          "csv_delimiter": "|",\r
          "description": "Chosen sessions, 1 to 3. In CSV, values are separated by | (e.g. S1|S4)."\r
        },\r
        {\r
          "name": "dietary_requirement",\r
          "type": "category",\r
          "required": false,\r
          "enum": [\r
            "NONE",\r
            "VEGETARIAN",\r
            "VEGAN",\r
            "HALAL",\r
            "KOSHER",\r
            "GLUTEN_FREE"\r
          ],\r
          "default": "NONE",\r
          "description": "Optional meal preference."\r
        },\r
        {\r
          "name": "consent_marketing",\r
          "type": "boolean",\r
          "required": true,\r
          "description": "true or false."\r
        },\r
        {\r
          "name": "comments",\r
          "type": "text",\r
          "required": false,\r
          "max_length": 500,\r
          "description": "Free text, at most 500 characters."\r
        },\r
        {\r
          "name": "submitted_at",\r
          "type": "timestamp",\r
          "required": true,\r
          "min": "2026-09-01T00:00:00Z",\r
          "max": "2026-12-10T23:59:59Z",\r
          "description": "When the form was submitted (UTC). On or before event_date (rule R04)."\r
        },\r
        {\r
          "name": "event_date",\r
          "type": "date",\r
          "required": true,\r
          "min": "2026-12-01",\r
          "max": "2026-12-31",\r
          "description": "Date of the event being registered for."\r
        }\r
      ]\r
    }\r
  ],\r
  "relationships": [],\r
  "rules": [\r
    {\r
      "rule_id": "R01",\r
      "entity": "registrations",\r
      "type": "conditional_required",\r
      "field": "company",\r
      "when": {\r
        "field": "attendee_type",\r
        "in": [\r
          "PROFESSIONAL",\r
          "SPEAKER"\r
        ]\r
      },\r
      "otherwise": "may_be_empty",\r
      "description": "company is required for PROFESSIONAL and SPEAKER attendees."\r
    },\r
    {\r
      "rule_id": "R02",\r
      "entity": "registrations",\r
      "type": "conditional_required",\r
      "field": "student_id",\r
      "when": {\r
        "field": "attendee_type",\r
        "in": [\r
          "STUDENT"\r
        ]\r
      },\r
      "otherwise": "must_be_empty",\r
      "description": "student_id is required for STUDENT attendees and empty for everyone else."\r
    },\r
    {\r
      "rule_id": "R03",\r
      "entity": "registrations",\r
      "type": "min_age",\r
      "field": "date_of_birth",\r
      "reference": "event_date",\r
      "years": 16,\r
      "description": "Attendee is at least 16 years old on event_date."\r
    },\r
    {\r
      "rule_id": "R04",\r
      "entity": "registrations",\r
      "type": "compare",\r
      "left": "submitted_at",\r
      "operator": "<=",\r
      "right": "event_date",\r
      "description": "The form is submitted on or before the event date (compared by date)."\r
    }\r
  ]\r
}\r
`;export{e as default};