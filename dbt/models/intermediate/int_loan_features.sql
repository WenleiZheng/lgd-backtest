-- Outcome plus the features known on the day of approval. Anything that happens
-- later (secondary-market sale, payoff date, current lender) is left out.
select
    loan_key,
    approval_date,
    approval_fy,
    loan_status,
    charge_off_date,
    loan_status = 'charged_off' as is_default,
    loan_status in ('charged_off', 'paid_in_full') as is_resolved,
    gross_approval,
    charge_off_amount,
    term_months,
    case
        when term_months is null then 'unknown'
        when term_months <= 36 then '000-036'
        when term_months <= 84 then '037-084'
        when term_months <= 120 then '085-120'
        else '121+'
    end as term_band,
    case
        when gross_approval <= 25000 then 'a_le_25k'
        when gross_approval <= 100000 then 'b_25k_100k'
        when gross_approval <= 350000 then 'c_100k_350k'
        else 'd_gt_350k'
    end as size_band,
    guaranteed_approval / nullif(gross_approval, 0) as guarantee_share,
    coalesce(naics2, 'unknown') as sector,
    coalesce(business_type, 'unknown') as business_type,
    -- the recorded categories changed over the years; collapse to what is stable
    case
        when business_age ilike 'startup%' or business_age ilike 'new%' then 'new'
        when business_age ilike 'change of ownership%' then 'ownership_change'
        when business_age ilike 'existing%' or business_age ilike 'less than%' then 'existing'
        else 'unknown'
    end as business_age_group,
    coalesce(processing_method, 'unknown') as processing_method,
    coalesce(revolver_flag, 'unknown') as revolver_flag,
    coalesce(collateral_flag, 'unknown') as collateral_flag,
    coalesce(project_state, 'unknown') as project_state
from {{ ref('stg_loans') }}
