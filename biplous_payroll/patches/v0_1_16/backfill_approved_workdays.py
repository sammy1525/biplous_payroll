import frappe


def execute():
    if not frappe.db.has_column(
        "Biplous Monthly Payroll Adjustment Employee",
        "approved_workdays",
    ):
        frappe.reload_doc(
            "biplous_payroll",
            "doctype",
            "biplous_monthly_payroll_adjustment_employee",
        )

    frappe.db.sql(
        """
        UPDATE `tabBiplous Monthly Payroll Adjustment Employee`
        SET approved_workdays = COALESCE(physical_workdays, 0)
        WHERE approved_workdays IS NULL
        """
    )
