"""Payment Entry for an Advance Invoice.

The payment is an ordinary Payment Entry against the Sales Order; the custom
field ``advance_invoice`` links it to the invoice it pays. Outstanding amount
and status of that invoice follow the payment on submit and cancel.
"""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	OPEN_STATUSES,
)


def validate(doc, method=None):
	if doc.payment_type != "Receive" or doc.party_type != "Customer":
		return

	# Invoices may be referenced next to the order; only the orders matter here.
	sales_orders = list(
		{ref.reference_name for ref in doc.references if ref.reference_doctype == "Sales Order"}
	)
	# Only on a new payment: a user who cleared the link on a saved one means it.
	# Only for a single order: the whole payment counts towards the invoice.
	if not doc.advance_invoice and doc.is_new() and len(sales_orders) == 1:
		doc.advance_invoice = get_oldest_open_advance_invoice(sales_orders, doc.party)
	if doc.advance_invoice:
		validate_advance_invoice(doc.advance_invoice, sales_orders, doc.party)
		# On the draft only, not again on submit.
		if doc.docstatus == 0:
			warn_about_overpayment(doc)


def on_submit(doc, method=None):
	update_advance_invoice(doc)


def on_cancel(doc, method=None):
	update_advance_invoice(doc)


def update_advance_invoice(doc):
	if doc.advance_invoice:
		frappe.get_doc("Advance Invoice", doc.advance_invoice).update_outstanding_amount()


def get_oldest_open_advance_invoice(sales_orders: list[str], customer: str) -> str | None:
	"""Fallback for a payment against an order without a link: the oldest open
	Advance Invoice of that order."""
	if not sales_orders:
		return None

	oldest = frappe.get_all(
		"Advance Invoice",
		filters={
			"sales_order": ("in", sales_orders),
			"customer": customer,
			"docstatus": 1,
			"is_return": 0,
			"status": ("in", OPEN_STATUSES),
		},
		order_by="posting_date asc, creation asc",
		limit=1,
		pluck="name",
	)
	return oldest[0] if oldest else None


def validate_advance_invoice(advance_invoice: str, sales_orders: list[str], customer: str):
	invoice = frappe.db.get_value(
		"Advance Invoice",
		advance_invoice,
		["title", "docstatus", "is_return", "status", "customer", "sales_order"],
		as_dict=True,
	)
	if invoice.docstatus != 1 or invoice.is_return or invoice.status == "Return Issued":
		frappe.throw(
			_("Advance Invoice {0} must be submitted and must not be a Cancellation or have one.").format(
				invoice.title
			)
		)
	if invoice.customer != customer:
		frappe.throw(
			_("Advance Invoice {0} belongs to customer {1}, not to {2}.").format(
				invoice.title, invoice.customer, customer
			)
		)
	if invoice.sales_order not in sales_orders:
		frappe.throw(
			_("The payment must reference Sales Order {0} of Advance Invoice {1}.").format(
				invoice.sales_order, invoice.title
			)
		)
	if len(sales_orders) > 1:
		# The invoice counts the whole payment as paid, whatever it is allocated to.
		frappe.throw(
			_("A payment for Advance Invoice {0} can only reference Sales Order {1}, no other order.").format(
				invoice.title, invoice.sales_order
			)
		)


def warn_about_overpayment(doc):
	"""The final invoice states the whole payment as received on the Advance
	Invoice, with VAT at its rates, also the part above what it asked for."""
	invoice = frappe.db.get_value(
		"Advance Invoice", doc.advance_invoice, ["title", "outstanding_amount", "currency"], as_dict=True
	)
	paid = flt(doc.total_allocated_amount) + flt(doc.unallocated_amount)
	surplus = flt(paid - invoice.outstanding_amount, doc.precision("paid_amount"))
	if surplus <= 0:
		return

	frappe.msgprint(
		_(
			"This payment is {0} more than what is outstanding on Advance Invoice {1}. The final invoice will state the whole payment as received on {1}, with VAT at its rates. If the surplus does not belong to it, record it as a separate Payment Entry."
		).format(fmt_money(surplus, currency=invoice.currency), invoice.title),
		title=_("Overpayment"),
		indicator="orange",
	)
