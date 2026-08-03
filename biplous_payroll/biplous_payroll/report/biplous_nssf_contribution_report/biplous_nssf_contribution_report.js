frappe.query_reports["Biplous NSSF Contribution Report"] = {
  filters: [
    {
      fieldname: "company",
      label: __("Company"),
      fieldtype: "Link",
      options: "Company",
      reqd: 1,
    },
    {
      fieldname: "payroll_month",
      label: __("Payroll Month"),
      fieldtype: "Date",
      default: frappe.datetime.month_start(),
      reqd: 1,
    },
    {
      fieldname: "salary_slip_status",
      label: __("Salary Slip Status"),
      fieldtype: "Select",
      options: "Submitted\nDraft\nDraft and Submitted",
      default: "Submitted",
      reqd: 1,
    },
  ],
};
