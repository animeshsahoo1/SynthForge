var e=`{\r
  "method": "POST",\r
  "path": "/v1/appointments:batch",\r
  "headers": {\r
    "Content-Type": "application/json"\r
  },\r
  "body": {\r
    "items": [\r
      {\r
        "customer_ref": "CUS-259289",\r
        "service_code": "FULL_SERVICE",\r
        "vehicle": {\r
          "plate": "LSTFN",\r
          "make": "Solano",\r
          "model_year": 2011\r
        },\r
        "start_time": "2026-12-14T12:00:00Z",\r
        "end_time": "2026-12-14T15:00:00Z",\r
        "contact_email": "eli.brandt.100@example.test",\r
        "add_ons": [\r
          "WIPER_REPLACE"\r
        ]\r
      },\r
      {\r
        "customer_ref": "CUS-369697",\r
        "service_code": "EV_BATTERY_CHECK",\r
        "vehicle": {\r
          "plate": "HZ5MBH",\r
          "make": "Kestrel",\r
          "model_year": 2024\r
        },\r
        "start_time": "2026-12-14T15:00:00Z",\r
        "end_time": "2026-12-14T16:30:00Z",\r
        "contact_email": "lena.laine.101@example.test",\r
        "add_ons": [\r
          "AIR_FILTER",\r
          "WASH"\r
        ]\r
      },\r
      {\r
        "customer_ref": "CUS-911021",\r
        "service_code": "OIL_CHANGE",\r
        "vehicle": {\r
          "plate": "YWTD8J1",\r
          "make": "Aurora",\r
          "model_year": 2013\r
        },\r
        "start_time": "2026-12-01T12:30:00Z",\r
        "end_time": "2026-12-01T12:00:00Z",\r
        "contact_email": "jonas.duarte.102@example.test",\r
        "add_ons": [\r
          "INTERIOR_CLEAN",\r
          "WASH"\r
        ],\r
        "notes": "Please call when ready."\r
      },\r
      {\r
        "customer_ref": "CUS-882711",\r
        "service_code": "BRAKE_CHECK",\r
        "vehicle": {\r
          "plate": "PC8VZ",\r
          "make": "Nordic",\r
          "model_year": 2010\r
        },\r
        "start_time": "2026-12-02T16:00:00Z",\r
        "end_time": "2026-12-02T17:00:00Z",\r
        "contact_email": "sara.kim.103@example.test",\r
        "add_ons": [\r
          "AIR_FILTER"\r
        ]\r
      },\r
      {\r
        "customer_ref": "CUS-117973",\r
        "service_code": "BRAKE_CHECK",\r
        "vehicle": {\r
          "plate": "TFN6K",\r
          "make": "Solano",\r
          "model_year": 2028\r
        },\r
        "start_time": "2026-12-12T08:00:00Z",\r
        "end_time": "2026-12-12T09:00:00Z",\r
        "contact_email": "sara.ferreira.104@example.test",\r
        "add_ons": [\r
          "WASH"\r
        ],\r
        "notes": "Car makes a noise when braking."\r
      },\r
      {\r
        "customer_ref": "CUS-200927",\r
        "service_code": "WASH_ONLY",\r
        "vehicle": {\r
          "plate": "GRU3K",\r
          "make": "Solano",\r
          "model_year": 2014\r
        },\r
        "start_time": "2026-12-14T15:30:00Z",\r
        "end_time": "2026-12-14T16:30:00Z",\r
        "contact_email": "ava.sato.105@example.test",\r
        "notes": "Car makes a noise when braking."\r
      },\r
      {\r
        "customer_ref": "CUS-425029",\r
        "service_code": "BRAKE_CHECK",\r
        "vehicle": {\r
          "plate": "6U71Y4",\r
          "make": "Nordic",\r
          "model_year": 2021\r
        },\r
        "start_time": "2026-12-05T09:00:00Z",\r
        "end_time": "2026-12-05T10:00:00Z",\r
        "contact_email": "eli.duarte.106@example.test",\r
        "add_ons": [\r
          "AIR_FILTER",\r
          "WASH"\r
        ]\r
      },\r
      {\r
        "customer_ref": "CUS-843049",\r
        "service_code": "BRAKE_CHECK",\r
        "vehicle": {\r
          "plate": "PF74YJ",\r
          "make": "Kestrel",\r
          "model_year": 2014\r
        },\r
        "start_time": "2026-12-09T08:00:00Z",\r
        "end_time": "2026-12-09T09:00:00Z",\r
        "contact_email": "mia.brandt.107@example.test",\r
        "add_ons": [\r
          "AIR_FILTER",\r
          "WASH"\r
        ],\r
        "notes": "Please call when ready."\r
      }\r
    ]\r
  }\r
}\r
`;export{e as default};