"""Payment Entry for an Advance Invoice.

The payment is an ordinary Payment Entry against the Sales Order; the custom
field ``advance_invoice`` links it to the invoice it pays. Outstanding amount
and status of that invoice follow the payment on submit and cancel.
"""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money, get_link_to_form

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	OPEN_STATUSES,
)


def validate(doc, method=None):
	if doc.payment_type != "Receive" or doc.party_type != "Customer":
		return

	sales_orders = list(
		{ref.reference_name for ref in doc.references if ref.reference_doctype == "Sales Order"}
	)
	if doc.advance_invoice:
		validate_advance_invoice(doc, sales_orders)
		# On the draft only, not again on submit.
		if doc.docstatus == 0:
			warn_about_overpayment(doc)
	# Only on a new payment: a user who saves again without choosing means it.
	elif doc.is_new() and sales_orders:
		point_to_open_advance_invoices(doc, sales_orders)


def on_submit(doc, method=None):
	update_advance_invoice(doc)


def on_cancel(doc, method=None):
	update_advance_invoice(doc)


def update_advance_invoice(doc):
	if doc.advance_invoice:
		frappe.get_doc("Advance Invoice", doc.advance_invoice).update_outstanding_amount()


def get_open_advance_invoices(sales_orders: list[str], customer: str) -> list:
	"""Open Advance Invoices of these orders, oldest first: ``name`` and ``title``."""
	return frappe.get_all(
		"Advance Invoice",
		filters={
			"sales_order": ("in", sales_orders),
			"customer": customer,
			"docstatus": 1,
			"is_return": 0,
			"status": ("in", OPEN_STATUSES),
		},
		fields=["name", "title"],
		order_by="posting_date asc, creation asc",
	)


def point_to_open_advance_invoices(doc, sales_orders: list[str]):
	"""The app does not guess which Advance Invoice a payment without a link is for."""
	invoices = get_open_advance_invoices(sales_orders, doc.party)
	if not invoices:
		return

	frappe.msgprint(
		_(
			"""This payment references a Sales Order with open Advance Invoices: {0}. If the payment is for one of them, select it in the field "Advance Invoice" before submitting."""
		).format(
			", ".join(
				get_link_to_form("Advance Invoice", invoice.name, invoice.title) for invoice in invoices
			)
		),
		title=_("Open Advance Invoices"),
		indicator="orange",
	)


def validate_advance_invoice(doc, sales_orders: list[str]):
	"""Only at validate: ERPNext moves the references of a submitted payment to the
	invoices that deduct it without validating it."""
	invoice = frappe.db.get_value(
		"Advance Invoice",
		doc.advance_invoice,
		["title", "docstatus", "is_return", "status", "customer", "sales_order"],
		as_dict=True,
	)
	if invoice.docstatus != 1 or invoice.is_return or invoice.status == "Return Issued":
		frappe.throw(
			_("Advance Invoice {0} must be submitted and must not be a Cancellation or have one.").format(
				invoice.title
			)
		)
	if invoice.customer != doc.party:
		frappe.throw(
			_("Advance Invoice {0} belongs to customer {1}, not to {2}.").format(
				invoice.title, invoice.customer, doc.party
			)
		)
	if invoice.sales_order not in sales_orders:
		frappe.throw(
			_("The payment must reference Sales Order {0} of Advance Invoice {1}.").format(
				invoice.sales_order, invoice.title
			)
		)
	foreign_references = get_foreign_references(doc.references, invoice.sales_order)
	if foreign_references:
		# The invoice counts the whole payment as paid, whatever it is allocated to.
		frappe.throw(
			_(
				"A payment for Advance Invoice {0} can only reference Sales Order {1} and its Sales Invoices, not {2}. Pay the other documents with a separate Payment Entry."
			).format(invoice.title, invoice.sales_order, ", ".join(foreign_references))
		)


def get_foreign_references(references: list, sales_order: str) -> list[str]:
	"""The documents referenced other than the order and the Sales Invoices that bill it."""
	invoices = [ref.reference_name for ref in references if ref.reference_doctype == "Sales Invoice"]
	billing = invoices and frappe.get_all(
		"Sales Invoice Item",
		filters=[
			["Sales Invoice Item", "parent", "in", invoices],
			["Sales Invoice Item", "sales_order", "=", sales_order],
		],
		pluck="parent",
	)
	return list(
		dict.fromkeys(
			ref.reference_name
			for ref in references
			if not (ref.reference_doctype == "Sales Order" and ref.reference_name == sales_order)
			and not (ref.reference_doctype == "Sales Invoice" and ref.reference_name in billing)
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
