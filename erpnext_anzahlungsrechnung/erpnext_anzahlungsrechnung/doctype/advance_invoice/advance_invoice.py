# Copyright (c) 2026, ALYF GmbH and contributors
# For license information, please see license.txt

"""Advance Invoice (Anzahlungsrechnung).

A frozen, complete invoice that posts nothing: no revenue, receivable or VAT
entries, and no billing against the Sales Order via ``so_detail``. The customer
pays it with a Payment Entry against the Sales Order (ERPNext's advance
mechanism); the custom field ``Payment Entry.advance_invoice`` ties the payment
to this document. See ``advance_invoice/payment_entry.py``.
"""

import datetime

import frappe
from erpnext.accounts.party import get_party_account_currency
from erpnext.controllers.selling_controller import SellingController
from frappe import _
from frappe.model.mapper import get_mapped_doc
from frappe.model.naming import make_autoname, revert_series_if_last
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, flt, fmt_money, formatdate, getdate, today

OPEN_STATUSES = ("Unpaid", "Partly Paid", "Overdue")
# ponytail: percentage lines are rounded per tax rate, so their sum can miss the
# order's net total by a few cents. Fixed in document currency.
ROUNDING_TOLERANCE = 0.05


class AdvanceInvoice(SellingController):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from erpnext.accounts.doctype.payment_schedule.payment_schedule import PaymentSchedule
		from erpnext.accounts.doctype.sales_taxes_and_charges.sales_taxes_and_charges import (
			SalesTaxesandCharges,
		)
		from frappe.types import DF

		from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice_item.advance_invoice_item import (
			AdvanceInvoiceItem,
		)

		additional_discount_percentage: DF.Float
		address_display: DF.SmallText | None
		amended_from: DF.Link | None
		apply_discount_on: DF.Literal["", "Grand Total", "Net Total"]
		base_discount_amount: DF.Currency
		base_grand_total: DF.Currency
		base_in_words: DF.Data | None
		base_net_total: DF.Currency
		base_rounded_total: DF.Currency
		base_rounding_adjustment: DF.Currency
		base_total: DF.Currency
		base_total_taxes_and_charges: DF.Currency
		buyer_reference: DF.Data | None
		company: DF.Link
		company_address: DF.Link
		company_address_display: DF.SmallText | None
		company_contact_person: DF.Link | None
		company_tax_id: DF.Data | None
		contact_display: DF.SmallText | None
		contact_email: DF.Data | None
		contact_person: DF.Link | None
		conversion_rate: DF.Float
		currency: DF.Link
		customer: DF.Link
		customer_address: DF.Link | None
		customer_name: DF.Data | None
		delivery_date: DF.Date | None
		disable_rounded_total: DF.Check
		discount_amount: DF.Currency
		due_date: DF.Date | None
		einvoice_is_correct: DF.Check
		einvoice_profile: DF.Literal["", "BASIC", "EN 16931", "EXTENDED", "XRECHNUNG"]
		from_date: DF.Date | None
		grand_total: DF.Currency
		ignore_pricing_rule: DF.Check
		in_words: DF.Data | None
		is_closed: DF.Check
		is_return: DF.Check
		items: DF.Table[AdvanceInvoiceItem]
		language: DF.Data | None
		letter_head: DF.Link | None
		naming_series: DF.Literal["ARE-.YYYY.-.#####"]
		net_total: DF.Currency
		other_charges_calculation: DF.LongText | None
		outstanding_amount: DF.Currency
		payment_schedule: DF.Table[PaymentSchedule]
		payment_terms_template: DF.Link | None
		plc_conversion_rate: DF.Float
		po_date: DF.Date | None
		po_no: DF.Data | None
		posting_date: DF.Date
		price_list_currency: DF.Link | None
		return_against: DF.Link | None
		rounded_total: DF.Currency
		rounding_adjustment: DF.Currency
		sales_order: DF.Link
		select_print_heading: DF.Link | None
		selling_price_list: DF.Link | None
		shipping_address: DF.SmallText | None
		shipping_address_name: DF.Link | None
		shipping_rule: DF.Link | None
		status: DF.Literal[
			"Draft",
			"Unpaid",
			"Paid",
			"Partly Paid",
			"Overdue",
			"Closed",
			"Cancelled",
			"Return",
			"Return Issued",
		]
		tax_category: DF.Link | None
		tax_exemption_reason: DF.SmallText | None
		tax_id: DF.Data | None
		taxes: DF.Table[SalesTaxesandCharges]
		taxes_and_charges: DF.Link | None
		tc_name: DF.Link | None
		terms: DF.TextEditor | None
		title: DF.Data | None
		to_date: DF.Date | None
		total: DF.Currency
		total_qty: DF.Float
		total_taxes_and_charges: DF.Currency
		validation_errors: DF.Text | None
		validation_warnings: DF.Text | None
	# end: auto-generated types

	def validate(self):
		if self.is_return:
			self.validate_return()
		if self.amended_from and self.docstatus == 0:
			# Desk's Amend copies no-copy fields: the number and the close flag of the cancelled original.
			# On submit docstatus is already 1, so the title set here stays the placeholder until make_autoname.
			self.title = self.name
			self.is_closed = 0
		# Placeholder until submit, so links to a draft show something.
		# Not in before_insert: the hash name is not set there yet.
		self.title = self.title or self.name
		if self._action == "submit":
			# Before the e-invoice validation (a doc_events hook) builds the XML.
			# A failed submit rolls the series counter back.
			self.title = make_autoname(self.naming_series, doc=self)
		# The terms come from the user or the order's rule, not from the customer's default:
		# a default filled in here would replace the order's rule when the schedule is rebuilt.
		self.dont_update_if_missing.append("payment_terms_template")
		self.set_missing_values(for_validate=True)
		self.validate_receivable_currency()
		self.set_customer_address()
		self.calculate_taxes_and_totals()
		# After the totals: both compare them.
		if self.is_return:
			self.validate_cancels_in_full()
		elif flt(self.net_total) <= 0:
			frappe.throw(_("An Advance Invoice needs a positive amount. Use Get Items from Sales Order."))
		# The mapping copies the order's words.
		self.set_total_in_words()
		self.validate_with_sales_order()
		self.validate_from_to_dates("from_date", "to_date")
		self.set_payment_schedule()
		self.set_due_date()
		self.calculate_outstanding_amount()
		self.set_status()

	def after_delete(self):
		# The number is in the title, not in the name, so Frappe does not hand it back itself.
		if self.docstatus == 2:
			revert_series_if_last(self.naming_series, self.title, self)

	def validate_return(self):
		"""A return (Storno) must mirror a submitted Advance Invoice that no final
		invoice has deducted yet. It may be paid: the payment stays an advance."""
		if not self.return_against:
			frappe.throw(_("Return Against is required when Is Return is set."))

		original = frappe.get_doc("Advance Invoice", self.return_against)
		if original.docstatus != 1:
			frappe.throw(_("Return Against {0} must be submitted.").format(original.title))
		if original.is_return:
			frappe.throw(_("Cannot return a return. {0} is itself a Cancellation.").format(original.title))

		for fieldname in ("customer", "company", "sales_order"):
			if self.get(fieldname) != original.get(fieldname):
				frappe.throw(
					_("{0} must match {1} on {2}.").format(
						_(self.meta.get_label(fieldname)), original.get(fieldname), original.title
					)
				)

		for row in self.items:
			if flt(row.qty) >= 0:
				frappe.throw(
					_("Row {0}: quantity must be negative on a Cancellation Invoice.").format(row.idx)
				)

		deducted_on = frappe.get_all(
			"Sales Invoice Advance",
			filters=[
				["Sales Invoice Advance", "advance_invoice", "=", original.name],
				["Sales Invoice Advance", "docstatus", "=", 1],
				["Sales Invoice Advance", "allocated_amount", ">", 0],
			],
			pluck="parent",
			limit=1,
		)
		if deducted_on:
			# That invoice states this one's number and VAT.
			frappe.throw(
				_("Cannot create a Cancellation Invoice: {0} is deducted on Sales Invoice {1}.").format(
					original.title, deducted_on[0]
				)
			)

		existing_return = frappe.db.get_value(
			"Advance Invoice",
			{
				"return_against": self.return_against,
				"is_return": 1,
				"docstatus": 1,
				"name": ("!=", self.name),
			},
			"title",
		)
		if existing_return:
			frappe.throw(
				_("A Cancellation Invoice already exists against {0}: {1}").format(
					original.title, existing_return
				)
			)

	def calculate_taxes_and_totals(self):
		# ERPNext's calculate_taxes_and_totals has hard-coded doctype lists.
		# Pretend to be a "Sales Order" for the duration of the call:
		#  - the selling list in calculate_totals contains Sales Order, so the
		#    purchase branch (which reads `tax.category`) is skipped;
		#  - the SI/PI-only branch in calculate() does not, so
		#    `calculate_total_advance` (which needs an `advances` table) is skipped;
		#  - Sales Order has no `return_against`, so it is cleared meanwhile.
		# ponytail: never rounded. Outstanding amount, print and payment all use the grand
		# total; honour the rounded total in all of them if a site needs cash rounding.
		self.disable_rounded_total = 1
		original_doctype = self.doctype
		original_return_against = self.return_against
		self.doctype = "Sales Order"
		self.return_against = None
		try:
			super().calculate_taxes_and_totals()
		finally:
			self.doctype = original_doctype
			self.return_against = original_return_against

	def set_payment_schedule(self):
		"""Always exactly one row; the e-invoice reads the due date only from there."""
		# A template on the draft is the user's choice: the standard code builds from it.
		# The order's rule applies at creation (see make_advance_invoice), and without a template.
		if not self.is_return and not self.payment_schedule and not self.payment_terms_template:
			self.set_due_date_from_sales_order()

		for row in self.payment_schedule:
			if row.due_date and getdate(row.due_date) < getdate(self.posting_date):
				row.due_date = self.posting_date

		super().set_payment_schedule()

		if len(self.payment_schedule) != 1:
			frappe.throw(_("An Advance Invoice needs exactly one row in its Payment Schedule."))

		# Only what was received counts on the final invoice, with the VAT in it;
		# a discount on the advance would state more than that.
		if flt(self.payment_schedule[0].discount):
			frappe.throw(
				_(
					"The payment term of an Advance Invoice cannot grant an early-payment discount. Grant the discount on the final invoice."
				)
			)

		# A template with several terms is not rebuilt while the schedule has a row.
		if (
			self.payment_terms_template
			and frappe.db.count("Payment Terms Template Detail", {"parent": self.payment_terms_template}) != 1
		):
			frappe.throw(
				_(
					"Payment Terms Template {0} does not have exactly one term. Several terms are not possible on an Advance Invoice."
				).format(self.payment_terms_template)
			)

	def set_due_date_from_sales_order(self):
		"""Fill the payment schedule by the due date rule:

		1. The order's payment schedule has a row this invoice covers (all rows
		   but the last, which belongs to the final invoice): that row's date,
		   never before the posting date.
		2. Otherwise, if the order's payment terms template has a single term
		   without early-payment discount: that term, applied to this invoice's
		   posting date.
		3. Otherwise: posting date plus *Credit Days* from the settings.
		"""
		sales_order = frappe.get_doc("Sales Order", self.sales_order)
		plan_row, _share = get_next_plan_row(sales_order)

		if plan_row:
			self.payment_terms_template = None
			self.append(
				"payment_schedule",
				{
					# A term with early-payment discount would bring the discount along.
					"payment_term": None if flt(plan_row.discount) else plan_row.payment_term,
					"description": None if flt(plan_row.discount) else plan_row.description,
					"mode_of_payment": plan_row.mode_of_payment,
					"due_date": max(getdate(plan_row.due_date), getdate(self.posting_date)),
					"invoice_portion": 100,
				},
			)
		elif has_single_term(sales_order.payment_terms_template):
			# AccountsController.set_payment_schedule builds the row from the template.
			self.payment_terms_template = sales_order.payment_terms_template
		else:
			self.payment_terms_template = None
			# The default of the field applies while the settings were never saved.
			credit_days = frappe.get_cached_doc("Advance Invoice Settings").credit_days
			self.append(
				"payment_schedule",
				{"due_date": add_days(self.posting_date, credit_days), "invoice_portion": 100},
			)

	def on_submit(self):
		if self.is_return:
			frappe.get_doc("Advance Invoice", self.return_against).update_outstanding_amount()
		update_advance_invoiced(self.sales_order)

	def on_cancel(self):
		self.set_status(update=True)
		if self.is_return:
			frappe.get_doc("Advance Invoice", self.return_against).update_outstanding_amount()
		update_advance_invoiced(self.sales_order)

	def before_cancel(self):
		if self.is_return:
			original = frappe.get_doc("Advance Invoice", self.return_against)
			# That invoice states the payment as a plain one, without the original's number and VAT.
			payments = frappe.get_all(
				"Payment Entry", filters={"advance_invoice": original.name, "docstatus": 1}, pluck="name"
			)
			deducted_on = frappe.get_all(
				"Sales Invoice Advance",
				filters=[
					["Sales Invoice Advance", "reference_type", "=", "Payment Entry"],
					["Sales Invoice Advance", "reference_name", "in", payments],
					["Sales Invoice Advance", "docstatus", "=", 1],
					["Sales Invoice Advance", "allocated_amount", ">", 0],
				],
				pluck="parent",
				limit=1,
			)
			if deducted_on:
				frappe.throw(
					_(
						"The Cancellation Invoice cannot be cancelled because Sales Invoice {0} has already deducted the payment of {1}."
					).format(deducted_on[0], original.title)
				)
			# Cancelling a return counts the original again.
			original.validate_order_limit()

	def validate_cancels_in_full(self):
		"""A submitted return clears the whole original, so it must credit all of it."""
		original = frappe.db.get_value(
			"Advance Invoice", self.return_against, ["title", "grand_total", "net_total"], as_dict=True
		)
		# Net as well: the same gross can split into another net and VAT.
		if any(
			flt(self.get(fieldname) + original.get(fieldname), self.precision(fieldname)) != 0
			for fieldname in ("grand_total", "net_total")
		):
			frappe.throw(
				_("A Cancellation Invoice must cancel {0} in full: {1}.").format(
					original.title, fmt_money(-original.grand_total, currency=self.currency)
				)
			)

	def validate_with_sales_order(self):
		# Company, customer and currency are fetched from the order (fetch_from), but not
		# when a saved draft is submitted, so they are checked too. The price list is not.
		# ponytail: customer_name and tax_id follow the customer only while the field
		# sales_order stays above customer in the form: links are fetched in field order.
		sales_order = frappe.db.get_value(
			"Sales Order",
			self.sales_order,
			["company", "customer", "currency", "docstatus", "status"],
			as_dict=True,
		)
		# As ERPNext's Sales Invoice; a Cancellation Invoice stays possible.
		if not self.is_return and (sales_order.docstatus != 1 or sales_order.status in ("Closed", "On Hold")):
			frappe.throw(
				_(
					"Sales Order {0} is {1}. An Advance Invoice needs a submitted Sales Order that is neither closed nor on hold."
				).format(self.sales_order, _(sales_order.status))
			)
		if sales_order.company != self.company:
			frappe.throw(_("Company must match Sales Order {0}").format(self.sales_order))
		if sales_order.customer != self.customer:
			frappe.throw(_("Customer must match Sales Order {0}").format(self.sales_order))
		if sales_order.currency != self.currency:
			frappe.throw(_("Currency must match Sales Order {0}").format(self.sales_order))
		for row in self.items:
			if row.sales_order and row.sales_order != self.sales_order:
				frappe.throw(
					_(
						"Row {0} belongs to Sales Order {1}. Use Get Items from Sales Order to replace the items."
					).format(row.idx, row.sales_order)
				)
		if not self.is_return:
			validate_not_fully_billed(self.sales_order)
			self.validate_order_limit()

	def validate_order_limit(self):
		"""What final invoices billed and the Advance Invoices still open may not add up to
		more than the order's net total."""
		billed, open_advances, left = get_left_to_invoice(self.sales_order, exclude=self.name)
		if flt(self.net_total) > left + ROUNDING_TOLERANCE:
			frappe.throw(
				_(
					"Advance Invoices cannot exceed what is left to bill of Sales Order {0} (net amounts). Billed by final invoices: {1}, not yet deducted Advance Invoices: {2}, left: {3}."
				).format(
					self.sales_order,
					fmt_money(billed, currency=self.currency),
					fmt_money(open_advances, currency=self.currency),
					fmt_money(left, currency=self.currency),
				)
			)

	def validate_receivable_currency(self):
		# ponytail: no currency conversion. Payments are booked in the currency of the
		# receivable account; compared with an invoice in another currency, exchange
		# differences would leave the status "Partly Paid" for good. Lift this when a
		# customer needs it.
		receivable_currency = get_party_account_currency("Customer", self.customer, self.company)
		if receivable_currency != self.currency:
			frappe.throw(
				_(
					"The receivable account of customer {0} is in {1}, the Advance Invoice in {2}. Advance Invoices need both in the same currency."
				).format(self.customer, receivable_currency, self.currency)
			)

	def set_status(self, update=False, status=None):
		outstanding_amount = flt(self.outstanding_amount, self.precision("outstanding_amount"))

		if not status:
			if self.docstatus == 2:
				status = "Cancelled"
			elif self.docstatus == 1:
				if self.is_return:
					status = "Return"
				elif self.has_submitted_return():
					status = "Return Issued"
				elif outstanding_amount <= 0:
					status = "Paid"
				elif self.is_closed or is_fully_billed(self.sales_order):
					status = "Closed"
				elif getdate(self.due_date) < getdate():
					status = "Overdue"
				elif outstanding_amount < flt(self.grand_total):
					status = "Partly Paid"
				else:
					status = "Unpaid"
			else:
				status = "Draft"

		if not update:
			self.status = status
		elif status != self.status:
			self.db_set("status", status)

	def calculate_outstanding_amount(self):
		"""Grand total minus what the customer paid, never below zero: an
		overpayment stays a plain advance on the Sales Order."""
		if self.is_return or self.has_submitted_return():
			self.outstanding_amount = 0
			return

		precision = self.precision("outstanding_amount")
		unpaid = flt(self.grand_total, precision) - flt(self.get_paid_amount(), precision)
		self.outstanding_amount = max(unpaid, 0)

	def update_outstanding_amount(self):
		"""Recalculate and persist outstanding amount and status. Called when a
		linked Payment Entry or a return is submitted or cancelled."""
		self.calculate_outstanding_amount()
		self.db_set("outstanding_amount", self.outstanding_amount)
		self.set_status(update=True)

	def has_submitted_return(self):
		return bool(
			frappe.db.exists(
				"Advance Invoice",
				{"return_against": self.name, "is_return": 1, "docstatus": 1},
			)
		)

	def get_paid_amount(self):
		"""Sum of what submitted Payment Entries linked to this invoice credited
		to the customer (paid amount plus deductions such as bank fees).

		Read from the payment header, not from its references: ERPNext moves a
		reference from the Sales Order to the final Sales Invoice when that
		invoice consumes the advance, and removes it again when the invoice is
		cancelled or unreconciled. The customer has paid either way.
		"""
		payment_entry = frappe.qb.DocType("Payment Entry")
		result = (
			frappe.qb.from_(payment_entry)
			.select(Sum(payment_entry.total_allocated_amount + payment_entry.unallocated_amount))
			.where(
				(payment_entry.advance_invoice == self.name)
				& (payment_entry.docstatus == 1)
				& (payment_entry.payment_type == "Receive")
			)
		).run()
		return flt(result[0][0])


