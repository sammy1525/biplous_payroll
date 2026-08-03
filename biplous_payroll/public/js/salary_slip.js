function toggle_biplous_attendance_fields(frm) {
  const is_biplous =
    frm.doc.salary_structure === "Biplous Monthly Payroll";

  frm.toggle_display("total_working_days", !is_biplous);
  frm.toggle_display("payment_days", !is_biplous);
  frm.toggle_display(
    "custom_biplous_attendance_summary_section",
    is_biplous
  );
}

frappe.ui.form.on("Salary Slip", {
  refresh(frm) {
    toggle_biplous_attendance_fields(frm);
    if (
      frm.doc.docstatus === 0 &&
      !frm.is_new() &&
      frm.doc.salary_structure === "Biplous Monthly Payroll"
    ) {
      frm.add_custom_button(
        __("Refresh Checkins & Recalculate"),
        () => {
          frm.dirty();
          frm.save().then(() => {
            frappe.show_alert({
              message: __(
                "Latest Employee Checkins were loaded and payroll was recalculated."
              ),
              indicator: "green",
            });
          });
        }
      );
    }
  },

  salary_structure(frm) {
    toggle_biplous_attendance_fields(frm);
  },
});
