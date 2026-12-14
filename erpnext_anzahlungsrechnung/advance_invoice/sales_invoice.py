"""Advance Invoices on the final Sales Invoice.

The final invoice is an ordinary Sales Invoice; ERPNext deducts the payments
through its ``advances`` table. Each row shows the Advance Invoice its Payment
Entry is linked to. Unpaid Advance Invoices of the order are not deducted, so
saving the invoice lists them as a warning.
"""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	OPEN_STATUSES,
	get_invoiced_advances,
)


def validate(doc, method=None):
	set_advance_invoice_on_advances(doc)
	warn_about_unpaid_advance_invoices(doc)


def update_advance_invoice_status(doc, method=None):
	"""Unpaid Advance Invoices are "Closed" while their order is fully billed.
	ERPNext has updated ``per_billed`` of the order before doc_events run."""
	for sales_order in {row.sales_order for row in doc.items if row.sales_order}:
		for advance in get_invoiced_advances(sales_order):
			frappe.get_doc("Advance Invoice", advance.name).set_status(update=True)


def get_advance_invoice_by_payment(doc) -> dict:
	"""Payment Entry of an ``advances`` row → the Advance Invoice it pays. A
	payment whose Advance Invoice got a Cancellation Invoice counts as a plain
	payment and is left out."""
	payment_entries = [row.reference_name for row in doc.advances if row.reference_type == "Payment Entry"]
	if not payment_entries:
		return {}

	payment_entry = frappe.qb.DocType("Payment Entry")
	advance_invoice = frappe.qb.DocType("Advance Invoice")
	return dict(
		frappe.qb.from_(payment_entry)
		.join(advance_invoice)
		.on(advance_invoice.name == payment_entry.advance_invoice)
		.select(payment_entry.name, advance_invoice.name)
		.where(payment_entry.name.isin(payment_entries))
		.where(advance_invoice.status != "Return Issued")
		.run()
	)


def set_advance_invoice_on_advances(doc):
	advance_invoice_by_payment = get_advance_invoice_by_payment(doc)
	for row in doc.advances:
		if row.reference_type == "Payment Entry":
			row.advance_invoice = advance_invoice_by_payment.get(row.reference_name)


def get_paid_advance_invoices(doc) -> list[frappe._dict]:
	"""Advance Invoices deducted on this Sales Invoice through its ``advances``
	rows, oldest first, each with:

	- ``title``, ``posting_date``;
	- ``gross``: the amount deducted here;
	- ``taxes``: the Advance Invoice's VAT rows (all but "Actual" charges), each
	  ``description``, ``rate`` and ``tax_amount``, scaled by the share of the
	  Advance Invoice deducted here; ``vat`` is their sum;
	- ``net``: gross minus vat, so it includes the share of "Actual" charges such
	  as freight.

	The Advance Invoice comes from the Payment Entry, not from the row's mirrored
	``advance_invoice``: eu_einvoice's validate hook may run before ours sets it.
	"""
	allocated_by_payment = {}
	for row in doc.advances:
		if row.reference_type == "Payment Entry" and flt(row.allocated_amount) > 0:
			allocated = allocated_by_payment.get(row.reference_name, 0) + flt(row.allocated_amount)
			allocated_by_payment[row.reference_name] = allocated
	if not allocated_by_payment:
		return []

	gross_by_advance_invoice = {}
	for payment, advance_invoice in frappe.get_all(
		"Payment Entry",
		filters=[
			["Payment Entry", "name", "in", list(allocated_by_payment)],
			["Payment Entry", "advance_invoice", "is", "set"],
		],
		fields=["name", "advance_invoice"],
		as_list=True,
	):
		gross = gross_by_advance_invoice.get(advance_invoice, 0) + allocated_by_payment[payment]
		gross_by_advance_invoice[advance_invoice] = gross
	if not gross_by_advance_invoice:
		return []

	advance_invoices = frappe.get_all(
		"Advance Invoice",
		filters=[["Advance Invoice", "name", "in", list(gross_by_advance_invoice)]],
		fields=["name", "title", "posting_date", "grand_total"],
		order_by="posting_date asc, creation asc",
	)
	precision = doc.precision("grand_total")
	for advance_invoice in advance_invoices:
		gross = flt(gross_by_advance_invoice[advance_invoice.name], precision)
		taxes = get_vat_share(advance_invoice.name, gross, precision)
		vat = flt(sum(tax.tax_amount for tax in taxes), precision)
		advance_invoice.update(gross=gross, vat=vat, net=flt(gross - vat, precision), taxes=taxes)

	return advance_invoices


def get_vat_share(advance_invoice: str, gross: float, precision: int) -> list[frappe._dict]:
	"""The VAT rows of an Advance Invoice (all but "Actual" charges), scaled to
	the part ``gross`` of its grand total: ``description``, ``rate``, ``account_head``,
	``tax_amount``."""
	share = gross / flt(frappe.db.get_value("Advance Invoice", advance_invoice, "grand_total"))
	vat_rows = frappe.get_all(
		"Sales Taxes and Charges",
		filters=[
			["Sales Taxes and Charges", "parenttype", "=", "Advance Invoice"],
			["Sales Taxes and Charges", "parent", "=", advance_invoice],
			["Sales Taxes and Charges", "charge_type", "!=", "Actual"],
			["Sales Taxes and Charges", "tax_amount_after_discount_amount", "!=", 0],
		],
		fields=["description", "rate", "account_head", "tax_amount_after_discount_amount"],
		order_by="idx asc",
	)
	return [
		frappe._dict(
			description=row.description,
			# Rows taxed through Item Tax Templates have rate 0; the account knows it.
			rate=flt(row.rate) or flt(frappe.get_cached_value("Account", row.account_head, "tax_rate")),
			account_head=row.account_head,
			tax_amount=flt(row.tax_amount_after_discount_amount * share, precision),
		)
		for row in vat_rows
	]


def get_advance_payments(doc) -> list[frappe._dict]:
	"""The payments deducted on this Sales Invoice, one per ``advances`` row,
	oldest first, for the print: ``posting_date`` (when it was received) and
	``amount``; for a payment on an Advance Invoice also its ``title`` and the VAT
	contained in the amount (``taxes``, see `get_vat_share`)."""
	precision = doc.precision("grand_total")
	# ponytail: looked up at print time, not frozen on the row. A submitted invoice
	# keeps its statement because an Advance Invoice deducted on it cannot get a
	# Cancellation Invoice; only cancelling an earlier one afterwards would change it.
	advance_invoice_by_payment = get_advance_invoice_by_payment(doc)
	payments = []
	for row in doc.advances:
		amount = flt(row.allocated_amount, precision)
		if amount <= 0:
			continue

		payment = frappe._dict(
			posting_date=frappe.db.get_value(row.reference_type, row.reference_name, "posting_date"),
			amount=amount,
			title=None,
			taxes=[],
		)
		advance_invoice = advance_invoice_by_payment.get(row.reference_name)
		if advance_invoice:
			payment.title = frappe.db.get_value("Advance Invoice", advance_invoice, "title")
			# ponytail: each payment is rounded on its own, so three or more payments on
			# one Advance Invoice can state a cent more or less VAT in total than the
			# invoice. Give the last payment the remainder if that ever matters.
			payment.taxes = get_vat_share(advance_invoice, amount, precision)
		payments.append(payment)

	return sorted(payments, key=lambda payment: payment.posting_date)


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
		+ _(
			"Unpaid Advance Invoices are closed once the Sales Order is fully billed. One without any payment can get a Cancellation Invoice instead."
		),
		title=_("Unpaid Advance Invoice"),
		indicator="orange",
	)
