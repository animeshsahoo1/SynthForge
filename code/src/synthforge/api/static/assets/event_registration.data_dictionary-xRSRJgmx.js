var e=`field_name,data_type,required,unique,min_length,max_length,min_value,max_value,pattern,allowed_values,array_min_items,array_max_items,csv_delimiter,default,rules,description\r
registration_id,string,true,true,,,,,^REG-[0-9]{6}$,,,,,,,Form submission key.\r
first_name,string,true,false,1,40,,,^[A-Za-z][A-Za-z .'-]*$,,,,,,,"Given name. Letters, spaces, apostrophes, dots, hyphens."\r
last_name,string,true,false,1,40,,,^[A-Za-z][A-Za-z .'-]*$,,,,,,,Family name. Same character rules as first_name.\r
email,email,true,true,,100,,,,,,,,,,Fictional address on a reserved domain (example.test).\r
phone,string,false,false,,,,,^\\+1-555-01[0-9]{2}$,,,,,,,"Optional. Fictional numbers only, in the reserved +1-555-0100 to +1-555-0199 range."\r
date_of_birth,date,true,false,,,1940-01-01,2010-12-31,,,,,,,R03,Attendee must be at least 16 on event_date (rule R03).\r
attendee_type,category,true,false,,,,,,STUDENT|PROFESSIONAL|SPEAKER,,,,,"R01, R02",Drives rules R01 and R02.\r
company,string,false,false,1,80,,,,,,,,,R01,Required for PROFESSIONAL and SPEAKER (rule R01).\r
student_id,string,false,false,,,,,^STU-[0-9]{5}$,,,,,,R02,"Required for STUDENT, empty otherwise (rule R02)."\r
website,url,false,false,,120,,,,,,,,,,Optional personal or company site (reserved domains only).\r
sessions,array,true,false,,,,,,S1|S2|S3|S4|S5|S6,1,3,|,,,"Chosen sessions, 1 to 3. In CSV, values are separated by | (e.g. S1|S4)."\r
dietary_requirement,category,false,false,,,,,,NONE|VEGETARIAN|VEGAN|HALAL|KOSHER|GLUTEN_FREE,,,,NONE,,Optional meal preference.\r
consent_marketing,boolean,true,false,,,,,,,,,,,,true or false.\r
comments,text,false,false,,500,,,,,,,,,,"Free text, at most 500 characters."\r
submitted_at,timestamp,true,false,,,2026-09-01T00:00:00Z,2026-12-10T23:59:59Z,,,,,,,R04,When the form was submitted (UTC). On or before event_date (rule R04).\r
event_date,date,true,false,,,2026-12-01,2026-12-31,,,,,,,"R03, R04",Date of the event being registered for.\r
`;export{e as default};