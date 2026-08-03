frappe.ui.form.on("Biplous Mid Month Payroll", {
  refresh(frm) {
    if (frm.doc.docstatus === 0 && !frm.is_new()) {
      frm.add_custom_button(__("Generate Employees"), () => {
        frm.call("generate_employees").then((result) => {
          const data = result.message || {};
          let message = __("{0} salary advances calculated. HR may edit Approved Advance before submission.", [data.employees || 0]);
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
    }
  },
});

frappe.ui.form.on("Biplous Mid Month Payroll Employee", {
  allowance_days(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    const oldSuggestion = flt(row.total_amount);
    const approvedWasSuggestion =
      !row.approved_amount ||
      Math.abs(flt(row.approved_amount) - oldSuggestion) < 0.005;
    const days = flt(row.allowance_days);
    const food = flt(row.food_allowance_per_day) * days;
    const transport = flt(row.transport_allowance_per_day) * days;
    const oldFormulaTotal =
      flt(row.mid_formula_total_money) ||
      flt(row.basic_salary) +
        flt(row.food_allowance) +
        flt(row.transport_allowance);
    const percentage = oldFormulaTotal
      ? flt(row.mid_basic) / oldFormulaTotal
      : 0.4;
    const formulaTotal = flt(row.basic_salary) + food + transport;
    const midAmount = formulaTotal * percentage;
    const allowanceHoldback = (food + transport) / 2;
    const suggestion = midAmount - allowanceHoldback;

    frappe.model.set_value(cdt, cdn, "food_allowance", food);
    frappe.model.set_value(cdt, cdn, "transport_allowance", transport);
    frappe.model.set_value(
      cdt,
      cdn,
      "mid_formula_total_money",
      formulaTotal
    );
    frappe.model.set_value(cdt, cdn, "mid_basic", midAmount);
    frappe.model.set_value(
      cdt,
      cdn,
      "allowance_holdback",
      allowanceHoldback
    );
    frappe.model.set_value(cdt, cdn, "total_amount", suggestion);
    if (approvedWasSuggestion) {
      frappe.model.set_value(cdt, cdn, "approved_amount", suggestion);
    }
  },
});
