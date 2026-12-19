"""Advance Invoices on the final Sales Invoice.

The final invoice is an ordinary Sales Invoice; ERPNext deducts the payments
through its ``advances`` table. Each row shows the Advance Invoice its Payment
Entry is linked to. Unpaid Advance Invoices of the order are not deducted, so
saving the invoice lists them as a warning.
"""

import json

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
	warn_about_payments_of_cancelled_invoices(doc)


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


def get_line_rates(items, tax) -> list:
	"""The rate of each item for the tax row: an Item Tax Template sets it per account.
	An account missing there is charged at the row's rate, as ERPNext does."""
	return [json.loads(item.item_tax_rate or "{}").get(tax.account_head, tax.rate) for item in items]


def get_tax_base(items, tax) -> float:
	"""The net amount of the items that carry a rate for the tax row."""
	# ponytail: two percentage rows on the same items (a surcharge) each state that net.
	return sum(
		flt(item.net_amount)
		for item, rate in zip(items, get_line_rates(items, tax), strict=True)
		if flt(rate)
	)


def get_vat_share(advance_invoice: str, gross: float, precision: int) -> list[frappe._dict]:
	"""The VAT rows of an Advance Invoice (all but "Actual" charges), scaled to
	the part ``gross`` of its grand total: ``description``, ``rate``, ``account_head``,
	``tax_amount`` and the ``net_amount`` of the items it is charged on."""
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
	items = frappe.get_all(
		"Advance Invoice Item",
		filters=[["Advance Invoice Item", "parent", "=", advance_invoice]],
		fields=["net_amount", "item_tax_rate"],
	)

	def vat_rate(row):
		"""The rate saved on the lines if they agree on one (0 and "N/A" do not count);
		else the row's, else the account's."""
		saved_rates = {flt(rate) for rate in get_line_rates(items, row)} - {0}
		if len(saved_rates) == 1:
			return saved_rates.pop()
		return flt(row.rate) or flt(frappe.get_cached_value("Account", row.account_head, "tax_rate"))

	return [
		frappe._dict(
			description=row.description,
			rate=vat_rate(row),
			account_head=row.account_head,
			tax_amount=flt(row.tax_amount_after_discount_amount * share, precision),
			net_amount=flt(get_tax_base(items, row) * share, precision),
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
			# ponytail: each payment is rounded on its own, so two or more payments on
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
	# On the draft only, not again on submit.
	if doc.is_return or doc.docstatus != 0:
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


def warn_about_payments_of_cancelled_invoices(doc):
	"""ERPNext leaves the payment unallocated when a final invoice that deducted it
	is cancelled, and the next final invoice does not pick it up again."""
	if doc.is_return or doc.docstatus != 0:
		return

	sales_orders = list({row.sales_order for row in doc.items if row.sales_order})
	if not sales_orders:
		return

	advance_invoices = dict(
		frappe.get_all(
			"Advance Invoice",
			filters={"sales_order": ("in", sales_orders), "docstatus": 1},
			fields=["name", "title"],
			as_list=True,
		)
	)
	# An empty list would match every payment without an Advance Invoice.
	if not advance_invoices:
		return

	payments = frappe.get_all(
		"Payment Entry",
		filters={
			"advance_invoice": ("in", list(advance_invoices)),
			"docstatus": 1,
			"unallocated_amount": (">", 0),
		},
		fields=["name", "advance_invoice"],
	)
	# Else the query below would run with an empty list.
	if not payments:
		return

	# A cancelled invoice keeps its rows; the latest one deducted the payment last.
	cancelled_invoice = dict(
		frappe.get_all(
			"Sales Invoice Advance",
			filters={
				"reference_type": "Payment Entry",
				"reference_name": ("in", [payment.name for payment in payments]),
				"docstatus": 2,
			},
			fields=["reference_name", "parent"],
			order_by="creation asc",
			as_list=True,
		)
	)

	deducted_here = {row.reference_name for row in doc.advances}
	lines = [
		_(
			"Payment {0} for Advance Invoice {1} was deducted on the cancelled Sales Invoice {2} and is not deducted on this invoice."
		).format(payment.name, advance_invoices[payment.advance_invoice], cancelled_invoice[payment.name])
		for payment in payments
		if payment.name in cancelled_invoice and payment.name not in deducted_here
	]
	if lines:
		frappe.msgprint(lines, title=_("Payment not deducted"), indicator="orange", as_list=True)
