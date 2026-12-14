"""Advance Invoices on the final Sales Invoice.

The final invoice is an ordinary Sales Invoice; ERPNext deducts the payments
through its ``advances`` table. Each row shows the Advance Invoice its Payment
Entry is linked to. Unpaid Advance Invoices of the order are not deducted, so
saving the invoice lists them as a warning.
"""

import frappe
from frappe import _
from frappe.utils import fmt_money

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	OPEN_STATUSES,
)


def validate(doc, method=None):
	set_advance_invoice_on_advances(doc)
	warn_about_unpaid_advance_invoices(doc)


def set_advance_invoice_on_advances(doc):
	payment_entries = [row.reference_name for row in doc.advances if row.reference_type == "Payment Entry"]
	if not payment_entries:
		return

	advance_invoice_by_payment = dict(
		frappe.get_all(
			"Payment Entry",
			filters={"name": ("in", payment_entries)},
			fields=["name", "advance_invoice"],
			as_list=True,
		)
	)
	for row in doc.advances:
		if row.reference_type == "Payment Entry":
			row.advance_invoice = advance_invoice_by_payment.get(row.reference_name)


def get_unpaid_advance_invoices(doc) -> list:
	sales_orders = list({row.sales_order for row in doc.items if row.sales_order})
	if not sales_orders:
		return []

	return frappe.get_all(
		"Advance Invoice",
		filters={
			"sales_order": ("in", sales_orders),
			"customer": doc.customer,
			"docstatus": 1,
			"is_return": 0,
			"status": ("in", OPEN_STATUSES),
		},
		fields=["name", "title", "status", "outstanding_amount", "currency"],
		order_by="posting_date asc, creation asc",
	)


def warn_about_unpaid_advance_invoices(doc):
	# A credit note deducts no advances; the warning would be misleading.
	if doc.is_return:
		return

	unpaid = get_unpaid_advance_invoices(doc)
	if not unpaid:
		return

	lines = [
		_("{0}: {1}, outstanding {2}").format(
			invoice.title, _(invoice.status), fmt_money(invoice.outstanding_amount, currency=invoice.currency)
		)
		for invoice in unpaid
	]
	frappe.msgprint(
		_("The following Advance Invoices are not fully paid. This invoice deducts only payments received:")
		+ "<ul><li>"
		+ "</li><li>".join(lines)
		+ "</li></ul>"
		+ _("An Advance Invoice that will not be paid any more should get a Cancellation Invoice."),
		title=_("Unpaid Advance Invoice"),
		indicator="orange",
	)
