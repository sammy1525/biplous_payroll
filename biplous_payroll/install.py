from __future__ import annotations

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


SALARY_STRUCTURE_NAME = "Biplous Monthly Payroll"

COMPONENTS = (
    ("Basic Salary", "BASIC", "Earning"),
    ("Normal Overtime", "NOT", "Earning"),
    ("Weekend Overtime", "WOT", "Earning"),
    ("Holiday Overtime", "HOT", "Earning"),
    ("Food Allowance", "FOOD", "Earning"),
    ("Transport Allowance", "TRANS", "Earning"),
    ("Sick Leave Pay", "SL", "Earning"),
    ("Annual Leave Pay", "AL", "Earning"),
    ("Official Business Leave Pay", "BT", "Earning"),
    ("Compassionate Leave Pay", "COL", "Earning"),
    ("Maternity Leave Pay", "ML", "Earning"),
    ("Casual Leave Pay", "CL", "Earning"),
    ("Commission", "COMM", "Earning"),
    ("Special Transport", "SPTRANS", "Earning"),
    ("Payment in Lieu", "PIL", "Earning"),
    ("Absent and Leave Day Deduction", "ALD", "Deduction"),
    ("Late Arrival Deduction", "LATE", "Deduction"),
    ("Early Departure Deduction", "EARLY", "Deduction"),
    ("NSSF Employee Contribution", "NSSF", "Deduction"),
    ("PAYE", "PAYE", "Deduction"),
    ("Local Service Tax", "LST", "Deduction"),
    ("Loan Deduction", "LOAN", "Deduction"),
    ("Salary Advance", "ADV", "Deduction"),
    ("Mid-Month Salary Advance", "MIDADV", "Deduction"),
    ("Allowance Already Paid", "ALLPAID", "Deduction"),
)


def after_install():
    ensure_fixed_payroll_rates()
    create_employee_and_salary_slip_fields()
    ensure_salary_components()
    ensure_biplous_salary_slip_print_format()
    remove_unsafe_biplous_desktop_records()
    ensure_biplous_default_app()


def after_migrate():
    ensure_fixed_payroll_rates()
    create_employee_and_salary_slip_fields()
    ensure_salary_components()
    ensure_biplous_salary_slip_print_format()
    remove_unsafe_biplous_desktop_records()
    ensure_biplous_default_app()


def ensure_fixed_payroll_rates():
    """Keep the company payroll divisors fixed at 26 days and 8 hours."""
    frappe.db.set_single_value(
        "Biplous Payroll Settings",
        "standard_working_days",
        26,
    )
    frappe.db.set_single_value(
        "Biplous Payroll Settings",
        "standard_hours_per_day",
        8,
    )


def remove_unsafe_biplous_desktop_records():
    """Remove v0.1.21 sidebar records that can break Frappe v16 Desk."""
    name = "Biplous Payroll"
    desktop_icon = frappe.db.get_value(
        "Desktop Icon",
        name,
        ["name", "link_type"],
        as_dict=True,
    )
    if desktop_icon and desktop_icon.link_type == "Workspace Sidebar":
        frappe.delete_doc(
            "Desktop Icon",
            name,
            force=True,
            ignore_permissions=True,
        )

    if frappe.db.exists("Workspace Sidebar", name):
        frappe.delete_doc(
            "Workspace Sidebar",
            name,
            force=True,
            ignore_permissions=True,
        )

    frappe.clear_cache()


def ensure_biplous_default_app():
    """Open Biplous Payroll by default for payroll administrators."""
    role_users = frappe.get_all(
        "Has Role",
        filters={
            "parenttype": "User",
            "role": ["in", ["HR Manager", "System Manager"]],
        },
        pluck="parent",
    )
    candidate_users = sorted(set(role_users) | {"Administrator"})
    enabled_users = frappe.get_all(
        "User",
        filters={
            "name": ["in", candidate_users],
            "enabled": 1,
            "user_type": "System User",
        },
        pluck="name",
    )

    for user in enabled_users:
        frappe.db.set_value(
            "User",
            user,
            "default_app",
            "biplous_payroll",
            update_modified=False,
        )
        frappe.clear_cache(user=user)