def update_overdue_advance_invoices():
	"""Daily: re-evaluate the status of open invoices that are past due."""
	for name in frappe.get_all(
		"Advance Invoice",
		filters={"docstatus": 1, "status": ("in", ("Unpaid", "Partly Paid")), "due_date": ("<", today())},
		pluck="name",
	):
		frappe.get_doc("Advance Invoice", name).set_status(update=True)


def get_invoiced_advances(sales_order: str) -> list:
	"""Submitted Advance Invoices of the order that were not cancelled by a return."""
	return frappe.get_all(
		"Advance Invoice",
		filters={
			"sales_order": sales_order,
			"docstatus": 1,
			"is_return": 0,
			"status": ("!=", "Return Issued"),
		},
		fields=["name", "net_total", "grand_total", "outstanding_amount", "status"],
	)


def get_left_to_invoice(sales_order: str, exclude: str | None = None) -> tuple[float, float, float]:
	"""Net amount of the order left to invoice in advance: its net total minus what final
	invoices billed, minus the net of the Advance Invoices (other than ``exclude``) that no
	final invoice has deducted yet. Returns billed, open and left."""
	net_total, per_billed = frappe.db.get_value("Sales Order", sales_order, ["net_total", "per_billed"])
	# ponytail: the order's "% Amount Billed". With prices including tax and mixed rates a partial
	# final invoice by line skews it by the VAT difference; sum net_amount per line if that matters.
	billed = flt(net_total) * flt(per_billed) / 100

	advances = [advance for advance in get_invoiced_advances(sales_order) if advance.name != exclude]
	deducted = {}
	# An empty list would match every payment without an Advance Invoice.
	if advances:
		# Gross: what the payments of each Advance Invoice are allocated to Sales Invoices.
		for row in frappe.get_all(
			"Payment Entry",
			filters=[
				["Payment Entry", "advance_invoice", "in", [advance.name for advance in advances]],
				["Payment Entry", "docstatus", "=", 1],
				["Payment Entry", "payment_type", "=", "Receive"],
				["Payment Entry Reference", "reference_doctype", "=", "Sales Invoice"],
			],
			fields=["advance_invoice", "`tabPayment Entry Reference`.allocated_amount"],
		):
			deducted[row.advance_invoice] = deducted.get(row.advance_invoice, 0) + flt(row.allocated_amount)

	open_advances = 0
	for advance in advances:
		# A closed one is not paid (any more); what was paid stays an advance.
		gross = flt(advance.grand_total) - (
			flt(advance.outstanding_amount) if advance.status == "Closed" else 0
		)
		open_gross = max(0, gross - deducted.get(advance.name, 0))
		open_advances += open_gross * flt(advance.net_total) / flt(advance.grand_total)

	return billed, open_advances, flt(net_total) - billed - open_advances


