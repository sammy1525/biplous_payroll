import frappe


OLD_COMPONENT = "Mid-Month Payment"
NEW_COMPONENT = "Mid-Month Salary Advance"


def execute():
    frappe.db.set_single_value(
        "Biplous Payroll Settings",
        "enable_mid_month_payroll",
        1,
    )

    if (
        frappe.db.exists("Salary Component", OLD_COMPONENT)
        and not frappe.db.exists("Salary Component", NEW_COMPONENT)
    ):
        frappe.rename_doc(
            "Salary Component",
            OLD_COMPONENT,
            NEW_COMPONENT,
            force=True,
        )
