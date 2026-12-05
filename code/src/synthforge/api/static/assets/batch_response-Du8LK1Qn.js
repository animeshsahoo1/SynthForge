var e=`{\r
  "status": 207,\r
  "headers": {\r
    "Content-Type": "application/json"\r
  },\r
  "body": {\r
    "results": [\r
      {\r
        "index": 0,\r
        "status": 201,\r
        "appointment_id": "44093f3e-059f-40a4-a120-ca2fc091d982"\r
      },\r
      {\r
        "index": 1,\r
        "status": 201,\r
        "appointment_id": "fca6b7bc-3af3-4917-bea4-46b647c5aadf"\r
      },\r
      {\r
        "index": 2,\r
        "status": 422,\r
        "errors": [\r
          {\r
            "path": "end_time",\r
            "check": "rule",\r
            "rule_id": "R01",\r
            "message": "end_time is after start_time."\r
          }\r
        ]\r
      },\r
      {\r
        "index": 3,\r
        "status": 201,\r
        "appointment_id": "b2c96a9b-f416-4f73-9586-0b389c8f91bb"\r
      },\r
      {\r
        "index": 4,\r
        "status": 422,\r
        "errors": [\r
          {\r
            "path": "vehicle.model_year",\r
            "check": "range",\r
            "message": "2028 outside 1990-2027"\r
          }\r
        ]\r
      },\r
      {\r
        "index": 5,\r
        "status": 422,\r
        "errors": [\r
          {\r
            "path": "service_code",\r
            "check": "enum",\r
            "message": "'WASH_ONLY' not in allowed values"\r
          }\r
        ]\r
      },\r
      {\r
        "index": 6,\r
        "status": 201,\r
        "appointment_id": "4e1d46a1-7e18-447f-936d-495834979c2b"\r
      },\r
      {\r
        "index": 7,\r
        "status": 201,\r
        "appointment_id": "c7ac4445-d41c-405e-95bd-ee995e679684"\r
      }\r
    ]\r
  }\r
}\r
`;export{e as default};