def update_advance_invoiced(sales_order: str):
	"""Store the sum billed in advance on the Sales Order (custom field)."""
	advance_invoiced = sum(flt(advance.grand_total) for advance in get_invoiced_advances(sales_order))
	frappe.db.set_value("Sales Order", sales_order, "advance_invoiced", advance_invoiced)
	# A form opened before would refuse to save.
	frappe.get_doc("Sales Order", sales_order).notify_update()


def get_next_plan_row(sales_order) -> tuple:
	"""Return the first row of the order's payment schedule that the submitted
	Advance Invoices do not cover yet, and the share (in percent of the order's
	net total) still open up to and including that row.

	The last row belongs to the final invoice and is never returned.
	"""
	rows = sales_order.payment_schedule[:-1]
	if not rows or not flt(sales_order.net_total):
		return None, 0

	invoiced_net = sum(flt(advance.net_total) for advance in get_invoiced_advances(sales_order.name))
	invoiced_share = invoiced_net / flt(sales_order.net_total) * 100
	cumulative_share = 0
	for row in rows:
		cumulative_share += flt(row.invoice_portion)
		open_share = flt(cumulative_share - invoiced_share, 2)
		if open_share > 0:
			return row, open_share

	return None, 0


def has_only_percentage(sales_order: str) -> bool:
	"""A discount on the grand total or a fixed amount cannot follow the lines of the
	items mode; a percentage on the net total can."""
	discount_amount, percentage, apply_discount_on = frappe.db.get_value(
		"Sales Order", sales_order, ["discount_amount", "additional_discount_percentage", "apply_discount_on"]
	)
	return bool(flt(discount_amount)) and not (flt(percentage) and apply_discount_on == "Net Total")


