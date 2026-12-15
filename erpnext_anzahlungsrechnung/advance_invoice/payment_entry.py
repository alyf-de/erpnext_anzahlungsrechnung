"""Payment Entry for an Advance Invoice.

The payment is an ordinary Payment Entry against the Sales Order; the custom
field ``advance_invoice`` links it to the invoice it pays. Outstanding amount
and status of that invoice follow the payment on submit and cancel.
"""

import frappe
from frappe import _

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	OPEN_STATUSES,
)


def validate(doc, method=None):
	if doc.payment_type != "Receive" or doc.party_type != "Customer":
		return

	sales_orders = [ref.reference_name for ref in doc.references if ref.reference_doctype == "Sales Order"]
	# Only on a new payment: a user who cleared the link on a saved one means it.
	if not doc.advance_invoice and doc.is_new():
		doc.advance_invoice = get_oldest_open_advance_invoice(sales_orders, doc.party)
	if doc.advance_invoice:
		validate_advance_invoice(doc.advance_invoice, sales_orders, doc.party)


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
