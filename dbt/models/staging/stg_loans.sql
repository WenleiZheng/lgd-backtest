-- One row per 7(a) loan as published. Borrower and lender names and addresses are
-- never selected: the analysis does not need them.
with raw as (
    select *
    from read_csv('{{ var("raw_glob") }}', header = true, all_varchar = true, union_by_name = true)
)

select
    row_number() over () as loan_key,  -- the source has no loan identifier
    cast(AsOfDate as date) as as_of_date,
    cast(ApprovalDate as date) as approval_date,
    cast(ApprovalFY as integer) as approval_fy,
    case replace(trim(LoanStatus), ' ', '')
        when 'PIF' then 'paid_in_full'
        when 'CHGOFF' then 'charged_off'
        when 'CANCLD' then 'cancelled'
        when 'COMMIT' then 'undisbursed'
        when 'EXEMPT' then 'undisclosed'
    end as loan_status,
    try_cast(ChargeOffDate as date) as charge_off_date,
    try_cast(GrossApproval as double) as gross_approval,
    try_cast(SBAGuaranteedApproval as double) as guaranteed_approval,
    try_cast(GrossChargeOffAmount as double) as charge_off_amount,
    try_cast(try_cast(TermInMonths as double) as integer) as term_months,
    substr(NaicsCode, 1, 2) as naics2,
    BusinessType as business_type,
    BusinessAge as business_age,
    ProcessingMethod as processing_method,
    RevolverStatus as revolver_flag,
    CollateralInd as collateral_flag,
    ProjectState as project_state
from raw
