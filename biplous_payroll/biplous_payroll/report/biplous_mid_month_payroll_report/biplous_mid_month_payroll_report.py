import frappe
from frappe import _
from frappe.utils import getdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = [
        {"label": _("Employee"), "fieldname": "employee", "fieldtype": "Link", "options": "Employee", "width": 130},
        {"label": _("Employee Name"), "fieldname": "employee_name", "fieldtype": "Data", "width": 220},
        {"label": _("Month"), "fieldname": "payroll_month", "fieldtype": "Date", "width": 100},
        {"label": _("Physical Days"), "fieldname": "physical_workdays", "fieldtype": "Float", "width": 100},
        {"label": _("First Punch"), "fieldname": "first_punch", "fieldtype": "Datetime", "width": 145},
        {"label": _("Last Punch"), "fieldname": "last_punch", "fieldtype": "Datetime", "width": 145},
        {"label": _("Worked Hours"), "fieldname": "total_worked_hours", "fieldtype": "Float", "width": 105},
        {"label": _("OT Hours"), "fieldname": "overtime_hours", "fieldtype": "Float", "width": 95},
        {"label": _("Late Minutes"), "fieldname": "late_minutes", "fieldtype": "Int", "width": 95},
        {"label": _("Basic Salary"), "fieldname": "basic_salary", "fieldtype": "Currency", "width": 120},
        {"label": _("OT Eligible"), "fieldname": "overtime_eligible", "fieldtype": "Check", "width": 85},
        {"label": _("Overtime Pay"), "fieldname": "overtime_pay", "fieldtype": "Currency", "width": 110},
        {"label": _("Leave Pay"), "fieldname": "leave_pay", "fieldtype": "Currency", "width": 105},
        {"label": _("Allowance Days"), "fieldname": "allowance_days", "fieldtype": "Float", "width": 110},
        {"label": _("Food"), "fieldname": "food_allowance", "fieldtype": "Currency", "width": 110},
        {"label": _("Transport"), "fieldname": "transport_allowance", "fieldtype": "Currency", "width": 110},
        {"label": _("Absent/Late Deduction"), "fieldname": "absent_late_deduction", "fieldtype": "Currency", "width": 145},
        {"label": _("Total Month Pay"), "fieldname": "total_month_pay", "fieldtype": "Currency", "width": 135},
        {"label": _("Mid Formula Total Money"), "fieldname": "mid_formula_total_money", "fieldtype": "Currency", "width": 165},
        {"label": _("40% Total Money"), "fieldname": "mid_basic", "fieldtype": "Currency", "width": 130},
        {"label": _("50% Allowance Deduction"), "fieldname": "allowance_holdback", "fieldtype": "Currency", "width": 165},
        {"label": _("Suggested Advance"), "fieldname": "total_amount", "fieldtype": "Currency", "width": 140},
        {"label": _("Approved Advance"), "fieldname": "approved_amount", "fieldtype": "Currency", "width": 140},
        {"label": _("Paid"), "fieldname": "paid", "fieldtype": "Check", "width": 65},
        {"label": _("Payment Reference"), "fieldname": "payment_reference", "fieldtype": "Data", "width": 140},
        {"label": _("Salary Slip"), "fieldname": "salary_slip", "fieldtype": "Link", "options": "Salary Slip", "width": 150},
    ]
    conditions = ["parent.docstatus = 1"]
    values = {}
    if filters.get("company"):
        conditions.append("parent.company = %(company)s")
        values["company"] = filters.company
    if filters.get("payroll_month"):
        month = getdate(filters.payroll_month)
        conditions.append(
            "YEAR(parent.payroll_month) = %(year)s AND MONTH(parent.payroll_month) = %(month)s"
        )
        values.update({"year": month.year, "month": month.month})

    data = frappe.db.sql(
        f"""
        SELECT
            row.employee,
            row.employee_name,
            parent.payroll_month,
            row.physical_workdays,
            row.first_punch,
            row.last_punch,
            row.total_worked_hours,
            row.overtime_hours,
            row.late_minutes,
            row.basic_salary,
            row.overtime_eligible,
            row.overtime_pay,
            row.leave_pay,
            row.food_allowance,
            row.transport_allowance,
            row.allowance_days,
            row.absent_late_deduction,
            row.total_month_pay,
            row.mid_formula_total_money,
            row.mid_basic,
            row.allowance_holdback,
            row.total_amount,
            row.approved_amount,
            row.paid,
            row.payment_reference,
            row.salary_slip
        FROM `tabBiplous Mid Month Payroll Employee` row
        INNER JOIN `tabBiplous Mid Month Payroll` parent
          ON parent.name = row.parent
        WHERE {' AND '.join(conditions)}
        ORDER BY parent.payroll_month DESC, row.employee_name
        """,
        values,
        as_dict=True,
    )
    return columns, data
