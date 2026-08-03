# Biplous Payroll

Standalone Frappe HR v16 payroll app for Biplous. It keeps the standard Salary
Slip and Salary Structure workflow while adding attendance-driven calculations,
optional mid-month salary advances, an HR-approved end-month adjustment batch,
Uganda resident/non-resident PAYE, NSSF, September Local Service Tax,
employee-specific daily allowances, approved attendance exceptions and loans
repaid over 1–12 monthly cycles.

The app is independent of `biplous_payroll_cloud` and does not import or call it.

## Implemented rules

- Monthly Basic Salary comes from the submitted Salary Structure Assignment.
- Standard divisor: 26 working days and 8 hours per day.
- Food and Transport use separate rates stored on each Employee and are earned
  once per date with at least one valid Employee Checkin.
- Physical Workdays count distinct valid Employee Checkin dates. Total Worked
  Hours use the first physical punch through the last physical punch each day.
- Mid-month salary advances are enabled by default. The system calculates a
  suggested advance, HR can edit the approved amount in draft, and only a
  paid advance from a submitted batch is deducted from the month-end Salary
  Slip. Payment references and the linked Salary Slip remain visible for audit.
- The suggested mid-month advance uses the direct formula
  `40% × (Basic + Food Allowance + Transport Allowance) − ((Food Allowance + Transport Allowance) ÷ 2)`.
  Paid allowance days default to 24 and can be edited by HR for each employee
  in the draft batch. The final approved amount remains editable. Only a paid
  advance from a submitted batch is deducted from the final Salary Slip.
- Weekday overtime after the assigned shift end is calculated at 1.5x.
- Saturday overtime after the configured checkout threshold is paid at 2x.
- Sunday and public-holiday overtime also starts after the applicable shift
  checkout and is paid at 2x.
- At month-end, calculated overtime is copied into a Monthly Payroll
  Adjustment. HR can approve, reduce or remove those minutes before submission;
  the submitted approved minutes drive the Salary Slip.
- Food and Transport are calculated automatically from physical workdays. The
  adjustment batch suggests their total as Allowance Already Paid because the
  supplied payroll settles those allowances separately. HR can edit the amount.
- Commission, Special Transport and Payment in Lieu are entered by HR in the
  adjustment batch. They are included in gross taxable/NSSF pay.
- Overtime and late arrival use exact completed minutes.
- The Excel-matching late grace is zero minutes.
- Submitted Biplous Attendance Exceptions can approve late arrival, early
  departure or an overtime override.
- Only submitted HR-approved leave is paid.
- Absence is deducted from Basic. Approved paid leave is added using its
  matching leave earning, as shown in the supplied payroll.
- Annual Leave Pay is `(Basic / 26 × AL) + (50,000 / 21 × AL)`.
- Employee NSSF is 5% and employer NSSF is calculated at 10% for reporting.
- PAYE uses separate official resident and non-resident monthly bands.
- Annual LST uses the official income bands and is deducted once in September.
- Employee loans use 1–12 cycles. The monthly instalment is
  `original amount / cycles`; the final cycle clears the rounding balance.
- Salary Advances can be entered with ERPNext Additional Salary using the
  `Salary Advance` deduction component.

## Main records

- **Biplous Payroll Settings** – company, leave mappings and calculation rules.
- **Biplous Mid Month Payroll** – generated salary-advance batch for the 15th;
  HR edits Approved Advance values before submission.
- **Biplous Monthly Payroll Adjustment** – generated end-month review batch;
  HR approves overtime and allowance workdays per employee, edits allowances
  already paid, commission, special transport and payment-in-lieu days,
  refreshes all end-month amounts from current checkins, and creates all draft
  Salary Slips through one approved batch.
- **Biplous Employee Loan** – loan amount, cycle count and balance.
- **Biplous Employee Commission** – dated, submitted commission earning that
  is included automatically in the matching Salary Slip and linked when paid.
- **Biplous Loan Repayment** – generated from submitted monthly Salary Slips.
- **Biplous Attendance Exception** – HR-approved late/early/OT exception.
- **Biplous Mid Month Payroll Report** – mid-month employee payment report.
- **Biplous Monthly Payroll Report** – submitted Salary Slip report showing
  first/last punches, physical days, worked hours, overtime hours, advances
  and end-month amounts.
- **Biplous Daily Attendance Report** – employee-by-employee daily audit of
  effective Shift Assignment, scheduled start/end, first/last punch, late and
  early minutes, overtime, incomplete logs, Attendance status and shift
  mismatches. Payroll calculations use the dated Shift Assignment ahead of
  stale Checkin shift metadata.
- **Biplous Bank Payroll Report** – submitted month-end net-pay reconciliation
  grouped for Standard Chartered, Centenary, or bank details needing review.
- **Biplous NSSF Contribution Report** – employee NSSF number, NSSF gross,
  employee contribution, employer contribution and combined monthly liability.
- **Biplous Salary Slip** – print format showing physical attendance, worked
  hours, first/last punches and overtime instead of the standard scheduled-day figure. It shows
  Total Month Pay before the Salary Advance deduction and End-Month Pay.

## Important operating assumptions

1. Employee Checkins must be synced before generating monthly adjustments or
   Salary Slips. The direct mid-month advance itself does not depend on
   attendance, but its audit columns show the available punch information.
