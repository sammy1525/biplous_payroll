frappe.ui.form.on("Biplous Monthly Payroll Adjustment", {
  refresh(frm) {
    if (frm.doc.docstatus === 0 && !frm.is_new()) {
      frm.add_custom_button(__("Generate Employees"), () => {
        frm.call("generate_employees").then((result) => {
          const data = result.message || {};
          let message = __("{0} employee adjustments calculated. Review approved overtime, allowances already paid, commission, and payment in lieu before submission.", [data.employees || 0]);
          if ((data.skipped_without_salary_assignment || []).length) {
            message += "<br>" + __(
              "Skipped without submitted Salary Structure Assignment: {0}",
              [data.skipped_without_salary_assignment.join(", ")]
            );
          }
          frappe.msgprint(message);
          frm.reload_doc();
        });
      });
      if ((frm.doc.employees || []).length) {
        frm.add_custom_button(__("Refresh Checkins & Recalculate"), () => {
          frm.save().then(() => {
            frm.call("recalculate_end_month_pay").then((result) => {
              const data = result.message || {};
              frappe.msgprint(
                __(
                  "{0} employees recalculated.<br>Gross: {1}<br>Deductions: {2}<br>End-Month Pay: {3}<br>Total NSSF: {4}",
                  [
                    data.employees || 0,
                    format_currency(data.gross_earnings || 0),
                    format_currency(data.total_deductions || 0),
                    format_currency(data.net_pay || 0),
                    format_currency(data.nssf_payable || 0),
                  ]
                )
              );
              frm.reload_doc();
            });
          });
        });
      }
    }

    if (frm.doc.docstatus === 1) {
      frm.add_custom_button(__("Create End-Month Salary Slips"), () => {
        frappe.confirm(
          __(
            "Create draft Salary Slips for all employees in this approved monthly payroll?"
          ),
          () => {
            frm.call("create_end_month_salary_slips").then((result) => {
              const data = result.message || {};
              const message = data.already_processed
                ? __(
                    "Payroll Entry {0} was already processed. Open it to review its Salary Slips.",
                    [data.payroll_entry || ""]
                  )
                : __(
                    "Payroll Entry {0} is processing {1} employees. Open it to review the draft Salary Slips.",
                    [data.payroll_entry || "", data.employees || 0]
                  );
              frappe.msgprint(message);
              if (data.payroll_entry) {
                frappe.set_route(
                  "Form",
                  "Payroll Entry",
                  data.payroll_entry
                );
              }
            });
          }
        );
      });
      if (frm.doc.payroll_entry) {
        frm.add_custom_button(__("Open Payroll Entry"), () => {
          frappe.set_route(
            "Form",
            "Payroll Entry",
            frm.doc.payroll_entry
          );
        });
      }
    }
  },
});
