var e=`openapi: 3.0.3\r
info:\r
  title: Vehicle service appointments API (fictional)\r
  version: 1.0.0\r
  description: >\r
    Fictional API contract for the UC08 SynthForge challenge. The same contract is\r
    given in appointments.canonical.json. Rules R01 (end_time after start_time) and\r
    R02 (at most 240 minutes) cannot be expressed in OpenAPI and are listed as x-rules.\r
servers:\r
  - url: https://api.example.test\r
paths:\r
  /v1/appointments:\r
    post:\r
      summary: Book one appointment\r
      requestBody:\r
        required: true\r
        content:\r
          application/json:\r
            schema:\r
              $ref: '#/components/schemas/AppointmentRequest'\r
      responses:\r
        '201':\r
          description: Booked\r
          content:\r
            application/json:\r
              schema:\r
                $ref: '#/components/schemas/AppointmentCreated'\r
        '422':\r
          description: Request failed validation\r
          content:\r
            application/json:\r
              schema:\r
                $ref: '#/components/schemas/ValidationError'\r
  /v1/appointments:batch:\r
    post:\r
      summary: Book up to 20 appointments in one call\r
      requestBody:\r
        required: true\r
        content:\r
          application/json:\r
            schema:\r
              type: object\r
              required: [items]\r
              properties:\r
                items:\r
                  type: array\r
                  minItems: 1\r
                  maxItems: 20\r
                  items:\r
                    $ref: '#/components/schemas/AppointmentRequest'\r
      responses:\r
        '207':\r
          description: Per-item results; valid items are booked, invalid items are rejected\r
          content:\r
            application/json:\r
              schema:\r
                $ref: '#/components/schemas/BatchResult'\r
components:\r
  schemas:\r
    AppointmentRequest:\r
      type: object\r
      required: [customer_ref, service_code, vehicle, start_time, end_time, contact_email]\r
      properties:\r
        customer_ref:\r
          type: string\r
          pattern: '^CUS-[0-9]{6}$'\r
        service_code:\r
          type: string\r
          enum: [OIL_CHANGE, TYRE_ROTATION, BRAKE_CHECK, FULL_SERVICE, EV_BATTERY_CHECK]\r
        vehicle:\r
          type: object\r
          required: [plate, make, model_year]\r
          properties:\r
            plate:\r
              type: string\r
              pattern: '^[A-Z0-9]{2,8}$'\r
            make:\r
              type: string\r
              minLength: 1\r
              maxLength: 30\r
            model_year:\r
              type: integer\r
              minimum: 1990\r
              maximum: 2027\r
        start_time:\r
          type: string\r
          format: date-time\r
        end_time:\r
          type: string\r
          format: date-time\r
        contact_email:\r
          type: string\r
          format: email\r
          maxLength: 100\r
        add_ons:\r
          type: array\r
          maxItems: 4\r
          items:\r
            type: string\r
            enum: [WASH, INTERIOR_CLEAN, WIPER_REPLACE, AIR_FILTER]\r
        notes:\r
          type: string\r
          maxLength: 300\r
      x-rules:\r
        - id: R01\r
          rule: end_time > start_time\r
        - id: R02\r
          rule: end_time - start_time <= 240 minutes\r
    AppointmentCreated:\r
      type: object\r
      required: [appointment_id, status, customer_ref, service_code, start_time, end_time]\r
      properties:\r
        appointment_id:\r
          type: string\r
          format: uuid\r
        status:\r
          type: string\r
          enum: [CONFIRMED, WAITLISTED]\r
        customer_ref:\r
          type: string\r
          pattern: '^CUS-[0-9]{6}$'\r
        service_code:\r
          type: string\r
          enum: [OIL_CHANGE, TYRE_ROTATION, BRAKE_CHECK, FULL_SERVICE, EV_BATTERY_CHECK]\r
        start_time:\r
          type: string\r
          format: date-time\r
        end_time:\r
          type: string\r
          format: date-time\r
    ValidationError:\r
      type: object\r
      required: [errors]\r
      properties:\r
        errors:\r
          type: array\r
          items:\r
            type: object\r
            required: [path, check, message]\r
            properties:\r
              path:\r
                type: string\r
                example: vehicle.model_year\r
              check:\r
                type: string\r
                enum: [required, type, range, length, pattern, enum, array_size, rule]\r
              rule_id:\r
                type: string\r
                example: R01\r
              message:\r
                type: string\r
    BatchResult:\r
      type: object\r
      required: [results]\r
      properties:\r
        results:\r
          type: array\r
          items:\r
            type: object\r
            required: [index, status]\r
            properties:\r
              index:\r
                type: integer\r
              status:\r
                type: integer\r
                enum: [201, 422]\r
              appointment_id:\r
                type: string\r
                format: uuid\r
              errors:\r
                $ref: '#/components/schemas/ValidationError/properties/errors'\r
`;export{e as default};