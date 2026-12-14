"""Advance Invoices in the banking app's Bank Reconciliation Tool Beta.

Open Advance Invoices are offered as match candidates for deposits. Reconciling
one creates a Payment Entry against its Sales Order, linked to the invoice and
booked to the bank account of the transaction; banking then allocates that
Payment Entry to the Bank Transaction.

Both functions are hooks (see hooks.py). banking is imported only inside the
matching query, when banking itself called it, so the app works without it.
"""

import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
from erpnext.accounts.utils import get_account_currency
from frappe import _
from frappe.desk.form.load import send_link_titles  # v15 and v16
from frappe.query_builder.custom import ConstantColumn
from frappe.utils import flt
from pypika import Order

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	OPEN_STATUSES,
)

DOCTYPE = "Advance Invoice"


def get_matching_queries(
	bank_account: str,
	company: str,
	transaction,
	document_types: list,
	exact_match: bool = False,
	account_from_to: str | None = None,
	from_date=None,
	to_date=None,
	filter_by_reference_date: bool = False,
	from_reference_date=None,
	to_reference_date=None,
	common_filters: frappe._dict | None = None,
):
	"""`get_matching_queries` hook: open Advance Invoices for a deposit.

	Same columns and ranking as banking's unpaid Sales Invoice query. The invoice
	number (`title`) in the transaction description counts double: the customer
	is asked to state it.
	"""
	# ERPNext's own reconciliation tools call this hook too, but cannot reconcile an
	# Advance Invoice (it needs get_payment_entries below). Only banking gets rows.
	# ponytail: told apart by a key only banking's check_matching sets; a flag in
	# banking would be cleaner. ERPNext's tools still show the empty checkbox.
	called_by_banking = common_filters and "date" in common_filters
	if "advance_invoice" not in document_types or flt(transaction.deposit) <= 0 or not called_by_banking:
		return []

	from banking.klarna_kosma_integration.doctype.bank_reconciliation_tool_beta.bank_reconciliation_tool_beta import (
		MAX_QUERY_RESULTS,
	)
	from banking.klarna_kosma_integration.doctype.bank_reconciliation_tool_beta.utils import (
		amount_rank_condition,
		get_description_match_condition,
		ref_equality_condition,
	)

	frappe.has_permission(DOCTYPE, throw=True)
	invoice = frappe.qb.DocType(DOCTYPE)

	# What get_payment_entries books. banking's common_filters.amount can include a
	# deposit fee, which is only booked for unpaid Sales and Purchase Invoices.
	amount = flt(transaction.unallocated_amount)
	amount_rank = amount_rank_condition(invoice.outstanding_amount, amount)

	party_filter = invoice.customer == transaction.party
	party_rank = frappe.qb.terms.Case().when(party_filter, 1).else_(0)

	date_condition = (invoice.posting_date == transaction.date) | (invoice.due_date == transaction.date)
	date_rank = frappe.qb.terms.Case().when(date_condition, 1).else_(0)

	reference_rank = ref_equality_condition(invoice.title, transaction.reference_number)
	number_in_description = get_description_match_condition(transaction.description, invoice, "title")

	rank = reference_rank + party_rank + amount_rank + date_rank + number_in_description * 2 + 1

	query = (
		frappe.qb.from_(invoice)
		.select(
			rank.as_("rank"),
			ConstantColumn(DOCTYPE).as_("doctype"),
			invoice.name,
			invoice.outstanding_amount.as_("paid_amount"),
			invoice.title.as_("reference_no"),
			invoice.posting_date.as_("reference_date"),
			invoice.customer.as_("party"),
			ConstantColumn("Customer").as_("party_type"),
			invoice.customer_name.as_("party_name"),
			invoice.posting_date,
			invoice.currency,
			party_rank.as_("party_match"),
			amount_rank.as_("amount_match"),
			date_rank.as_("date_match"),
			# Present, so banking's check_matching does not add its own description rank
			number_in_description.as_("name_in_desc_match"),
			reference_rank.as_("reference_number_match"),
		)
		.where(invoice.docstatus == 1)
		.where(invoice.company == company)
		# Payments are booked in the invoice currency only (see get_payment_entries)
		.where(invoice.currency == get_account_currency(bank_account))
		# Excludes paid invoices, Stornos ("Return") and invoices with one ("Return Issued")
		.where(invoice.status.isin(OPEN_STATUSES))
		.where(invoice.outstanding_amount > 0)
		.orderby(rank, order=Order.desc)
		.limit(MAX_QUERY_RESULTS)
	)

	if exact_match:
		query = query.where(invoice.outstanding_amount == amount)
	# banking sets common_filters.exact_party_match in its own hook, which may run after this one
	if "exact_party_match" in document_types:
		query = query.where(party_filter)

	# The tool shows the voucher as a link: send the invoice numbers as link titles,
	# so it shows them instead of the hash names.
	# ponytail: runs the query a second time; banking runs the returned query itself.
	send_link_titles({f"{DOCTYPE}::{row.name}": row.reference_no for row in query.run(as_dict=True)})

	return [query]


