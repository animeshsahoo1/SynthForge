var e=`ledger_id,pack_id,config_rule_id,case_class,defect_id,entity,record_ref,record_position,field,original_value,injected_value,expected_check,notes\r
L0001,P04_appointments_api_negative,D07,bad,EXCESSIVE_LENGTH,appointment_request,API-001,API-001,notes,<absent>,Please check the tyre pressure as well. Please check the tyre pressure as well. Please check the tyre pressure as well. Please check the tyre pressure as well. Please check the tyre pressure as well. Please check the tyre pressure as well. Please check the tyre pressure as well. Please check the tyre,length,\r
L0002,P04_appointments_api_negative,D05,bad,INVALID_ENUM,appointment_request,API-005,API-005,service_code,TYRE_ROTATION,TIRE_ROTATION,enum,\r
L0003,P04_appointments_api_negative,D06,bad,ILLEGAL_CHARACTERS,appointment_request,API-008,API-008,vehicle.plate,5ZTBW,5-#BW,pattern,\r
L0004,P04_appointments_api_negative,D02,bad,NULL_VALUE,appointment_request,API-009,API-009,vehicle.make,Kestrel,<null>,required,\r
L0005,P04_appointments_api_negative,D11,bad,OUT_OF_RANGE,appointment_request,API-010,API-010,add_ons,"[""WIPER_REPLACE""]","[""WASH"", ""INTERIOR_CLEAN"", ""WIPER_REPLACE"", ""AIR_FILTER"", ""WASH""]",array_size,\r
L0006,P04_appointments_api_negative,D12,bad,INVALID_TYPE,appointment_request,API-011,API-011,contact_email,leo.novak.11@example.test,leo.novak.11 at example.test,type,\r
L0007,P04_appointments_api_negative,D09,bad,INCONSISTENT_FIELD_COMBINATION,appointment_request,API-013,API-013,end_time,2026-12-14T15:15:00Z,2026-12-14T14:00:00Z,rule:R01,end_time is after start_time.\r
L0008,P04_appointments_api_negative,D10,bad,INCONSISTENT_FIELD_COMBINATION,appointment_request,API-014,API-014,end_time,2026-12-14T13:30:00Z,2026-12-14T17:30:00Z,rule:R02,An appointment lasts at most 240 minutes.\r
L0009,P04_appointments_api_negative,D04,bad,OUT_OF_RANGE,appointment_request,API-015,API-015,vehicle.model_year,2022,1981,range,\r
L0010,P04_appointments_api_negative,D01,bad,MISSING_FIELD,appointment_request,API-017,API-017,customer_ref,CUS-707607,<absent>,required,\r
L0011,P04_appointments_api_negative,D03,bad,INVALID_TYPE,appointment_request,API-018,API-018,vehicle.model_year,2018,2018a,type,\r
L0012,P04_appointments_api_negative,D08,bad,MALFORMED_DATE,appointment_request,API-019,API-019,start_time,2026-12-04T08:00:00Z,2026-11-24 25:61:00,type,\r
L0013,P04_appointments_api_negative,B03,bad,INCONSISTENT_FIELD_COMBINATION,appointment_request,BATCH-01#2,BATCH-01#2,end_time,2026-12-01T13:00:00Z,2026-12-01T12:00:00Z,rule:R01,end_time is after start_time.\r
L0014,P04_appointments_api_negative,B02,bad,OUT_OF_RANGE,appointment_request,BATCH-01#4,BATCH-01#4,vehicle.model_year,2012,2028,range,\r
L0015,P04_appointments_api_negative,B01,bad,INVALID_ENUM,appointment_request,BATCH-01#5,BATCH-01#5,service_code,BRAKE_CHECK,WASH_ONLY,enum,\r
L0016,P04_appointments_api_negative,R01,bad,MISSING_FIELD,appointment_created,RSP-003,RSP-003,appointment_id,90981345-2dbb-4063-8add-49a975ef22e8,<absent>,required,response does not match the AppointmentCreated contract\r
L0017,P04_appointments_api_negative,R02,bad,INVALID_ENUM,appointment_created,RSP-004,RSP-004,status,CONFIRMED,PENDING,enum,response does not match the AppointmentCreated contract\r
`;export{e as default};