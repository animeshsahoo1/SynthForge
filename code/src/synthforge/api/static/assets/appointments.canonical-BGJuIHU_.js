var e=`{\r
  "canonical_version": "1.0",\r
  "schema_id": "service_appointments_api",\r
  "schema_version": "1.0.0",\r
  "title": "Vehicle service appointments API (API contract)",\r
  "description": "Fictional booking API. appointment_request is the POST body; appointment_created is the 201 response body. The same contract is given in appointments.openapi.yaml.",\r
  "entities": [\r
    {\r
      "name": "appointment_request",\r
      "description": "Request body for POST /v1/appointments and each item of POST /v1/appointments:batch.",\r
      "primary_key": [],\r
      "fields": [\r
        {"name": "customer_ref", "type": "string", "required": true, "pattern": "^CUS-[0-9]{6}$", "description": "Fictional customer reference."},\r
        {"name": "service_code", "type": "category", "required": true, "enum": ["OIL_CHANGE", "TYRE_ROTATION", "BRAKE_CHECK", "FULL_SERVICE", "EV_BATTERY_CHECK"], "description": "Service booked."},\r
        {"name": "vehicle", "type": "object", "required": true, "description": "Vehicle being serviced.", "fields": [\r
          {"name": "plate", "type": "string", "required": true, "pattern": "^[A-Z0-9]{2,8}$", "description": "Fictional plate, 2-8 upper-case letters or digits."},\r
          {"name": "make", "type": "string", "required": true, "min_length": 1, "max_length": 30, "description": "Vehicle make."},\r
          {"name": "model_year", "type": "integer", "required": true, "min": 1990, "max": 2027, "description": "Model year."}\r
        ]},\r
        {"name": "start_time", "type": "timestamp", "required": true, "min": "2026-01-01T00:00:00Z", "max": "2027-12-31T23:59:59Z", "description": "Slot start (UTC)."},\r
        {"name": "end_time", "type": "timestamp", "required": true, "min": "2026-01-01T00:00:00Z", "max": "2027-12-31T23:59:59Z", "description": "Slot end (UTC). After start_time (R01), at most 240 minutes later (R02)."},\r
        {"name": "contact_email", "type": "email", "required": true, "max_length": 100, "description": "Fictional address on a reserved domain (example.test)."},\r
        {"name": "add_ons", "type": "array", "required": false, "items": {"type": "category", "enum": ["WASH", "INTERIOR_CLEAN", "WIPER_REPLACE", "AIR_FILTER"]}, "min_items": 0, "max_items": 4, "description": "Optional extras."},\r
        {"name": "notes", "type": "text", "required": false, "max_length": 300, "description": "Free-text notes from the customer."}\r
      ]\r
    },\r
    {\r
      "name": "appointment_created",\r
      "description": "201 response body.",\r
      "primary_key": ["appointment_id"],\r
      "fields": [\r
        {"name": "appointment_id", "type": "uuid", "required": true, "description": "Server-generated key."},\r
        {"name": "status", "type": "category", "required": true, "enum": ["CONFIRMED", "WAITLISTED"], "description": "Booking status."},\r
        {"name": "customer_ref", "type": "string", "required": true, "pattern": "^CUS-[0-9]{6}$", "description": "Echo of the request."},\r
        {"name": "service_code", "type": "category", "required": true, "enum": ["OIL_CHANGE", "TYRE_ROTATION", "BRAKE_CHECK", "FULL_SERVICE", "EV_BATTERY_CHECK"], "description": "Echo of the request."},\r
        {"name": "start_time", "type": "timestamp", "required": true, "description": "Echo of the request."},\r
        {"name": "end_time", "type": "timestamp", "required": true, "description": "Echo of the request."}\r
      ]\r
    }\r
  ],\r
  "relationships": [],\r
  "rules": [\r
    {"rule_id": "R01", "entity": "appointment_request", "type": "compare", "left": "end_time", "operator": ">", "right": "start_time", "description": "end_time is after start_time."},\r
    {"rule_id": "R02", "entity": "appointment_request", "type": "max_duration_minutes", "start": "start_time", "end": "end_time", "value": 240, "description": "An appointment lasts at most 240 minutes."}\r
  ],\r
  "api": {\r
    "endpoints": [\r
      {"method": "POST", "path": "/v1/appointments", "request": "appointment_request", "responses": {"201": "appointment_created", "422": "validation_error"}},\r
      {"method": "POST", "path": "/v1/appointments:batch", "request": "{\\"items\\": [appointment_request, ...]} (1-20 items)", "responses": {"207": "batch_result"}}\r
    ],\r
    "validation_error": "{\\"errors\\": [{\\"path\\": \\"vehicle.model_year\\", \\"check\\": \\"range\\", \\"message\\": \\"...\\"}]}"\r
  }\r
}\r
`;export{e as default};