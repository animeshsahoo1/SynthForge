var e=`case_id,endpoint,case_class,expected_status,expected_errors,config_rule_ids\r
API-001,POST /v1/appointments,invalid,422,notes:length,D07\r
API-002,POST /v1/appointments,valid,201,,\r
API-003,POST /v1/appointments,valid,201,,\r
API-004,POST /v1/appointments,valid,201,,\r
API-005,POST /v1/appointments,invalid,422,service_code:enum,D05\r
API-006,POST /v1/appointments,valid,201,,\r
API-007,POST /v1/appointments,valid,201,,\r
API-008,POST /v1/appointments,invalid,422,vehicle.plate:pattern,D06\r
API-009,POST /v1/appointments,invalid,422,vehicle.make:required,D02\r
API-010,POST /v1/appointments,invalid,422,add_ons:array_size,D11\r
API-011,POST /v1/appointments,invalid,422,contact_email:type,D12\r
API-012,POST /v1/appointments,valid,201,,\r
API-013,POST /v1/appointments,invalid,422,end_time:rule:R01,D09\r
API-014,POST /v1/appointments,invalid,422,end_time:rule:R02,D10\r
API-015,POST /v1/appointments,invalid,422,vehicle.model_year:range,D04\r
API-016,POST /v1/appointments,valid,201,,\r
API-017,POST /v1/appointments,invalid,422,customer_ref:required,D01\r
API-018,POST /v1/appointments,invalid,422,vehicle.model_year:type,D03\r
API-019,POST /v1/appointments,invalid,422,start_time:type,D08\r
API-020,POST /v1/appointments,valid,201,,\r
BATCH-01#0,POST /v1/appointments:batch,valid,201,,\r
BATCH-01#1,POST /v1/appointments:batch,valid,201,,\r
BATCH-01#2,POST /v1/appointments:batch,invalid,422,end_time:rule:R01,B03\r
BATCH-01#3,POST /v1/appointments:batch,valid,201,,\r
BATCH-01#4,POST /v1/appointments:batch,invalid,422,vehicle.model_year:range,B02\r
BATCH-01#5,POST /v1/appointments:batch,invalid,422,service_code:enum,B01\r
BATCH-01#6,POST /v1/appointments:batch,valid,201,,\r
BATCH-01#7,POST /v1/appointments:batch,valid,201,,\r
RSP-001,response contract: AppointmentCreated,valid,conforms,,\r
RSP-002,response contract: AppointmentCreated,valid,conforms,,\r
RSP-003,response contract: AppointmentCreated,invalid,violates,appointment_id:required,R01\r
RSP-004,response contract: AppointmentCreated,invalid,violates,status:enum,R02\r
`;export{e as default};