def has_single_term(payment_terms_template: str | None) -> bool:
	"""A single term without early-payment discount: the discount of the order is
	for the final invoice."""
	if not payment_terms_template:
		return False
	discounts = frappe.get_all(
		"Payment Terms Template Detail", filters=[["parent", "=", payment_terms_template]], pluck="discount"
	)
	return len(discounts) == 1 and not flt(discounts[0])


@frappe.whitelist()
def get_dialog_data(sales_order: str) -> dict:
	"""Prefill and info line for the "Create Advance Invoice" dialog."""
	order = frappe.get_doc("Sales Order", sales_order)
	order.check_permission("read")
	# The sums below are figures of Advance Invoices.
	frappe.has_permission("Advance Invoice", "read", throw=True)

	advances = get_invoiced_advances(sales_order)
	if len(order.payment_schedule) > 1:
		_plan_row, percentage = get_next_plan_row(order)
	elif advances:
		# The default is meant for the first advance only.
		percentage = None
	else:
		percentage = flt(frappe.db.get_single_value("Advance Invoice Settings", "default_percentage"))
	if percentage and flt(order.net_total):
		# Not more than the limit allows, rounded down.
		_billed, _open, left = get_left_to_invoice(sales_order)
		percentage = min(percentage, max(0, int(left / flt(order.net_total) * 10000) / 100))

	return {
		"percentage": percentage or None,
		"currency": order.currency,
		"order_total": order.rounded_total or order.grand_total,
		"invoiced": sum(flt(advance.grand_total) for advance in advances),
		"received": sum(flt(advance.grand_total) - flt(advance.outstanding_amount) for advance in advances),
		"only_percentage": has_only_percentage(sales_order),
	}


