frappe.query_reports["Biplous Bank Payroll Report"] = {
  filters: [
    {
      fieldname: "company",
      label: __("Company"),
      fieldtype: "Link",
      options: "Company",
      reqd: 1,
      default: frappe.defaults.get_user_default("Company"),
    },
    {
      fieldname: "payroll_month",
      label: __("Payroll Month"),
      fieldtype: "Date",
      reqd: 1,
      default: frappe.datetime.month_start(),
    },
    {
      fieldname: "bank",
      label: __("Bank"),
      fieldtype: "Select",
      options: "\nStandard Chartered\nCentenary\nOther / Missing",
    },
  ],
};