def create_employee_and_salary_slip_fields():
    overtime_field_existed = bool(
        frappe.db.exists(
            "Custom Field",
            {
                "dt": "Employee",
                "fieldname": "custom_overtime_eligible",
            },
        )
    )
    custom_fields = {
        "Employee": [
            {
                "fieldname": "custom_biplous_payroll_section",
                "label": "Biplous Payroll",
                "fieldtype": "Section Break",
                "insert_after": "attendance_device_id",
                "collapsible": 1,
            },
            {
                "fieldname": "custom_food_allowance_per_workday",
                "label": "Food Allowance Per Physical Workday",
                "fieldtype": "Currency",
                "insert_after": "custom_biplous_payroll_section",
                "non_negative": 1,
            },
            {
                "fieldname": "custom_transport_allowance_per_workday",
                "label": "Transport Allowance Per Physical Workday",
                "fieldtype": "Currency",
                "insert_after": "custom_food_allowance_per_workday",
                "non_negative": 1,
            },
            {
                "fieldname": "custom_overtime_eligible",
                "label": "Eligible for Overtime Pay",
                "description": "Untick for employees whose extra hours must remain visible in reports but must not generate overtime earnings.",
                "fieldtype": "Check",
                "default": "1",
                "insert_after": "custom_transport_allowance_per_workday",
            },
            {
                "fieldname": "custom_tax_residency",
                "label": "Uganda Tax Residency",
                "fieldtype": "Select",
                "options": "Resident\nNon-Resident",
                "default": "Resident",
                "insert_after": "custom_overtime_eligible",
            },
            {
                "fieldname": "custom_tax_residency_effective_from",
                "label": "Tax Residency Effective From",
                "fieldtype": "Date",
                "insert_after": "custom_tax_residency",
            },
            {
                "fieldname": "custom_arrival_date_uganda",
                "label": "Arrival Date in Uganda",
                "fieldtype": "Date",
                "insert_after": "custom_tax_residency_effective_from",
            },
            {
                "fieldname": "custom_uganda_tin",
                "label": "Uganda TIN",
                "fieldtype": "Data",
                "insert_after": "custom_arrival_date_uganda",
            },
            {
                "fieldname": "custom_nssf_number",
                "label": "NSSF Number",
                "fieldtype": "Data",
                "insert_after": "custom_uganda_tin",
            },
            {
                "fieldname": "custom_nssf_applicable",
                "label": "NSSF Applicable",
                "fieldtype": "Check",
                "default": "1",
                "insert_after": "custom_nssf_number",
            },
            {
                "fieldname": "custom_lst_applicable",
                "label": "Local Service Tax Applicable",
                "fieldtype": "Check",
                "default": "1",
                "insert_after": "custom_nssf_applicable",
            },
            {
                "fieldname": "custom_lst_exemption_reason",
                "label": "LST Exemption Reason",
                "fieldtype": "Small Text",
                "depends_on": "eval:!doc.custom_lst_applicable",
                "insert_after": "custom_lst_applicable",
            },
        ],
        "Salary Slip": [
            {
                "fieldname": "custom_biplous_payroll_calculated",
                "label": "Biplous Payroll Calculated",
                "fieldtype": "Check",
                "read_only": 1,
                "insert_after": "salary_structure",
            },
            {
                "fieldname": "custom_biplous_attendance_summary_section",
                "label": "Biplous Attendance and Overtime",
                "fieldtype": "Section Break",
                "collapsible": 0,
                "insert_after": "custom_biplous_payroll_calculated",
            },
            {
                "fieldname": "custom_biplous_physical_workdays",
                "label": "Physical Workdays",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "in_preview": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_attendance_summary_section",
            },
            {
                "fieldname": "custom_biplous_total_worked_hours",
                "label": "Total Worked Hours (First to Last Punch)",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "in_preview": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_physical_workdays",
            },
            {
                "fieldname": "custom_biplous_period_first_punch",
                "label": "First Punch",
                "fieldtype": "Datetime",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_total_worked_hours",
            },
            {
                "fieldname": "custom_biplous_period_last_punch",
                "label": "Last Punch",
                "fieldtype": "Datetime",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_period_first_punch",
            },
            {
                "fieldname": "custom_biplous_late_minutes",
                "label": "Late Minutes",
                "fieldtype": "Int",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_period_last_punch",
            },
            {
                "fieldname": "custom_biplous_incomplete_punch_days",
                "label": "Incomplete Punch Days",
                "fieldtype": "Int",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_late_minutes",
            },
            {
                "fieldname": "custom_biplous_overtime_column",
                "fieldtype": "Column Break",
                "insert_after": "custom_biplous_incomplete_punch_days",
            },
            {
                "fieldname": "custom_biplous_normal_overtime_hours",
                "label": "Normal Overtime Hours",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_overtime_column",
            },
            {
                "fieldname": "custom_biplous_weekend_overtime_hours",
                "label": "Weekend Overtime Hours",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_normal_overtime_hours",
            },
            {
                "fieldname": "custom_biplous_holiday_overtime_hours",
                "label": "Holiday Overtime Hours",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_weekend_overtime_hours",
            },
            {
                "fieldname": "custom_biplous_total_overtime_hours",
                "label": "Approved Overtime Hours",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "bold": 1,
                "in_preview": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_holiday_overtime_hours",
            },
            {
                "fieldname": "custom_biplous_calculated_overtime_hours",
                "label": "Calculated Overtime Hours",
                "description": "Attendance-derived overtime before HR approval.",
                "fieldtype": "Float",
                "precision": 2,
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_total_overtime_hours",
            },
            {
                "fieldname": "custom_biplous_payment_summary_section",
                "label": "Biplous Payment Summary",
                "fieldtype": "Section Break",
                "insert_after": "custom_biplous_calculated_overtime_hours",
            },
            {
                "fieldname": "custom_biplous_mid_month_payment",
                "label": "Mid-Month Salary Advance",
                "description": "Approved amount from a submitted mid-month salary advance batch.",
                "fieldtype": "Currency",
                "read_only": 1,
                "bold": 1,
                "in_preview": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_payment_summary_section",
            },
            {
                "fieldname": "custom_biplous_total_month_pay",
                "label": "Gross Pay Before Statutory and Paid Deductions",
                "fieldtype": "Currency",
                "read_only": 1,
                "bold": 1,
                "in_preview": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_mid_month_payment",
            },
            {
                "fieldname": "custom_biplous_commission",
                "label": "Commission",
                "fieldtype": "Currency",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_total_month_pay",
            },
            {
                "fieldname": "custom_biplous_special_transport",
                "label": "Special Transport",
                "fieldtype": "Currency",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_commission",
            },
            {
                "fieldname": "custom_biplous_payment_in_lieu",
                "label": "Payment in Lieu",
                "fieldtype": "Currency",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_special_transport",
            },
            {
                "fieldname": "custom_biplous_allowance_already_paid",
                "label": "Allowance Already Paid",
                "description": "Food and transport already settled outside the month-end bank payroll.",
                "fieldtype": "Currency",
                "read_only": 1,
                "print_hide": 0,
                "insert_after": "custom_biplous_payment_in_lieu",
            },
            {
                "fieldname": "custom_biplous_payroll_metrics",
                "label": "Biplous Payroll Metrics",
                "fieldtype": "Long Text",
                "read_only": 1,
                "hidden": 1,
                "insert_after": "custom_biplous_allowance_already_paid",
            },
        ],
    }
    create_custom_fields(custom_fields, update=True)
    if not overtime_field_existed:
        # Preserve the existing payroll behaviour on upgrade. HR can then
        # explicitly untick only employees who must not receive overtime.
        frappe.db.sql(
            """
            UPDATE `tabEmployee`
            SET custom_overtime_eligible = 1
            """
        )
    else:
        frappe.db.sql(
            """
            UPDATE `tabEmployee`
            SET custom_overtime_eligible = 1
            WHERE custom_overtime_eligible IS NULL
            """
        )