def is_fully_billed(sales_order: str) -> bool:
	return flt(frappe.db.get_value("Sales Order", sales_order, "per_billed")) >= 100


def validate_not_fully_billed(sales_order: str):
	if is_fully_billed(sales_order):
		frappe.throw(_("Sales Order {0} is fully billed.").format(sales_order))


@frappe.whitelist()
def set_closed(name: str, closed: int):
	"""Close an Advance Invoice that will not be paid (any more), or re-open it."""
	advance_invoice = frappe.get_doc("Advance Invoice", name)
	advance_invoice.check_permission("write")
	if advance_invoice.docstatus != 1 or advance_invoice.is_return:
		frappe.throw(_("Only a submitted Advance Invoice that is not a Cancellation can be closed."))
	advance_invoice.db_set("is_closed", int(closed))
	advance_invoice.set_status(update=True)


@frappe.whitelist()
def make_advance_invoice(
	source_name: str, target_doc: str | dict | None = None, args: str | dict | None = None
):
	"""Map a submitted Sales Order to an Advance Invoice.

	``args["mode"]``:
	- "items": copy the order lines (default).
	- "percentage": one line per item tax template, billing ``args["percentage"]``
	  percent of that group's net amount.

	``args`` arrives as an argument from ``frappe.model.mapper.map_docs`` (form:
	"Get Items from Sales Order", maps into the open draft) and through
	``frappe.flags.args`` from ``frappe.model.open_mapped_doc`` (Sales Order).
	"""
	# Before anything about the order is told; get_mapped_doc checks it only later.
	frappe.has_permission("Sales Order", "read", source_name, throw=True)
	validate_not_fully_billed(source_name)

	args = frappe.parse_json(args or frappe.flags.args or {})
	mode = args.get("mode") or "items"
	percentage = flt(args.get("percentage"))
	if mode == "percentage" and not 0 < percentage <= 100:
		frappe.throw(_("Percentage must be between 0 and 100."))
	if mode == "items" and has_only_percentage(source_name):
		frappe.throw(
			_(
				"The Sales Order has a discount on the grand total or a fixed discount amount. Only a percentage can be invoiced in advance."
			)
		)

	def postprocess(source, target):
		# No-copy on the order. Set, not mapped: the mapper skips an empty date, and
		# "Get Items from Sales Order" takes everything from the order again.
		target.delivery_date = source.delivery_date
		target.from_date = source.from_date
		target.to_date = source.to_date
		# Also when empty: set_missing_values would rebuild the taxes from the draft's template.
		target.taxes_and_charges = source.taxes_and_charges
		# The field comes with ERPNext Germany; the order may not have it.
		target.tax_exemption_reason = source.get("tax_exemption_reason")

		if mode == "percentage":
			# "Get Items from Sales Order" on a draft replaces its lines.
			target.set("items", [])
			for row in get_percentage_items(source, percentage):
				target.append("items", row)
			# The lines are computed from the discounted net of the order;
			# do not subtract the order discount a second time.
			target.discount_amount = 0
			target.additional_discount_percentage = 0
			for tax in target.taxes:
				# The lines are net shares, also when the order's prices include tax.
				tax.included_in_print_rate = 0
				# Fixed charges (freight) are billed with the same share.
				if tax.charge_type == "Actual":
					tax.tax_amount = flt(tax.tax_amount * percentage / 100, tax.precision("tax_amount"))
			# Otherwise calculate_shipping_charges adds the full charge again.
			target.shipping_rule = None

		target.run_method("set_missing_values")
		target.run_method("calculate_taxes_and_totals")

		# The mapping copied the order's template; the order's rule decides here.
		target.set("payment_schedule", [])
		target.set_due_date_from_sales_order()
		target.set_payment_schedule()
		target.set_due_date()

		# The lines of the items mode are reduced on the draft; checked on save.
		if mode == "percentage":
			target.validate_order_limit()

	table_maps = {
		"Sales Order": {
			"doctype": "Advance Invoice",
			"field_map": {"name": "sales_order"},
			# Keep the order's prices: no pricing rules on the Advance Invoice.
			"field_no_map": ["ignore_pricing_rule"],
			"validation": {"docstatus": ["=", 1]},
		},
		# The order's taxes replace any the open draft got from a default template.
		"Sales Taxes and Charges": {
			"doctype": "Sales Taxes and Charges",
			"reset_value": True,
		},
	}
	if mode == "items":
		table_maps["Sales Order Item"] = {
			"doctype": "Advance Invoice Item",
			"field_map": {"name": "so_detail", "parent": "sales_order"},
			"field_no_map": ["pricing_rules"],
			"reset_value": True,
		}

	return get_mapped_doc("Sales Order", source_name, table_maps, target_doc, postprocess)


