frappe.ui.form.on("Biplous Payroll Settings", {
  setup(frm) {
    frm.set_query("payroll_payable_account", () => ({
      filters: {
        company: frm.doc.company,
        is_group: 0,
      },
    }));
  },

  refresh(frm) {
    frm.add_custom_button(__("Setup Components and Structure"), async () => {
      if (frm.is_dirty()) {
        await frm.save();
      }

      const result = await frappe.call({
        method:
          "biplous_payroll.install.setup_salary_components_and_structure",
        freeze: true,
        freeze_message: __("Setting up payroll components and structure..."),
      });

      if (result.message) {
        frappe.msgprint(result.message);
        await frm.reload_doc();
      }
    });
  },
});
