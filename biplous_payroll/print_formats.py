PRINT_FORMAT_NAME = "Biplous Salary Slip"


BIPLOUS_SALARY_SLIP_HTML = """
<div class="biplous-salary-slip">
  <div class="biplous-header">
    <h2>{{ doc.company }}</h2>
    <h3>Salary Slip</h3>
    <div>{{ frappe.utils.formatdate(doc.start_date) }} to {{ frappe.utils.formatdate(doc.end_date) }}</div>
  </div>

  <table class="biplous-info">
    <tr>
      <th>Employee</th>
      <td>{{ doc.employee_name }} ({{ doc.employee }})</td>
      <th>Posting Date</th>
      <td>{{ frappe.utils.formatdate(doc.posting_date) }}</td>
    </tr>
    <tr>
      <th>Department</th>
      <td>{{ doc.department or "" }}</td>
      <th>Designation</th>
      <td>{{ doc.designation or "" }}</td>
    </tr>
  </table>

  <h4>Physical Attendance and Overtime</h4>
  <table class="biplous-summary">
    <tr>
      <th>Physical Workdays</th>
      <th>Total Worked Hours</th>
      <th>First Punch</th>
      <th>Last Punch</th>
      <th>Late Minutes</th>
      <th>Incomplete Days</th>
    </tr>
    <tr>
      <td>{{ "%.2f"|format(doc.custom_biplous_physical_workdays or 0) }}</td>
      <td>{{ "%.2f"|format(doc.custom_biplous_total_worked_hours or 0) }}</td>
      <td>{{ doc.custom_biplous_period_first_punch or "" }}</td>
      <td>{{ doc.custom_biplous_period_last_punch or "" }}</td>
      <td>{{ doc.custom_biplous_late_minutes or 0 }}</td>
      <td>{{ doc.custom_biplous_incomplete_punch_days or 0 }}</td>
    </tr>
    <tr>
      <th>Normal OT Hours</th>
      <th>Weekend OT Hours</th>
      <th>Holiday OT Hours</th>
      <th>Approved OT Hours</th>
      <th>Calculated OT Hours</th>
      <th></th>
    </tr>
    <tr>
      <td>{{ "%.2f"|format(doc.custom_biplous_normal_overtime_hours or 0) }}</td>
      <td>{{ "%.2f"|format(doc.custom_biplous_weekend_overtime_hours or 0) }}</td>
      <td>{{ "%.2f"|format(doc.custom_biplous_holiday_overtime_hours or 0) }}</td>
      <td>{{ "%.2f"|format(doc.custom_biplous_total_overtime_hours or 0) }}</td>
      <td>{{ "%.2f"|format(doc.custom_biplous_calculated_overtime_hours or 0) }}</td>
      <td></td>
    </tr>
  </table>

  <table class="biplous-columns">
    <tr>
    <td class="biplous-column">
      <h4>Earnings</h4>
      <table class="biplous-components">
        {% for row in doc.earnings %}
          {% if row.amount %}
          <tr>
            <td>{{ row.salary_component }}</td>
            <td class="text-right">{{ frappe.utils.fmt_money(row.amount, currency=doc.currency) }}</td>
          </tr>
          {% endif %}
        {% endfor %}
        <tr class="biplous-total">
          <th>Gross Pay</th>
          <th class="text-right">{{ frappe.utils.fmt_money(doc.gross_pay, currency=doc.currency) }}</th>
        </tr>
      </table>
    </td>

    <td class="biplous-column">
      <h4>Deductions</h4>
      <table class="biplous-components">
        {% for row in doc.deductions %}
          {% if row.amount or row.salary_component == "Mid-Month Salary Advance" %}
          <tr>
            <td>{{ row.salary_component }}</td>
            <td class="text-right">{{ frappe.utils.fmt_money(row.amount, currency=doc.currency) }}</td>
          </tr>
          {% endif %}
        {% endfor %}
        <tr class="biplous-total">
          <th>Total Deductions</th>
          <th class="text-right">{{ frappe.utils.fmt_money(doc.total_deduction, currency=doc.currency) }}</th>
        </tr>
      </table>
    </td>
    </tr>
  </table>

  <table class="biplous-net">
    <tr>
      <th>Gross Pay Before Statutory and Paid Deductions</th>
      <th class="text-right">{{ frappe.utils.fmt_money(doc.custom_biplous_total_month_pay, currency=doc.currency) }}</th>
    </tr>
    <tr>
      <th>Mid-Month Salary Advance</th>
      <th class="text-right">{{ frappe.utils.fmt_money(doc.custom_biplous_mid_month_payment, currency=doc.currency) }}</th>
    </tr>
    <tr>
      <th>Allowance Already Paid</th>
      <th class="text-right">{{ frappe.utils.fmt_money(doc.custom_biplous_allowance_already_paid, currency=doc.currency) }}</th>
    </tr>
    <tr>
      <th>End-Month Pay</th>
      <th class="text-right">{{ frappe.utils.fmt_money(doc.net_pay, currency=doc.currency) }}</th>
    </tr>
  </table>

  <p class="biplous-note">
    Total worked hours are measured from the first physical punch to the last
    physical punch for each day. Calculated overtime comes from the applicable
    shift; the paid overtime shown above is the amount approved by HR in the
    submitted Monthly Payroll Adjustment.
  </p>
</div>
"""


BIPLOUS_SALARY_SLIP_CSS = """
.biplous-salary-slip {
  color: #1f2937;
  font-size: 10pt;
}
.biplous-header {
  text-align: center;
  margin-bottom: 18px;
}
.biplous-header h2,
.biplous-header h3 {
  margin: 2px 0;
}
.biplous-info,
.biplous-summary,
.biplous-components,
.biplous-net {
  border-collapse: collapse;
  width: 100%;
}
.biplous-info th,
.biplous-info td,
.biplous-summary th,
.biplous-summary td,
.biplous-components th,
.biplous-components td,
.biplous-net th {
  border: 1px solid #d1d5db;
  padding: 6px 8px;
}
.biplous-summary th {
  background: #eef2f7;
  text-align: center;
}
.biplous-summary td {
  text-align: center;
}
.biplous-columns {
  border-collapse: separate;
  border-spacing: 8px 0;
  table-layout: fixed;
  width: 100%;
  margin-top: 16px;
}
.biplous-column {
  vertical-align: top;
  width: 50%;
}
.biplous-columns h4 {
  margin-bottom: 6px;
}
.biplous-total,
.biplous-net {
  background: #eef2f7;
}
.biplous-net {
  margin-top: 18px;
  font-size: 12pt;
}
.text-right {
  text-align: right;
}
.biplous-note {
  color: #4b5563;
  font-size: 8.5pt;
  margin-top: 16px;
}
"""
