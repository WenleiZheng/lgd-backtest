select * from {{ ref('fct_defaults') }} where charge_off_date < approval_date
