app_name = "biplous_payroll"
app_title = "Biplous Payroll"
app_publisher = "Biplous"
app_description = "Attendance-driven mid-month and monthly payroll for Biplous"
app_email = "admin@biplous.local"
app_license = "MIT"
app_logo_url = "/assets/biplous_payroll/images/biplous-b.svg"
app_home = "/desk/biplous-payroll"

add_to_apps_screen = [
    {
        "name": app_name,
        "logo": app_logo_url,
        "title": app_title,
        "route": app_home,
    }
]

required_apps = ["erpnext", "hrms"]

app_include_js = ["/assets/biplous_payroll/js/biplous_navbar.js"]
app_include_css = ["/assets/biplous_payroll/css/biplous_navbar.css"]

after_install = "biplous_payroll.install.after_install"
after_migrate = "biplous_payroll.install.after_migrate"

doctype_js = {
    "Salary Slip": "public/js/salary_slip.js",
}

doc_events = {
    "Salary Slip": {
        "before_validate": "biplous_payroll.salary_slip.apply_biplous_payroll",
        "on_submit": [
            "biplous_payroll.loan.record_salary_slip_repayments",
            "biplous_payroll.salary_advance.link_salary_slip",
            "biplous_payroll.commission.link_salary_slip_commissions",
        ],
        "on_cancel": [
            "biplous_payroll.loan.reverse_salary_slip_repayments",
            "biplous_payroll.salary_advance.unlink_salary_slip",
            "biplous_payroll.commission.unlink_salary_slip_commissions",
        ],
    }
}
