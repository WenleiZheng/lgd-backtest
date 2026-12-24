select * from {{ ref('fct_defaults') }} where severity <= 0 or severity > 1