def get_percentage_items(sales_order, percentage: float) -> list[dict]:
	"""One Advance Invoice Item per item tax template of the order, billing
	``percentage`` of that group's net amount. Name, description and UOM come
	from **Advance Invoice Settings**. All texts are in the print language of
	the order; texts from the settings are translated like any other text."""
	settings = frappe.get_cached_doc("Advance Invoice Settings")
	language = sales_order.language
	# Keys as in PLACEHOLDERS of the settings.
	placeholders = {
		"percentage": frappe.utils.fmt_money(percentage, precision=0 if percentage.is_integer() else 2),
		"sales_order": sales_order.name,
		"order_date": formatdate(sales_order.transaction_date),
		"po_no": sales_order.po_no or "",
	}
	if settings.item_name:
		item_name = _(settings.item_name, language).format(**placeholders)
	else:
		item_name = _("Advance Payment", language)

	if settings.item_description:
		description = _(settings.item_description, language).format(**placeholders)
	else:
		description = _("{0} % advance payment for Sales Order {1}", language).format(
			placeholders["percentage"], sales_order.name
		)

	net_by_template = {}
	for item in sales_order.items:
		template = item.item_tax_template or ""
		net_by_template[template] = net_by_template.get(template, 0) + flt(item.net_amount)

	items = []
	for template, net_amount in net_by_template.items():
		if net_amount <= 0:
			continue
		rate = flt(net_amount * percentage / 100, 2)
		# Several lines: tell them apart by tax rate, not by the internal template name.
		tax_rates = get_tax_rates(template) if template and len(net_by_template) > 1 else ""
		items.append(
			{
				# Like the rows of the "items" mode: validate_with_sales_order checks them.
				"sales_order": sales_order.name,
				"item_name": item_name,
				"description": f"{description} ({tax_rates})" if tax_rates else description,
				"qty": 1,
				"uom": settings.uom,
				"stock_uom": settings.uom,
				"conversion_factor": 1,
				"rate": rate,
				"amount": rate,
				"item_tax_template": template or None,
			}
		)

	return items