def get_payment_entries(bt, vouchers: list, reconcile_multi_party: bool = False, extra_params=None, **kwargs):
	"""`get_payment_entries` hook: replace the selected Advance Invoices with one
	submitted Payment Entry each.

	In the order given, each invoice gets its outstanding amount until the
	transaction's unallocated amount is used up; invoices after that get nothing.
	What the invoices do not need stays unallocated on the transaction.
	"""
	advance_invoices = [
		voucher["payment_name"] for voucher in vouchers if voucher["payment_doctype"] == DOCTYPE
	]
	if not advance_invoices:
		return None

	# banking's own handler leaves a selection alone when it contains a doctype it
	# does not know, so the other vouchers would reach the transaction unconverted.
	if len(advance_invoices) != len(vouchers):
		frappe.throw(_("Advance Invoices cannot be reconciled together with other vouchers."))
	if flt(bt.deposit) <= 0:
		frappe.throw(_("Advance Invoices can only be reconciled with a deposit."))

	bank_gl_account = frappe.db.get_value("Bank Account", bt.bank_account, "account")
	bank_currency = get_account_currency(bank_gl_account)
	precision = bt.precision("unallocated_amount")
	remaining = flt(bt.unallocated_amount, precision)

	payments = []
	for name in advance_invoices:
		if remaining <= 0:
			break

		# Locked: two users reconciling the same invoice must not both pay it.
		invoice = frappe.get_doc(DOCTYPE, name, for_update=True)
		invoice.check_permission("read")
		if invoice.currency != bank_currency:
			frappe.throw(
				_("Advance Invoice {0} is in {1}, the bank account in {2}.").format(
					invoice.title, invoice.currency, bank_currency
				)
			)
		if invoice.status not in OPEN_STATUSES or flt(invoice.outstanding_amount) <= 0:
			frappe.throw(_("Advance Invoice {0} has no outstanding amount.").format(invoice.title))

		amount = min(flt(invoice.outstanding_amount, precision), remaining)
		remaining = flt(remaining - amount, precision)

		# Like make_payment_entry in the Advance Invoice controller, but booked to the
		# bank account of the transaction, which that function cannot take.
		payment_entry = get_payment_entry(
			"Sales Order",
			invoice.sales_order,
			party_amount=amount,
			bank_account=bank_gl_account,
			reference_date=bt.date,
		)
		payment_entry.advance_invoice = invoice.name
		payment_entry.reference_no = invoice.title
		payment_entry.posting_date = bt.date
		payment_entry.bank_account = bt.bank_account
		payment_entry.submit()

		payments.append(
			{"payment_doctype": "Payment Entry", "payment_name": payment_entry.name, "amount": amount}
		)

	return payments
