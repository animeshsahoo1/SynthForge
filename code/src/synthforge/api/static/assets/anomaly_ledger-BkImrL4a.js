var e=`ledger_id,pack_id,config_rule_id,case_class,defect_id,entity,record_ref,record_position,field,original_value,injected_value,expected_check,notes\r
L0001,P02_retail_orders_mixed_quality,A01,anomaly,VALUE_OUTLIER,order_items,49bf4868-cc8e-466f-8887-2430cea76e0a|3,92,quantity,1,18,outlier,valid value; line_total and the total_amount of order 49bf4868-cc8e-466f-8887-2430cea76e0a recalculated\r
L0002,P02_retail_orders_mixed_quality,A01,anomaly,VALUE_OUTLIER,order_items,db529747-4fa6-4cf9-ab0d-61133ba2ef09|3,162,quantity,2,19,outlier,valid value; line_total and the total_amount of order db529747-4fa6-4cf9-ab0d-61133ba2ef09 recalculated\r
L0003,P02_retail_orders_mixed_quality,A01,anomaly,VALUE_OUTLIER,order_items,aa31825e-5d52-47bc-81e5-859568f562f5|4,173,quantity,3,19,outlier,valid value; line_total and the total_amount of order aa31825e-5d52-47bc-81e5-859568f562f5 recalculated\r
L0004,P02_retail_orders_mixed_quality,A01,anomaly,VALUE_OUTLIER,order_items,2ac75871-06da-4188-87f9-1f90decf7e07|2,177,quantity,4,19,outlier,valid value; line_total and the total_amount of order 2ac75871-06da-4188-87f9-1f90decf7e07 recalculated\r
L0005,P02_retail_orders_mixed_quality,D10,bad,ORPHAN_RECORD,customers,80cc2fba-2bc1-43f4-9a4c-ef757a288625,,,,,none,parent row removed from output; 2 orders row(s) orphaned\r
L0006,P02_retail_orders_mixed_quality,D10,bad,ORPHAN_RECORD,orders,aa91defd-29e2-4469-9557-3e074815e5d3,56,customer_id,80cc2fba-2bc1-43f4-9a4c-ef757a288625,80cc2fba-2bc1-43f4-9a4c-ef757a288625,referential_integrity,unchanged row whose parent was removed\r
L0007,P02_retail_orders_mixed_quality,D10,bad,ORPHAN_RECORD,orders,3391378d-6c18-49a8-b7ae-834761de1a3d,63,customer_id,80cc2fba-2bc1-43f4-9a4c-ef757a288625,80cc2fba-2bc1-43f4-9a4c-ef757a288625,referential_integrity,unchanged row whose parent was removed\r
L0008,P02_retail_orders_mixed_quality,D05,bad,EXCESSIVE_LENGTH,products,SZL-9569,7,product_name,Classic Toolkit,Classic Toolkit Classic Toolkit Classic Toolkit Classic Toolkit Classic Too,length,\r
L0009,P02_retail_orders_mixed_quality,D06,bad,OUT_OF_RANGE,products,XET-1867,6,unit_price,1.50,1249.99,range,\r
L0010,P02_retail_orders_mixed_quality,D01,bad,NULL_VALUE,customers,3654a7c7-df20-42f4-9143-f587745190ba,13,full_name,Felix Varga,<null>,required,\r
L0011,P02_retail_orders_mixed_quality,D02,bad,INVALID_TYPE,customers,61d0e76f-8c13-496e-96fa-d32f57e65031,12,email,noah.rivera.100012@example.test,noah.rivera.100012 at example.test,type,\r
L0012,P02_retail_orders_mixed_quality,D03,bad,ILLEGAL_CHARACTERS,customers,d06db109-2b0f-4aa2-99df-59d44e416ff9,31,full_name,Mia Hart,Mia<>art,pattern,\r
L0013,P02_retail_orders_mixed_quality,D04,bad,DUPLICATE_RECORD,customers,98d27948-527a-466c-9fa5-2635eb5d8c6d,40,,,,duplicate_record,exact copy appended at end of entity\r
L0014,P02_retail_orders_mixed_quality,D07,bad,BLANK_VALUE,loyalty_accounts,LOY-100010,10,tier,GOLD,   ,required,\r
L0015,P02_retail_orders_mixed_quality,D08,bad,OUT_OF_RANGE,loyalty_accounts,LOY-100002,2,points_balance,42570,250004,range,\r
L0016,P02_retail_orders_mixed_quality,D09,bad,BROKEN_FOREIGN_KEY,orders,0c141f74-95c7-480d-8f1e-1b0e67ad9372,38,customer_id,827a4ddd-7011-4c75-9475-f4a7845e06fc,b4572124-b5e2-4b40-b454-d4305d839b94,referential_integrity,\r
L0017,P02_retail_orders_mixed_quality,D09,bad,BROKEN_FOREIGN_KEY,orders,70cc93ab-7a85-4b71-ac2d-b370eee9df4a,43,customer_id,8103bd2f-7a93-48d3-8fca-ffd78c1ee06f,bffa397a-65d4-46e1-8c43-65dc201287b8,referential_integrity,\r
L0018,P02_retail_orders_mixed_quality,D11,bad,MALFORMED_DATE,orders,8df4eb24-2307-407d-acc4-d16c99e285ec,28,order_date,2026-06-06,2026-02-30,type,\r
L0019,P02_retail_orders_mixed_quality,D11,bad,MALFORMED_DATE,orders,c1a0a8e4-10e2-41ef-bfb8-40ff6ffecb2a,76,order_date,2026-07-12,2026-13-05,type,\r
L0020,P02_retail_orders_mixed_quality,D12,bad,INVALID_ENUM,orders,85aa0dc1-5faa-472d-8cb5-2d2849851379,5,status,CANCELLED,ON_HOLD,enum,\r
L0021,P02_retail_orders_mixed_quality,D13,bad,INCONSISTENT_FIELD_COMBINATION,orders,a9f3bcfb-da7a-4e01-888f-9f1548d2909c,49,total_amount,359.90,360.90,rule:R02,total_amount equals the sum of the order's line_total values.\r
L0022,P02_retail_orders_mixed_quality,D14,bad,INCONSISTENT_FIELD_COMBINATION,orders,f5ec9c1e-4634-4674-a39b-d1b6a3f44301,24,shipped_date,2026-07-11,<null>,rule:R03,"shipped_date is required when status is SHIPPED or DELIVERED, and empty otherwise."\r
L0023,P02_retail_orders_mixed_quality,D15,bad,INCONSISTENT_FIELD_COMBINATION,orders,f954b142-1ebe-4600-9e90-7304444a4e73,61,shipped_date,2026-06-21,2026-06-16,rule:R04,shipped_date is on or after order_date.\r
L0024,P02_retail_orders_mixed_quality,D16,bad,INVALID_TYPE,order_items,e9201c2a-ecf0-4c6b-a8f1-b5754ecd50ab|1,1,quantity,1,3.5,type,\r
L0025,P02_retail_orders_mixed_quality,D16,bad,INVALID_TYPE,order_items,c642ebeb-ceec-423b-9d43-f5610a6e9ba8|3,50,quantity,4,3.5,type,\r
L0026,P02_retail_orders_mixed_quality,D17,bad,OUT_OF_RANGE,order_items,2dfcabeb-91d1-4423-a089-92825355d95a|2,31,quantity,1,-14,range,\r
L0027,P02_retail_orders_mixed_quality,D17,bad,OUT_OF_RANGE,order_items,76d70d23-c9bb-4058-9024-dde68d6d2e29|1,34,quantity,4,24,range,\r
L0028,P02_retail_orders_mixed_quality,D17,bad,OUT_OF_RANGE,order_items,cf9f17c5-399a-4e85-9b76-adf9b04f0ba5|1,96,quantity,1,-14,range,\r
L0029,P02_retail_orders_mixed_quality,D17,bad,OUT_OF_RANGE,order_items,bec280b8-cdc9-40df-8984-537d8660a3c8|1,103,quantity,1,-13,range,\r
L0030,P02_retail_orders_mixed_quality,D18,bad,INCONSISTENT_FIELD_COMBINATION,order_items,e8a1d40d-adf0-460b-8137-81ed6b4d7deb|3,6,line_total,82.84,82.85,rule:R01,line_total equals quantity x unit_price.\r
L0031,P02_retail_orders_mixed_quality,D18,bad,INCONSISTENT_FIELD_COMBINATION,order_items,f5ec9c1e-4634-4674-a39b-d1b6a3f44301|1,54,line_total,26.57,26.58,rule:R01,line_total equals quantity x unit_price.\r
L0032,P02_retail_orders_mixed_quality,D18,bad,INCONSISTENT_FIELD_COMBINATION,order_items,055b2da2-acec-4a07-96ce-dbde2e7fe6d1|2,142,line_total,37.55,37.56,rule:R01,line_total equals quantity x unit_price.\r
L0033,P02_retail_orders_mixed_quality,D18,bad,INCONSISTENT_FIELD_COMBINATION,order_items,d56c8eea-06b0-41dd-9716-eacae6a054bc|1,143,line_total,34.80,34.81,rule:R01,line_total equals quantity x unit_price.\r
L0034,P02_retail_orders_mixed_quality,D18,bad,INCONSISTENT_FIELD_COMBINATION,order_items,540def3e-a3e2-4fc3-8d4b-8fc05abafd4d|1,187,line_total,185.04,185.05,rule:R01,line_total equals quantity x unit_price.\r
L0035,P02_retail_orders_mixed_quality,D19,bad,DUPLICATE_KEY,order_items,907c0b5d-44ce-4a5c-abb7-82e64b7289ee|4,194,,,,primary_key_unique,"copy with same key and quantity changed from 3 to 4, appended at end"\r
L0036,P02_retail_orders_mixed_quality,D19,bad,DUPLICATE_KEY,order_items,09677388-b362-40bd-86c6-4f071df0c772|2,195,,,,primary_key_unique,"copy with same key and quantity changed from 2 to 3, appended at end"\r
L0037,P02_retail_orders_mixed_quality,D20,bad,BROKEN_FOREIGN_KEY,order_items,fbaa8988-7c6f-49d3-b0f4-8a57469c7bd7|4,11,sku,LEZ-2288,MKH-9368,referential_integrity,\r
L0038,P02_retail_orders_mixed_quality,D20,bad,BROKEN_FOREIGN_KEY,order_items,0c141f74-95c7-480d-8f1e-1b0e67ad9372|4,85,sku,ZGW-9758,LMT-8592,referential_integrity,\r
`;export{e as default};