def get_tax_rates(item_tax_template: str) -> str:
	tax_rates = frappe.get_all(
		"Item Tax Template Detail",
		filters={"parent": item_tax_template, "tax_rate": (">", 0)},
		pluck="tax_rate",
		distinct=True,
	)
	return ", ".join(
		f"{frappe.utils.fmt_money(rate, precision=0 if flt(rate).is_integer() else 2)} %"
		for rate in tax_rates
	)


@frappe.whitelist()
def make_advance_return(source_name: str, target_doc: str | dict | None = None):
	"""Create a Cancellation Invoice (Storno) for a submitted Advance Invoice:
	the same lines with negative quantities.

	Adapted from `erpnext.controllers.sales_and_purchase_return.make_return_doc`.
	The rules (in full, one return only, not deducted on a final invoice yet) are
	checked on save.
	"""

	def update_item(source_doc, target_doc, source_parent):
		target_doc.qty = -1 * flt(source_doc.qty)

	def update_tax(source_doc, target_doc, source_parent):
		# Rate based rows follow the negative net total; "Actual" rows must be flipped.
		if source_doc.charge_type == "Actual":
			target_doc.tax_amount = -1 * flt(source_doc.tax_amount)

	def postprocess(source, target):
		target.is_return = 1
		target.return_against = source.name
		target.payment_schedule = []
		target.payment_terms_template = None
		target.due_date = target.posting_date or today()
		if target.discount_amount:
			target.discount_amount = -1 * flt(source.discount_amount)
		# The negated freight row stays; the rule would add the charge again, positive.
		target.shipping_rule = None
		target.run_method("calculate_taxes_and_totals")

	table_maps = {
		"Advance Invoice": {
			"doctype": "Advance Invoice",
			"validation": {"docstatus": ["=", 1]},
		},
		"Advance Invoice Item": {
			"doctype": "Advance Invoice Item",
			"postprocess": update_item,
		},
		"Sales Taxes and Charges": {
			"doctype": "Sales Taxes and Charges",
			"postprocess": update_tax,
			"add_if_empty": True,
		},
	}

	return get_mapped_doc("Advance Invoice", source_name, table_maps, target_doc, postprocess)


