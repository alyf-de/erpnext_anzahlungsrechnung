"""Advance Invoices in banking's Bank Reconciliation Tool Beta.

Runs through banking's real matching and reconciliation functions. Skipped as a
whole on sites without banking.
"""

import json
import unittest

import frappe
from erpnext.accounts.doctype.bank_reconciliation_tool import bank_reconciliation_tool as erpnext_tool
from erpnext.accounts.doctype.bank_transaction.bank_transaction import unreconcile_transaction
from frappe.tests import IntegrationTestCase
from frappe.utils import flt, getdate, nowdate

from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	make_advance_return,
)
from erpnext_anzahlungsrechnung.tests.test_advance_invoice import (
	COMPANY,
	CUSTOMER,
	OTHER_CUSTOMER,
	make_order,
	make_single_term_template,
	pay,
	submitted_advance_invoice,
)

HAS_BANKING = "banking" in frappe.get_installed_apps()
if HAS_BANKING:
	from banking.klarna_kosma_integration.doctype.bank_reconciliation_tool_beta.bank_reconciliation_tool_beta import (
		bulk_reconcile_vouchers,
		get_linked_payments,
	)
	from banking.klarna_kosma_integration.doctype.banking_settings.banking_settings import (
		get_doctypes_for_bank_reconciliation,
	)

BANK = "_Test Advance Invoice Bank"


def get_bank_account(currency="EUR") -> str:
	"""Company Bank Account of _Test Company 2 with a GL account in `currency`."""
	account_name = f"_Test Advance Invoice Bank {currency}"
	if not frappe.db.exists("Bank", BANK):
		frappe.get_doc({"doctype": "Bank", "bank_name": BANK}).insert()

	gl_account = frappe.db.get_value("Account", {"account_name": account_name, "company": COMPANY})
	if not gl_account:
		gl_account = (
			frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": account_name,
					"parent_account": "Bank Accounts - _TC2",
					"company": COMPANY,
					"account_type": "Bank",
					"account_currency": currency,
				}
			)
			.insert()
			.name
		)

	bank_account = frappe.db.get_value("Bank Account", {"account": gl_account})
	if not bank_account:
		bank_account = (
			frappe.get_doc(
				{
					"doctype": "Bank Account",
					"account_name": account_name,
					"bank": BANK,
					"account": gl_account,
					"company": COMPANY,
					"is_company_account": 1,
				}
			)
			.insert()
			.name
		)
	return bank_account


def make_transaction(deposit=0, withdrawal=0, description="", currency="EUR"):
	return frappe.get_doc(
		{
			"doctype": "Bank Transaction",
			"company": COMPANY,
			"bank_account": get_bank_account(currency),
			"date": nowdate(),
			"deposit": deposit,
			"withdrawal": withdrawal,
			"currency": currency,
			"description": description,
			"party_type": "Customer",
			"party": CUSTOMER,
		}
	).submit()


def candidates(transaction) -> list:
	return [
		row
		for row in get_linked_payments(transaction.name, ["advance_invoice"])
		if row["doctype"] == "Advance Invoice"
	]


def reconcile(transaction, *invoices):
	vouchers = [
		{
			"payment_doctype": "Advance Invoice",
			"payment_name": invoice.name,
			"amount": invoice.outstanding_amount,
		}
		for invoice in invoices
	]
	return bulk_reconcile_vouchers(transaction.name, json.dumps(vouchers))