2. HRMS Auto Attendance must be processed before monthly Salary Slips so
   Absent and On Leave statuses are available.
3. Use dated Shift Assignments when changing an employee's shift. A Shift
   Assignment overrides Default Shift for its effective dates.
4. Each paid leave type in Payroll Settings must point to the matching HRMS
   Leave Type.
5. Incomplete days with only one punch earn daily allowances but do not produce
   overtime or an early-departure deduction; they are flagged in the Salary
   Slip's hidden calculation metrics for review.
6. Configure Salary Component accounts before posting a Payroll Entry to the
   General Ledger.

## Workflow

1. Install the app and migrate.
2. Open **Biplous Payroll Settings** and select the company.
3. Map the six approved Leave Types.
4. Click **Setup Components and Structure**.
5. Submit a Salary Structure Assignment for each employee using
   `Biplous Monthly Payroll` and the employee's monthly Basic Salary.
6. Set Food, Transport, tax residency, NSSF and LST fields on each Employee.
7. On the 15th, create a Biplous Mid Month Payroll, generate the suggested
   advances, edit the Approved Advance values, review, and submit.
8. At month-end, sync all checkins and run Auto Attendance.
9. Create **Biplous Monthly Payroll Adjustment**, click **Generate Employees**,
   review calculated versus approved overtime, edit **Approved Allowance
   Workdays** and allowances already paid, enter commission/special
   transport/payment-in-lieu days, then click **Refresh Checkins &
   Recalculate** and submit it.
10. Click **Create End-Month Salary Slips** on the submitted adjustment. The
    linked Payroll Entry creates draft slips together for all included employees.
11. Review and submit the Salary Slips. Submitted approved advances are deducted
   automatically. Loan repayments are recorded on submit;
   cancelling a slip reverses its repayment.
12. Open **Biplous NSSF Contribution Report** and **Biplous Bank Payroll
    Report** for statutory and bank-payment review.

## Payroll review

This software implements the rules supplied for Biplous and the referenced
Uganda statutory bands. Payroll administrators remain responsible for reviewing
current URA, NSSF and local-authority requirements before each production run.

## Overtime eligibility

Each Employee has an **Eligible for Overtime Pay** checkbox. It is enabled by
default. When disabled, calculated extra hours remain visible for audit, but
Normal, Weekend and Holiday Overtime earnings are all zero.

## Simple mid-month advance

The suggested mid-month advance is:

`Total Money = Basic + (days × daily food) + (days × daily transport)`

`Mid Pay = 40% of Total Money − ((Food Allowance + Transport Allowance) ÷ 2)`

The percentage and allowance days remain configurable in Biplous Payroll
Settings. Attendance, overtime, leave and deduction values remain visible in
the mid-month report but do not change the suggested advance.

Version 0.1.12 fixed Mid-Month Payroll employee generation so the calculated
Total Month Pay is always supplied to the report row. Version 0.1.13 retains
that fix and adds the daily attendance audit and effective Shift Assignment
priority used by payroll late-time calculations. Version 0.1.14 makes the
daily attendance audit include every stored Employee Checkin, including
checkins excluded from Auto Attendance or not yet linked to Attendance. This
prevents a valid IN/OUT pair from appearing incomplete merely because one
punch was left unmapped. Version 0.1.15 adds the revised total-money mid-pay
formula, bulk end-month Salary Slip generation through Payroll Entry,
end-month preview totals and the NSSF contribution report. Version 0.1.16
makes old monthly adjustment drafts submission-safe, adds editable allowance
workdays per employee, and adds explicit checkin refresh actions to draft
adjustments and Biplous Salary Slips. Version 0.1.17 makes the
allowance-workday database backfill safe when upgrading from a site that does
not yet have the new child table column. Version 0.1.18 adds a company Payroll
Payable Account setting and supplies it automatically when creating the
end-month Payroll Entry.
Version 0.1.19 makes Salary Slips, monthly payroll previews and mid-month audit
columns use the same complete stored-checkin scope as the Biplous Daily
Attendance Report. Version 0.1.20 adds a separate employee commission register
with automatic monthly Salary Slip inclusion, payment linking and cancellation
reversal. Version 0.1.21 adds a consolidated Biplous Payroll workspace,
Frappe v16 workspace sidebar, a B-branded home-screen desktop icon, and direct
access to biometric check-ins, attendance records and shift management.
Version 0.1.22 replaces the unsafe custom Frappe v16 sidebar icon with the
supported Apps Page registration and removes the v0.1.21 records during migrate.
Version 0.1.23 uses the Frappe v16 `/desk/biplous-payroll` workspace route.
Version 0.1.24 adds a permanent B-branded top-bar shortcut and makes Biplous
Payroll the default landing app for HR Managers and System Managers.
Version 0.1.25 reorganizes the Biplous workspace into responsive native Frappe
cards for payroll, payments, biometrics, shifts, reports and setup.
Version 0.1.26 fixes late-arrival deductions to always use the company formula
`(Basic Salary / 26 / 8 / 60) * Late Minutes`, independently of the editable
standard-working-days setting.
Version 0.1.27 locks all salary-rate calculations to 26 working days and 8
hours per day, including absence, overtime, paid leave, annual leave, payment
in lieu and late arrival. Migration also resets and locks these settings.