def ensure_biplous_salary_slip_print_format():
    from biplous_payroll.print_formats import (
        BIPLOUS_SALARY_SLIP_CSS,
        BIPLOUS_SALARY_SLIP_HTML,
        PRINT_FORMAT_NAME,
    )

    values = {
        "doc_type": "Salary Slip",
        "module": "Biplous Payroll",
        "print_format_type": "Jinja",
        "custom_format": 1,
        "disabled": 0,
        "html": BIPLOUS_SALARY_SLIP_HTML,
        "css": BIPLOUS_SALARY_SLIP_CSS,
    }
    if frappe.db.exists("Print Format", PRINT_FORMAT_NAME):
        frappe.db.set_value(
            "Print Format",
            PRINT_FORMAT_NAME,
            values,
            update_modified=False,
        )
        return

    print_format = frappe.new_doc("Print Format")
    print_format.name = PRINT_FORMAT_NAME
    print_format.update(values)
    print_format.insert(ignore_permissions=True)


@frappe.whitelist()
def setup_salary_components_and_structure():
    settings = frappe.get_single("Biplous Payroll Settings")
    if not settings.company:
        frappe.throw(_("Select a Company in Biplous Payroll Settings first."))

    created_components = ensure_salary_components()

    structure = frappe.db.exists("Salary Structure", SALARY_STRUCTURE_NAME)
    if not structure:
        structure_doc = frappe.new_doc("Salary Structure")
        structure_doc.name = SALARY_STRUCTURE_NAME
        structure_doc.salary_structure_name = SALARY_STRUCTURE_NAME
        structure_doc.company = settings.company
        structure_doc.payroll_frequency = "Monthly"
        if structure_doc.meta.has_field("is_active"):
            structure_doc.is_active = "Yes"

        for component_name, _abbreviation, component_type in COMPONENTS:
            table = "earnings" if component_type == "Earning" else "deductions"
            row = structure_doc.append(
                table,
                {
                    "salary_component": component_name,
                    "amount": 0,
                },
            )
            if component_name == "Basic Salary":
                if row.meta.has_field("amount_based_on_formula"):
                    row.amount_based_on_formula = 1
                if row.meta.has_field("formula"):
                    row.formula = "base"

        structure_doc.insert(ignore_permissions=True)
        if structure_doc.meta.is_submittable:
            structure_doc.submit()
        structure = structure_doc.name

    frappe.db.set_single_value(
        "Biplous Payroll Settings",
        "salary_structure",
        structure,
    )
    frappe.db.commit()
    return _(
        "Biplous payroll setup is ready. Created {0} new components and salary structure {1}."
    ).format(len(created_components), structure)


def ensure_salary_components():
    created_components = []
    for component_name, abbreviation, component_type in COMPONENTS:
        if frappe.db.exists("Salary Component", component_name):
            continue
        component = frappe.new_doc("Salary Component")
        component.salary_component = component_name
        component.salary_component_abbr = abbreviation
        component.type = component_type
        component.disabled = 0
        if component.meta.has_field("is_tax_applicable"):
            component.is_tax_applicable = int(component_type == "Earning")
        component.insert(ignore_permissions=True)
        created_components.append(component_name)
    return created_components
