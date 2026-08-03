from calendar import monthrange
from datetime import date

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from biplous_payroll.payroll_engine import calculate_mid_month_payroll
from biplous_payroll.rules import direct_mid_month_pay


class BiplousMidMonthPayroll(Document):
    def validate(self):
        month = getdate(self.payroll_month)
        self.payroll_month = date(month.year, month.month, 1)
        self.payment_date = date(month.year, month.month, 15)

        duplicate = frappe.db.exists(
            "Biplous Mid Month Payroll",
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
                    "A Mid-Month Salary Advance batch already exists for "
                    "this company and month."
                )
            )

        self.total_employees = len(self.employees)
        settings = frappe.get_cached_doc("Biplous Payroll Settings")
        for row in self.employees:
            if flt(row.allowance_days) < 0:
                frappe.throw(
                    _(
                        "Allowance Paid Days cannot be negative for employee {0}."
                    ).format(row.employee)
                )
            self._recalculate_allowance(row, settings)
            if flt(row.approved_amount) < 0:
                frappe.throw(
                    _("Approved Advance cannot be negative for employee {0}.").format(
                        row.employee
                    )
                )
        self.total_payment = sum(
            flt(row.approved_amount)
            for row in self.employees
            if row.paid
        )

    def _recalculate_allowance(self, row, settings):
        if row.allowance_days is None:
            row.allowance_days = settings.mid_month_allowance_days or 24
        if (
            row.employee
            and not row.food_allowance_per_day
            and not row.transport_allowance_per_day
        ):
            employee = frappe.get_cached_doc("Employee", row.employee)
            row.food_allowance_per_day = (
                employee.custom_food_allowance_per_workday
            )
            row.transport_allowance_per_day = (
                employee.custom_transport_allowance_per_workday
            )
        old_suggested = flt(row.total_amount)
        approved_was_suggestion = (
            not row.approved_amount
            or abs(flt(row.approved_amount) - old_suggested) < 0.005
        )
        result = direct_mid_month_pay(
            row.basic_salary,
            row.food_allowance_per_day,
            row.transport_allowance_per_day,
            settings.mid_month_percentage or 40,
            row.allowance_days,
        )
        row.mid_basic = result["mid_month_40"]
        row.food_allowance = result["mid_month_food_allowance"]
        row.transport_allowance = result[
            "mid_month_transport_allowance"
        ]
        row.mid_formula_total_money = result[
            "mid_formula_total_money"
        ]
        row.allowance_holdback = result["allowance_holdback"]
        row.total_amount = result["actual_mid_month_pay"]
        if approved_was_suggestion:
            row.approved_amount = row.total_amount

    @frappe.whitelist()
    def generate_employees(self):
        if self.docstatus != 0:
            frappe.throw(
                _("Only a draft Mid-Month Salary Advance can be regenerated.")
            )
        if not self.company or not self.payroll_month:
            frappe.throw(_("Select Company and Payroll Month first."))

        settings = frappe.get_cached_doc("Biplous Payroll Settings")
        if not settings.enable_mid_month_payroll:
            frappe.throw(
                _(
                    "Mid-Month Salary Advances are disabled in Biplous "
                    "Payroll Settings."
                )
            )
        month = getdate(self.payroll_month)
        start_date = date(month.year, month.month, 1)
        end_date = date(month.year, month.month, 15)
        last_day = monthrange(month.year, month.month)[1]
        if end_date.day > last_day:
            end_date = date(month.year, month.month, last_day)

        self.set("employees", [])
        skipped = []
        employees = frappe.get_all(
            "Employee",
            filters={"company": self.company, "status": "Active"},
            fields=[
                "name",
                "employee_name",
            ],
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
            physical_days = flt(metrics["physical_workdays"])
            self.append(
                "employees",
                {
                    "employee": employee.name,
                    "employee_name": employee.employee_name,
                    "basic_salary": basic,
                    "overtime_eligible": calculation[
                        "overtime_eligible"
                    ],
                    "physical_workdays": physical_days,
                    "first_punch": metrics.get("period_first_punch"),
                    "last_punch": metrics.get("period_last_punch"),
                    "total_worked_hours": flt(
                        metrics.get("total_worked_minutes")
                    )
                    / 60,
                    "overtime_hours": (
                        flt(metrics.get("normal_overtime_minutes"))
                        + flt(metrics.get("weekend_overtime_minutes"))
                        + flt(metrics.get("holiday_overtime_minutes"))
                    )
                    / 60,
                    "late_minutes": metrics.get("late_minutes"),
                    "incomplete_punch_days": metrics.get(
                        "incomplete_log_days"
                    ),
                    "food_allowance": calculation[
                        "mid_month_food_allowance"
                    ],
                    "transport_allowance": calculation[
                        "mid_month_transport_allowance"
                    ],
                    "overtime_pay": calculation["overtime_pay"],
                    "leave_pay": calculation["leave_pay"],
                    "absent_late_deduction": calculation[
                        "absent_late_deduction"
                    ],
                    "total_month_pay": calculation["total_month_pay"],
                    "mid_basic": calculation["mid_month_40"],
                    "mid_formula_total_money": calculation[
                        "mid_formula_total_money"
                    ],
                    "allowance_days": calculation["allowance_days"],
                    "food_allowance_per_day": calculation[
                        "food_allowance_per_day"
                    ],
                    "transport_allowance_per_day": calculation[
                        "transport_allowance_per_day"
                    ],
                    "allowance_holdback": calculation[
                        "allowance_holdback"
                    ],
                    "total_amount": calculation["actual_mid_month_pay"],
                    "approved_amount": calculation[
                        "actual_mid_month_pay"
                    ],
                    "paid": 1,
                },
            )

        self.save(ignore_permissions=True)
        return {
            "employees": len(self.employees),
            "skipped_without_salary_assignment": skipped,
        }


def _employee_basic(employee: str, as_of_date) -> float:
    rows = frappe.db.sql(
        """
        SELECT base
        FROM `tabSalary Structure Assignment`
        WHERE employee = %s
          AND docstatus = 1
          AND from_date <= %s
        ORDER BY from_date DESC, creation DESC
        LIMIT 1
        """,
        (employee, as_of_date),
    )
    return flt(rows[0][0]) if rows else 0
