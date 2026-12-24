-- Charged-off loans with a usable date and amount. Severity is the gross
-- charge-off over the approved amount, capped at 1; the cap is flagged.
select
    *,
    least(charge_off_amount / gross_approval, 1.0) as severity,
    charge_off_amount > gross_approval as severity_capped,
    date_diff('month', approval_date, charge_off_date) as months_to_charge_off
from {{ ref('int_loan_features') }}
where is_default
    and charge_off_date is not null
    and charge_off_amount > 0
    and gross_approval > 0