@unittest.skipUnless(HAS_BANKING, "banking is not installed")
class TestAdvanceInvoiceBanking(IntegrationTestCase):
	def test_advance_invoice_is_a_document_type_of_the_tool(self):
		self.assertIn("Advance Invoice", get_doctypes_for_bank_reconciliation())

	def test_number_in_description_ranks_first(self):
		so = make_order(1000)
		other = submitted_advance_invoice(so, 20)
		invoice = submitted_advance_invoice(so, 20)
		transaction = make_transaction(
			deposit=invoice.outstanding_amount, description=f"Anzahlung {invoice.title} Danke"
		)

		rows = candidates(transaction)

		self.assertEqual(rows[0]["name"], invoice.name)
		self.assertEqual(rows[0]["reference_no"], invoice.title)
		self.assertEqual(flt(rows[0]["paid_amount"]), flt(invoice.outstanding_amount))
		self.assertEqual(rows[0]["name_in_desc_match"], 1)
		other_row = next(row for row in rows if row["name"] == other.name)
		self.assertEqual(rows[0]["rank"] - other_row["rank"], 2)
		# The tool shows the invoice number instead of the hash name
		self.assertEqual(
			frappe.local.response["_link_titles"][f"Advance Invoice::{invoice.name}"], invoice.title
		)

	def test_exact_amount(self):
		so = make_order(1000)
		invoice = submitted_advance_invoice(so, 50)
		amount = flt(invoice.outstanding_amount)
		transaction = make_transaction(deposit=amount, description=invoice.title)

		transaction = reconcile(transaction, invoice)

		self.assertEqual(transaction.status, "Reconciled")
		self.assertEqual(len(transaction.payment_entries), 1)
		row = transaction.payment_entries[0]
		self.assertEqual(row.payment_document, "Payment Entry")
		self.assertEqual(flt(row.allocated_amount), amount)

		payment = frappe.get_doc("Payment Entry", row.payment_entry)
		self.assertEqual(payment.docstatus, 1)
		self.assertEqual(payment.advance_invoice, invoice.name)
		self.assertEqual(payment.reference_no, invoice.title)
		self.assertEqual(
			payment.paid_to, frappe.db.get_value("Bank Account", transaction.bank_account, "account")
		)
		self.assertEqual(payment.bank_account, transaction.bank_account)
		self.assertEqual(str(payment.posting_date), str(transaction.date))
		self.assertEqual(payment.references[0].reference_name, so.name)

		invoice.reload()
		self.assertEqual(invoice.status, "Paid")
		self.assertEqual(flt(frappe.db.get_value("Sales Order", so.name, "advance_paid")), amount)

		# Once paid, the invoice is no longer offered
		offered = candidates(make_transaction(deposit=amount, description=invoice.title))
		self.assertNotIn(invoice.name, [row["name"] for row in offered])

	def test_unreconcile_and_cancel_reopen_the_invoice(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = reconcile(make_transaction(deposit=invoice.outstanding_amount), invoice)
		payment = frappe.get_doc("Payment Entry", transaction.payment_entries[0].payment_entry)

		unreconcile_transaction(transaction.name)
		transaction.reload()
		self.assertEqual(transaction.status, "Unreconciled")
		self.assertFalse(transaction.payment_entries)
		invoice.reload()
		self.assertEqual(invoice.status, "Paid")  # the payment itself still exists

		payment.reload()
		payment.cancel()
		invoice.reload()
		self.assertEqual(invoice.status, "Unpaid")
		self.assertEqual(flt(invoice.outstanding_amount), flt(invoice.grand_total))

	def test_cancelling_the_reconciled_payment_reopens_the_invoice(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = reconcile(make_transaction(deposit=invoice.outstanding_amount), invoice)

		frappe.get_doc("Payment Entry", transaction.payment_entries[0].payment_entry).cancel()

		invoice.reload()
		self.assertEqual(invoice.status, "Unpaid")
		transaction.reload()
		self.assertEqual(transaction.status, "Unreconciled")

	def test_order_discount_is_not_booked(self):
		# ERPNext would book 333.20 to the bank and 23.80 (2 % of the order) as discount.
		so = make_order(1000, payment_terms_template=make_single_term_template())
		ai = submitted_advance_invoice(so, 30)
		transaction = make_transaction(deposit=357, description=ai.title)

		reconcile(transaction, ai)

		transaction.reload()
		pe = frappe.get_doc("Payment Entry", transaction.payment_entries[0].payment_entry)
		self.assertEqual((pe.paid_amount, pe.received_amount), (357, 357))
		self.assertFalse(pe.deductions)
		self.assertEqual(getdate(pe.reference_date), getdate(transaction.date))
		self.assertEqual(transaction.unallocated_amount, 0)

	def test_partial_payment(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = reconcile(make_transaction(deposit=100), invoice)

		self.assertEqual(transaction.status, "Reconciled")
		payment = frappe.get_doc("Payment Entry", transaction.payment_entries[0].payment_entry)
		self.assertEqual(flt(payment.paid_amount), 100)
		invoice.reload()
		self.assertEqual(invoice.status, "Partly Paid")
		self.assertEqual(flt(invoice.outstanding_amount), flt(invoice.grand_total) - 100)

	def test_overpayment_leaves_the_rest_unallocated(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = reconcile(make_transaction(deposit=flt(invoice.outstanding_amount) + 50), invoice)

		self.assertEqual(transaction.status, "Unreconciled")
		self.assertEqual(flt(transaction.unallocated_amount), 50)
		payment = frappe.get_doc("Payment Entry", transaction.payment_entries[0].payment_entry)
		self.assertEqual(flt(payment.paid_amount), flt(invoice.grand_total))
		invoice.reload()
		self.assertEqual(invoice.status, "Paid")

	def test_two_invoices_in_one_transaction(self):
		so = make_order(1000)
		first = submitted_advance_invoice(so, 20)
		second = submitted_advance_invoice(so, 30)
		total = flt(first.outstanding_amount) + flt(second.outstanding_amount)
		transaction = reconcile(make_transaction(deposit=total - 10), first, second)

		self.assertEqual(transaction.status, "Reconciled")
		payments = [frappe.get_doc("Payment Entry", row.payment_entry) for row in transaction.payment_entries]
		self.assertEqual([payment.advance_invoice for payment in payments], [first.name, second.name])
		self.assertEqual(
			[flt(row.allocated_amount) for row in transaction.payment_entries],
			[flt(first.outstanding_amount), flt(second.outstanding_amount) - 10],
		)
		first.reload()
		second.reload()
		self.assertEqual(first.status, "Paid")
		self.assertEqual(second.status, "Partly Paid")
		self.assertEqual(flt(frappe.db.get_value("Sales Order", so.name, "advance_paid")), total - 10)

	def test_cancelled_and_paid_invoices_are_not_offered(self):
		so = make_order(1000)
		cancelled = submitted_advance_invoice(so, 20)
		storno = make_advance_return(cancelled.name)
		storno.insert()
		storno.submit()
		paid = submitted_advance_invoice(so, 20)
		pay(paid)
		open_invoice = submitted_advance_invoice(so, 20)

		names = [row["name"] for row in candidates(make_transaction(deposit=100))]

		self.assertIn(open_invoice.name, names)
		self.assertNotIn(cancelled.name, names)
		self.assertNotIn(storno.name, names)
		self.assertNotIn(paid.name, names)

	def test_only_from_party_filter(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		foreign = submitted_advance_invoice(make_order(1000, customer=OTHER_CUSTOMER), 50)
		transaction = make_transaction(deposit=invoice.outstanding_amount)

		names = [
			row["name"]
			for row in get_linked_payments(transaction.name, ["advance_invoice", "exact_party_match"])
		]

		self.assertIn(invoice.name, names)
		self.assertNotIn(foreign.name, names)

	def test_erpnext_tools_are_not_offered_advance_invoices(self):
		"""ERPNext's own tools call the same hook but cannot reconcile an Advance Invoice."""
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = make_transaction(deposit=invoice.outstanding_amount, description=invoice.title)

		rows = erpnext_tool.get_linked_payments(transaction.name, ["advance_invoice"])

		self.assertFalse([row for row in rows if row["doctype"] == "Advance Invoice"])

	def test_withdrawal_offers_none(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = make_transaction(withdrawal=invoice.outstanding_amount, description=invoice.title)

		self.assertFalse(candidates(transaction))
		self.assertRaises(frappe.ValidationError, reconcile, transaction, invoice)

	def test_currency_mismatch_is_not_offered_and_rejected(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		transaction = make_transaction(
			deposit=invoice.outstanding_amount, description=invoice.title, currency="USD"
		)

		self.assertFalse(candidates(transaction))
		self.assertRaises(frappe.ValidationError, reconcile, transaction, invoice)
		self.assertFalse(frappe.db.exists("Payment Entry", {"advance_invoice": invoice.name}))

	def test_mixed_selection_is_rejected(self):
		invoice = submitted_advance_invoice(make_order(1000), 50)
		other_payment = pay(submitted_advance_invoice(make_order(1000), 50))
		transaction = make_transaction(deposit=1000)
		vouchers = [
			{"payment_doctype": "Advance Invoice", "payment_name": invoice.name, "amount": 100},
			{"payment_doctype": "Payment Entry", "payment_name": other_payment.name, "amount": 100},
		]

		self.assertRaises(
			frappe.ValidationError, bulk_reconcile_vouchers, transaction.name, json.dumps(vouchers)
		)
		self.assertFalse(frappe.db.exists("Payment Entry", {"advance_invoice": invoice.name}))
