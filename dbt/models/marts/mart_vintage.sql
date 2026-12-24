select
    approval_fy,
    count(*) filter (where loan_status not in ('cancelled', 'undisbursed')) as booked_loans,
    count(*) filter (where is_default) as defaults,
    count(*) filter (where is_default) / nullif(count(*) filter (where loan_status not in ('cancelled', 'undisbursed')), 0) as default_rate,
    count(*) filter (where loan_status = 'undisclosed') / nullif(count(*) filter (where loan_status not in ('cancelled', 'undisbursed')), 0) as unresolved_share,
    avg(least(charge_off_amount / nullif(gross_approval, 0), 1.0)) filter (where is_default and charge_off_amount > 0) as mean_severity
from {{ ref('int_loan_features') }}
group by approval_fy
