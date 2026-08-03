frappe.query_reports["Biplous Mid Month Payroll Report"] = {
  filters: [
    {
      fieldname: "company",
      label: __("Company"),
      fieldtype: "Link",
      options: "Company",
    },
    {
      fieldname: "payroll_month",
      label: __("Payroll Month"),
      fieldtype: "Date",
      default: frappe.datetime.month_start(),
    },
  ],
};

