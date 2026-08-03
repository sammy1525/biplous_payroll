from calendar import monthrange
from datetime import date

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from biplous_payroll.biplous_payroll.doctype.biplous_mid_month_payroll.biplous_mid_month_payroll import (
    _employee_basic,
)
from biplous_payroll.payroll_engine import (
    calculate_employee_payroll,
    calculate_mid_month_payroll,
)


class BiplousMonthlyPayrollAdjustment(Document):
    def validate(self):
        month = getdate(self.payroll_month)
        self.payroll_month = date(month.year, month.month, 1)

        duplicate = frappe.db.exists(
            "Biplous Monthly Payroll Adjustment",
            {
                "company": self.company,
                "payroll_month": self.payroll_month,
                "docstatus": ["<", 2],
                "name": ["!=", self.name],
            },
        )
        if duplicate:
            frappe.throw(
                _(
                    "A Monthly Payroll Adjustment already exists for this "
                    "company and month."
                )
            )

        self.total_employees = len(self.employees)
        self.total_commission = 0
        self.total_allowance_already_paid = 0
        seen_employees = set()
        for row in self.employees:
            if row.get("approved_workdays") is None:
                row.approved_workdays = row.get("physical_workdays") or 0
            if row.employee in seen_employees:
                frappe.throw(
                    _("Employee {0} appears more than once.").format(
                        row.employee
                    )
                )
            seen_employees.add(row.employee)
            for fieldname in (
                "approved_workdays",
                "approved_normal_overtime_minutes",
                "approved_weekend_overtime_minutes",
                "approved_holiday_overtime_minutes",
                "commission",
                "special_transport",
                "payment_in_lieu_days",
                "allowance_already_paid",
            ):
                if flt(row.get(fieldname)) < 0:
                    frappe.throw(
                        _("{0} cannot be negative for employee {1}.").format(
                            fieldname.replace("_", " ").title(),
                            row.employee,
                        )
                    )
            self.total_commission += flt(
                row.get("calculated_commission")
                if row.get("calculated_commission") is not None
                else row.get("commission")
            )
            self.total_allowance_already_paid += flt(
                row.allowance_already_paid
            )
        self._update_summary_totals()

    def before_submit(self):
        if not self.employees:
            frappe.throw(
                _("Generate and review employee adjustments before submission.")
            )
        start_date, end_date = self._payroll_dates()
        for row in self.employees:
            self._apply_end_month_calculation(
                row,
                start_date,
                end_date,
            )
        self._update_summary_totals()

    def _update_summary_totals(self):
        self.total_gross_earnings = sum(
            flt(row.get("gross_earnings")) for row in self.employees
        )
        self.total_deductions = sum(
            flt(row.get("total_deductions")) for row in self.employees
        )
        self.total_net_pay = sum(
            flt(row.get("end_month_pay")) for row in self.employees
        )
        self.total_employee_nssf = sum(
            flt(row.get("employee_nssf")) for row in self.employees
        )
        self.total_employer_nssf = sum(
            flt(row.get("employer_nssf")) for row in self.employees
        )
        self.total_nssf_payable = (
            self.total_employee_nssf + self.total_employer_nssf
        )

    @frappe.whitelist()
    def generate_employees(self):
        if self.docstatus != 0:
            frappe.throw(
                _("Only a draft Monthly Payroll Adjustment can be regenerated.")
            )
        if not self.company or not self.payroll_month:
            frappe.throw(_("Select Company and Payroll Month first."))

        settings = frappe.get_cached_doc("Biplous Payroll Settings")
        month = getdate(self.payroll_month)
        start_date = date(month.year, month.month, 1)
        end_date = date(
            month.year,
            month.month,
            monthrange(month.year, month.month)[1],
        )
        self.set("employees", [])
        skipped = []
        employees = frappe.get_all(
            "Employee",
            filters={"company": self.company, "status": "Active"},
            fields=["name", "employee_name"],
            order_by="employee_name asc",
            limit_page_length=0,
        )
        for employee in employees:
            basic = _employee_basic(employee.name, end_date)
            if basic <= 0:
                skipped.append(employee.name)
                continue
            calculation = calculate_mid_month_payroll(
                employee.name,
                start_date,
                end_date,
                basic,
                settings,
            )
            metrics = calculation["metrics"]
            normal_minutes = int(
                flt(metrics.get("normal_overtime_minutes"))
            )
            weekend_minutes = int(
                flt(metrics.get("weekend_overtime_minutes"))
            )
            holiday_minutes = int(
                flt(metrics.get("holiday_overtime_minutes"))
            )
            allowance_paid = flt(calculation["food_allowance"]) + flt(
                calculation["transport_allowance"]
            )
            row = self.append(
                "employees",
                {
                    "employee": employee.name,
                    "employee_name": employee.employee_name,
                    "basic_salary": basic,
                    "physical_workdays": metrics.get("physical_workdays"),
                    "approved_workdays": metrics.get(
                        "physical_workdays"
                    ),
                    "calculated_normal_overtime_minutes": normal_minutes,
                    "approved_normal_overtime_minutes": normal_minutes,
                    "calculated_weekend_overtime_minutes": weekend_minutes,
                    "approved_weekend_overtime_minutes": weekend_minutes,
                    "calculated_holiday_overtime_minutes": holiday_minutes,
                    "approved_holiday_overtime_minutes": holiday_minutes,
                    "calculated_food_allowance": calculation[
                        "food_allowance"
                    ],
                    "calculated_transport_allowance": calculation[
                        "transport_allowance"
                    ],
                    "suggested_allowance_already_paid": allowance_paid,
                    "allowance_already_paid": allowance_paid,
                },
            )
            self._apply_end_month_calculation(
                row,
                start_date,
                end_date,
            )

        self.save(ignore_permissions=True)
        return {
            "employees": len(self.employees),
            "skipped_without_salary_assignment": skipped,
            "gross_earnings": self.total_gross_earnings,
            "total_deductions": self.total_deductions,
            "net_pay": self.total_net_pay,
        }

    @frappe.whitelist()
    def recalculate_end_month_pay(self):
        if self.docstatus != 0:
            frappe.throw(
                _("Only a draft Monthly Payroll Adjustment can be recalculated.")
            )
        if not self.employees:
            frappe.throw(_("Generate Employees first."))

        start_date, end_date = self._payroll_dates()
        for row in self.employees:
            self._apply_end_month_calculation(
                row,
                start_date,
                end_date,
            )
        self.save(ignore_permissions=True)
        return {
            "employees": len(self.employees),
            "gross_earnings": self.total_gross_earnings,
            "total_deductions": self.total_deductions,
            "net_pay": self.total_net_pay,
            "nssf_payable": self.total_nssf_payable,
        }

    def _apply_end_month_calculation(
        self,
        row,
        start_date,
        end_date,
    ):
        old_physical_workdays = flt(row.get("physical_workdays"))
        approved_workdays_were_calculated = (
            row.get("approved_workdays") is None
            or abs(
                flt(row.get("approved_workdays"))
                - old_physical_workdays
            )
            < 0.005
        )
        old_suggested_allowance = flt(
            row.get("suggested_allowance_already_paid")
        )
        allowance_was_suggestion = (
            not row.get("allowance_already_paid")
            or abs(
                flt(row.get("allowance_already_paid"))
                - old_suggested_allowance
            )
            < 0.005
        )

        calculation = calculate_employee_payroll(
            row.employee,
            start_date,
            end_date,
            row.basic_salary,
            adjustment_override=row,
        )
        if not calculation:
            return

        calculated_workdays = flt(
            calculation["metrics"]["physical_workdays"]
        )
        row.physical_workdays = calculated_workdays
        if approved_workdays_were_calculated:
            row.approved_workdays = calculated_workdays
            calculation = calculate_employee_payroll(
                row.employee,
                start_date,
                end_date,
                row.basic_salary,
                adjustment_override=row,
            )

        food_allowance = flt(
            calculation["earnings"]["food_allowance"]
        )
        transport_allowance = flt(
            calculation["earnings"]["transport_allowance"]
        )
        allowance_suggestion = food_allowance + transport_allowance
        deductions = calculation["deductions"]
        row.calculated_food_allowance = food_allowance
        row.calculated_transport_allowance = transport_allowance
        row.calculated_commission = calculation["earnings"]["commission"]
        row.suggested_allowance_already_paid = allowance_suggestion
        if allowance_was_suggestion:
            row.allowance_already_paid = allowance_suggestion
            calculation = calculate_employee_payroll(
                row.employee,
                start_date,
                end_date,
                row.basic_salary,
                adjustment_override=row,
            )
            deductions = calculation["deductions"]
        row.gross_earnings = calculation["gross_earnings"]
        row.employee_nssf = deductions["nssf_employee"]
        row.employer_nssf = calculation["metrics"]["nssf_employer"]
        row.paye = deductions["paye"]
        row.lst = deductions["lst"]
        row.loan_deduction = deductions["loan_deduction"]
        row.mid_month_advance = deductions["mid_month_payment"]
        row.total_deductions = calculation["total_deductions"]
        row.end_month_pay = calculation["net_pay"]

    def _payroll_dates(self):
        month = getdate(self.payroll_month)
        return (
            date(month.year, month.month, 1),
            date(
                month.year,
                month.month,
                monthrange(month.year, month.month)[1],
            ),
        )

    @frappe.whitelist()
    def create_end_month_salary_slips(self):
        if self.docstatus != 1:
            frappe.throw(
                _(
                    "Submit the Monthly Payroll Adjustment before creating "
                    "Salary Slips so HR-approved values are used."
                )
            )
        frappe.only_for(("HR Manager", "System Manager"))

        start_date, end_date = self._payroll_dates()
        payroll_entry = self._get_or_create_payroll_entry(
            start_date,
            end_date,
        )
        frappe.db.set_value(
            self.doctype,
            self.name,
            "payroll_entry",
            payroll_entry.name,
            update_modified=False,
        )
        if payroll_entry.docstatus != 0:
            return {
                "payroll_entry": payroll_entry.name,
                "employees": len(payroll_entry.employees),
                "already_processed": 1,
            }
        if not payroll_entry.employees:
            frappe.throw(
                _(
                    "No employees with valid Salary Structure Assignments "
                    "were found for this payroll period."
                )
            )
        if not hasattr(payroll_entry, "create_salary_slips"):
            frappe.throw(
                _("This HRMS version does not expose bulk Salary Slip creation.")
            )

        result = payroll_entry.create_salary_slips()
        return {
            "payroll_entry": payroll_entry.name,
            "employees": len(payroll_entry.employees),
            "result": result,
        }

    def _get_or_create_payroll_entry(self, start_date, end_date):
        payroll_entry_name = self.payroll_entry
        if (
            not payroll_entry_name
            or not frappe.db.exists("Payroll Entry", payroll_entry_name)
        ):
            payroll_entry_name = frappe.db.get_value(
                "Payroll Entry",
                {
                    "company": self.company,
                    "start_date": start_date,
                    "end_date": end_date,
                    "docstatus": ["<", 2],
                },
                "name",
            )
        elif (
            frappe.db.get_value(
                "Payroll Entry",
                payroll_entry_name,
                "docstatus",
            )
            == 2
        ):
            payroll_entry_name = None

        if payroll_entry_name:
            payroll_entry = frappe.get_doc(
                "Payroll Entry",
                payroll_entry_name,
            )
            if payroll_entry.docstatus != 0:
                return payroll_entry
        else:
            payroll_entry = frappe.get_doc(
                {
                    "doctype": "Payroll Entry",
                    "company": self.company,
                    "posting_date": end_date,
                    "payroll_frequency": "Monthly",
                    "start_date": start_date,
                    "end_date": end_date,
                    "currency": frappe.get_cached_value(
                        "Company",
                        self.company,
                        "default_currency",
                    ),
                    "exchange_rate": 1,
                }
            )

        if not payroll_entry.get("payroll_payable_account"):
            payroll_entry.payroll_payable_account = (
                self._payroll_payable_account()
            )

        existing = {
            row.employee
            for row in payroll_entry.get("employees")
            if row.employee
        }
        for row in self.employees:
            if row.employee in existing:
                continue
            payroll_entry.append(
                "employees",
                {
                    "employee": row.employee,
                    "employee_name": row.employee_name,
                },
            )

        if payroll_entry.is_new():
            payroll_entry.insert(ignore_permissions=True)
        else:
            payroll_entry.save(ignore_permissions=True)
        return payroll_entry

    def _payroll_payable_account(self):
        settings = frappe.get_cached_doc("Biplous Payroll Settings")
        account = settings.get("payroll_payable_account")
        if not account:
            frappe.throw(
                _(
                    "Set Payroll Payable Account in Biplous Payroll "
                    "Settings, save the settings, and try again."
                ),
                title=_("Payroll Payable Account Required"),
            )

        account_details = frappe.db.get_value(
            "Account",
            account,
            ("company", "is_group"),
            as_dict=True,
        )
        if not account_details:
            frappe.throw(
                _("Payroll Payable Account {0} does not exist.").format(
                    frappe.bold(account)
                )
            )
        if account_details.company != self.company:
            frappe.throw(
                _(
                    "Payroll Payable Account {0} belongs to {1}, not {2}."
                ).format(
                    frappe.bold(account),
                    account_details.company,
                    self.company,
                )
            )
        if account_details.is_group:
            frappe.throw(
                _(
                    "Payroll Payable Account {0} must be a ledger account, "
                    "not a group."
                ).format(frappe.bold(account))
            )
        return account