@frappe.whitelist()
def make_payment_entry(source_name: str, amount: float | None = None):
	"""Payment Entry against the Sales Order, linked to this Advance Invoice.

	``amount`` defaults to the outstanding amount; the reference to the order is
	allocated with the same amount, so a partial payment is allocated partially.
	The invoice number goes into *Reference No* for bank matching.
	"""
	advance_invoice = frappe.get_doc("Advance Invoice", source_name)
	advance_invoice.check_permission("read")
	if advance_invoice.is_return:
		frappe.throw(_("Cannot create a Payment Entry against a Cancellation Invoice."))

	amount = flt(amount) or flt(advance_invoice.outstanding_amount)
	if amount <= 0:
		frappe.throw(_("Advance Invoice {0} has no outstanding amount.").format(advance_invoice.title))

	return get_payment_entry_for(advance_invoice, amount)


def get_payment_entry_for(advance_invoice, amount: float, bank_account: str | None = None, date=None):
	"""An unsaved Payment Entry of ``amount`` against the order of the Advance
	Invoice, linked to it and dated ``date`` (today if not given)."""
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	payment_entry = get_payment_entry(
		"Sales Order",
		advance_invoice.sales_order,
		party_amount=amount,
		bank_account=bank_account,
		# ponytail: the payment terms of the Advance Invoice count, and they have no
		# early-payment discount. ERPNext would deduct that of the whole order, also
		# from a part payment. The reference date is all it checks, so a date after
		# any discount period keeps it out; the real date is set below.
		reference_date=datetime.date.max,
	)
	payment_entry.reference_date = payment_entry.posting_date = getdate(date)
	payment_entry.advance_invoice = advance_invoice.name
	payment_entry.reference_no = advance_invoice.title
	return payment_entry
