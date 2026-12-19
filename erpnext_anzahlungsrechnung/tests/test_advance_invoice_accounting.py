"""VAT on advance payments: a Journal Entry books the VAT when the payment of an
Advance Invoice is received; another one releases it when a Sales Invoice
consumes the payment."""

import frappe
from erpnext.accounts.doctype.journal_entry.journal_entry import make_reverse_journal_entry
from erpnext.accounts.party import get_party_account
from erpnext.controllers.sales_and_purchase_return import make_return_doc
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, getdate, nowdate

from erpnext_anzahlungsrechnung.advance_invoice.accounting import sync_vat_entries
from erpnext_anzahlungsrechnung.advance_invoice.sales_invoice import get_advance_payments
from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	make_payment_entry,
)
from erpnext_anzahlungsrechnung.tests.test_advance_invoice import (
	COMPANY,
	CUSTOMER,
	ITEM,
	ITEM_2,
	OTHER_CUSTOMER,
	USD_CUSTOMER,
	USD_RECEIVABLE,
	VAT_19,
	VAT_ACCOUNT,
	make_item_tax_template,
	make_order,
	pay,
	submitted_advance_invoice,
)

VAT_7_ACCOUNT = "Umsatzsteuer 7 % - _TC2"
ADVANCE_ACCOUNT = "_Test Advance Invoice Advances - _TC2"
CLEARING_ACCOUNT = "_Test Advance Invoice Clearing - _TC2"
ADVANCES_19 = "_Test Advance Invoice Advances 19 % - _TC2"
ADVANCES_7 = "_Test Advance Invoice Advances 7 % - _TC2"


def final_invoice(so, allocated=None, posting_date=None, qty=None):
	"""Submitted Sales Invoice for the whole order, deducting the paid advances.
	``allocated`` limits the first advance row to that amount, ``qty`` the invoice
	to a part of the order."""
	si = make_sales_invoice(so.name)
	if qty:
		si.items[0].qty = qty
	if posting_date:
		si.set_posting_time = 1
		si.posting_date = posting_date
		si.payment_schedule = []
		si.due_date = posting_date
	si.set_advances()
	if allocated is not None:
		si.allocate_advances_automatically = 0  # else validate allocates the full advance again
		si.advances[0].allocated_amount = allocated
	si.insert()
	si.submit()
	return si


def reconcile(pe, voucher):
	"""Allocate the payment to ``voucher`` in the Payment Reconciliation tool."""
	pr = frappe.new_doc("Payment Reconciliation")
	pr.company = COMPANY
	pr.party_type = "Customer"
	pr.party = pe.party
	pr.receivable_payable_account = pe.paid_from
	pr.get_unreconciled_entries()
	invoices = [row.as_dict() for row in pr.invoices if row.invoice_number == voucher.name]
	payments = [row.as_dict() for row in pr.payments if row.reference_name == pe.name]
	pr.allocate_entries(frappe._dict(invoices=invoices, payments=payments))
	pr.reconcile()


def unreconcile(pe, si):
	doc = frappe.get_doc(
		{
			"doctype": "Unreconcile Payment",
			"company": COMPANY,
			"voucher_type": "Payment Entry",
			"voucher_no": pe.name,
		}
	)
	doc.add_references()
	doc.allocations = [row for row in doc.allocations if row.reference_name == si.name]
	doc.insert()
	doc.submit()


def refund(pe):
	"""Submitted Payment Entry that pays the advance back, reconciled against it."""
	doc = frappe.new_doc("Payment Entry")
	doc.update(
		{
			"payment_type": "Pay",
			"company": COMPANY,
			"party_type": "Customer",
			"party": pe.party,
			"paid_from": pe.paid_to,
			"paid_to": pe.paid_from,
			"paid_amount": pe.paid_amount,
			"received_amount": pe.paid_amount,
			"reference_no": "Refund",
			"reference_date": nowdate(),
			"source_exchange_rate": 1,
			"target_exchange_rate": 1,
		}
	)
	doc.insert()
	doc.submit()
	reconcile(pe, doc)
	return doc


def receipt_entry(pe_name):
	return frappe.db.get_value(
		"Journal Entry",
		{"docstatus": 1, "is_system_generated": 1, "cheque_no": pe_name, "reversal_of": ("is", "not set")},
	)


def release_entries(receipt):
	return frappe.get_all(
		"Journal Entry",
		filters=[["Journal Entry", "docstatus", "=", 1], ["Journal Entry", "reversal_of", "=", receipt]],
		fields=["name", "cheque_no", "posting_date"],
	)


def balance(voucher_nos, account, party=None):
	"""Debit minus credit of the GL Entries of these vouchers on ``account``."""
	filters = [
		["GL Entry", "voucher_no", "in", voucher_nos],
		["GL Entry", "account", "=", account],
		["GL Entry", "is_cancelled", "=", 0],
	]
	if party:
		filters.append(["GL Entry", "party", "=", party])
	rows = frappe.get_all("GL Entry", filters=filters, fields=["debit", "credit"])
	return flt(sum(flt(row.debit) - flt(row.credit) for row in rows), 2)


def journal_entries(*cheque_nos):
	return frappe.get_all(
		"Journal Entry",
		filters=[["Journal Entry", "cheque_no", "in", cheque_nos]],
		fields=["name", "docstatus"],
		order_by="name",
	)


class TestAdvanceVat(IntegrationTestCase):
	def setUp(self):
		frappe.db.set_single_value("Advance Invoice Settings", "book_advance_vat", 1)
		frappe.db.set_single_value("Advance Invoice Settings", "booking_method", "Customer Account")

	def test_setting_off_books_nothing(self):
		frappe.db.set_single_value("Advance Invoice Settings", "book_advance_vat", 0)
		pe = pay(submitted_advance_invoice(make_order(1000)))

		self.assertFalse(frappe.db.exists("Journal Entry", {"cheque_no": pe.name}))

	def test_receipt_books_vat_share_on_party_account_of_the_payment(self):
		ai = submitted_advance_invoice(make_order(1000))  # 595 incl. 95 VAT
		pe = pay(ai)

		receipt = frappe.get_doc("Journal Entry", receipt_entry(pe.name))

		self.assertEqual(getdate(receipt.posting_date), getdate(pe.posting_date))
		self.assertEqual(receipt.voucher_type, "Journal Entry")
		self.assertIn(ai.title, receipt.user_remark)
		self.assertTrue(all(row.reference_type == "Payment Entry" for row in receipt.accounts))
		self.assertTrue(all(row.reference_name == pe.name for row in receipt.accounts))
		[party_line] = [row for row in receipt.accounts if row.party]
		self.assertEqual(
			(party_line.account, party_line.party_type, party_line.party),
			(pe.paid_from, "Customer", CUSTOMER),
		)
		self.assertEqual(balance([receipt.name], pe.paid_from, CUSTOMER), 95)
		self.assertEqual(balance([receipt.name], VAT_ACCOUNT), -95)

		ple_amounts = frappe.get_all(
			"Payment Ledger Entry",
			filters=[
				["Payment Ledger Entry", "against_voucher_type", "=", "Payment Entry"],
				["Payment Ledger Entry", "against_voucher_no", "=", pe.name],
				["Payment Ledger Entry", "account", "=", pe.paid_from],
				["Payment Ledger Entry", "delinked", "=", 0],
			],
			pluck="amount",
		)
		self.assertEqual(flt(sum(ple_amounts), 2), -500)

	def test_entries_carry_the_cost_center_of_the_payment(self):
		ai = submitted_advance_invoice(make_order(1000))
		pe = make_payment_entry(ai.name)
		pe.cost_center = make_cost_center(pe.company)
		pe.insert()
		pe.submit()

		receipt = frappe.get_doc("Journal Entry", receipt_entry(pe.name))

		# A site can make a dimension mandatory; without it the entry is refused.
		self.assertEqual({row.cost_center for row in receipt.accounts}, {pe.cost_center})

	def test_mixed_rates_go_to_their_own_tax_accounts(self):
		so = make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 600},
				{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": make_item_tax_template()},
			],
			taxes=(VAT_19, {**VAT_19, "account_head": VAT_7_ACCOUNT, "rate": 0}),
		)
		pe = pay(submitted_advance_invoice(so))  # 300 at 19 %, 200 at 7 %

		receipt = receipt_entry(pe.name)

		self.assertEqual(balance([receipt], VAT_ACCOUNT), -57)
		self.assertEqual(balance([receipt], VAT_7_ACCOUNT), -14)
		self.assertEqual(balance([receipt], pe.paid_from, CUSTOMER), 71)

	def test_partial_payment_books_pro_rata(self):
		pe = pay(submitted_advance_invoice(make_order(1000)), 119)

		self.assertEqual(balance([receipt_entry(pe.name)], VAT_ACCOUNT), -19)

	def test_payment_too_small_to_contain_vat_books_nothing(self):
		pe = pay(submitted_advance_invoice(make_order(1000)), 0.02)

		self.assertFalse(receipt_entry(pe.name))

	def test_final_invoice_releases_the_vat(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		receipt = receipt_entry(pe.name)

		si = final_invoice(so, posting_date=add_days(nowdate(), 1))

		[release] = release_entries(receipt)
		self.assertEqual(release.cheque_no, si.name)
		self.assertEqual(getdate(release.posting_date), getdate(si.posting_date))
		self.assertEqual(balance([receipt, release.name], VAT_ACCOUNT), 0)
		self.assertEqual(balance([release.name], pe.paid_from, CUSTOMER), -95)
		self.assertEqual(flt(si.outstanding_amount), flt(si.grand_total) - 595)

	def test_release_is_never_dated_before_the_payment(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))

		final_invoice(so, posting_date=add_days(nowdate(), -3))

		[release] = release_entries(receipt_entry(pe.name))
		self.assertEqual(getdate(release.posting_date), getdate(pe.posting_date))

	def test_invoice_consuming_part_releases_only_that_share(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))  # 595

		final_invoice(so, allocated=119)

		[release] = release_entries(receipt_entry(pe.name))
		self.assertEqual(balance([release.name], VAT_ACCOUNT), 19)

	def test_cancelling_the_final_invoice_cancels_the_release(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		si = final_invoice(so)
		receipt = receipt_entry(pe.name)
		[release] = release_entries(receipt)

		si.cancel()

		self.assertEqual(frappe.db.get_value("Journal Entry", release.name, "docstatus"), 2)
		self.assertEqual(receipt_entry(pe.name), receipt)

	def test_unreconcile_cancels_the_release(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		si = final_invoice(so)
		receipt = receipt_entry(pe.name)
		[release] = release_entries(receipt)

		unreconcile(pe, si)

		self.assertEqual(frappe.db.get_value("Journal Entry", release.name, "docstatus"), 2)
		self.assertEqual(receipt_entry(pe.name), receipt)
		self.assertEqual(balance([receipt], VAT_ACCOUNT), -95)

	def test_payment_reconciliation_releases_the_vat(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		si = make_sales_invoice(so.name)
		si.allocate_advances_automatically = 0
		si.advances = []
		si.insert()
		si.submit()
		self.assertFalse(si.advances)

		reconcile(pe, si)

		[release] = release_entries(receipt_entry(pe.name))
		self.assertEqual(release.cheque_no, si.name)
		self.assertEqual(balance([release.name], VAT_ACCOUNT), 95)

	def test_cancelling_the_payment_cancels_its_entries(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		final_invoice(so, allocated=119)
		receipt = receipt_entry(pe.name)
		[release] = release_entries(receipt)

		pe.reload()
		pe.cancel()

		self.assertEqual(frappe.db.get_value("Journal Entry", receipt, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value("Journal Entry", release.name, "docstatus"), 2)

	def test_tax_free_advance_invoice_books_nothing(self):
		pe = pay(submitted_advance_invoice(make_order(1000, taxes=())))

		self.assertFalse(frappe.db.exists("Journal Entry", {"cheque_no": pe.name}))

	def test_booked_vat_equals_vat_stated_on_the_final_invoice(self):
		so = make_order(999.99)
		ai = submitted_advance_invoice(so, 33)
		pe = pay(ai, 333.33)

		si = final_invoice(so)

		[payment] = get_advance_payments(si)
		stated = flt(sum(tax.tax_amount for tax in payment.taxes), 2)
		self.assertEqual(-balance([receipt_entry(pe.name)], VAT_ACCOUNT), stated)

	def test_sync_twice_changes_nothing(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		si = final_invoice(so, allocated=119)
		before = journal_entries(pe.name, si.name)

		sync_vat_entries(pe.name)
		sync_vat_entries(pe.name)

		self.assertEqual(journal_entries(pe.name, si.name), before)

	def test_release_books_the_vat_stated_on_the_final_invoice(self):
		so = make_order(100)
		pe = pay(submitted_advance_invoice(so, 100), 100)  # of 119 incl. 19 VAT

		si = final_invoice(so, allocated=50.01)

		[payment] = get_advance_payments(si)
		stated = flt(sum(tax.tax_amount for tax in payment.taxes), 2)
		self.assertEqual(stated, 7.98)
		[release] = release_entries(receipt_entry(pe.name))
		self.assertEqual(balance([release.name], VAT_ACCOUNT), stated)

	def test_release_books_the_vat_stated_on_each_row_of_the_final_invoice(self):
		# Another customer: the invoice fetches unallocated payments, and the tests of this class share a transaction.
		so = make_order(100, customer=OTHER_CUSTOMER)
		pe = make_payment_entry(submitted_advance_invoice(so, 100).name, 100.02)  # of 119 incl. 19 VAT
		pe.reference_date = nowdate()
		pe.references[0].allocated_amount = 50.01  # the other 50.01 stays unallocated
		pe.insert()
		pe.submit()

		si = make_sales_invoice(so.name)
		si.only_include_allocated_payments = 0
		si.set_advances()
		si.insert()
		si.submit()

		self.assertEqual([row.reference_name for row in si.advances], [pe.name, pe.name])
		stated = flt(sum(tax.tax_amount for payment in get_advance_payments(si) for tax in payment.taxes), 2)
		self.assertEqual(stated, 15.96)
		[release] = release_entries(receipt_entry(pe.name))
		self.assertEqual(balance([release.name], VAT_ACCOUNT), stated)

	def test_final_invoice_cancelled_and_redone_nets_to_zero(self):
		assert_redone_final_invoice_nets_to_zero(self, None)

	def test_share_without_vat_releases_nothing(self):
		pe, receipt, releases = consume_with_a_share_without_vat()

		self.assertEqual(len(releases), 1)
		for account in (VAT_7_ACCOUNT, pe.paid_from):
			self.assertEqual(balance([receipt, *releases], account), 0)

	def test_separate_advance_account_gets_the_party_line(self):
		make_advance_account()
		for fieldname, value in (
			("book_advance_payments_in_separate_party_account", 1),
			("default_advance_received_account", ADVANCE_ACCOUNT),
		):
			self.addCleanup(
				frappe.db.set_value,
				"Company",
				COMPANY,
				fieldname,
				frappe.db.get_value("Company", COMPANY, fieldname),
			)
			frappe.db.set_value("Company", COMPANY, fieldname, value)
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		self.assertEqual(pe.paid_from, ADVANCE_ACCOUNT)
		receipt = receipt_entry(pe.name)
		self.assertEqual(balance([receipt], ADVANCE_ACCOUNT, CUSTOMER), 95)

		final_invoice(so)

		[release] = release_entries(receipt)
		vouchers = [pe.name, receipt, release.name]
		self.assertEqual(balance(vouchers, ADVANCE_ACCOUNT, CUSTOMER), 0)

	def test_foreign_currency_party_account(self):
		so = make_order(1000, customer=USD_CUSTOMER, currency="USD", conversion_rate=0.9)
		pe = pay(submitted_advance_invoice(so))  # 595 USD incl. 95 VAT
		self.assertEqual(pe.paid_from, USD_RECEIVABLE)
		rate = flt(pe.source_exchange_rate)

		receipt = frappe.get_doc("Journal Entry", receipt_entry(pe.name))

		[party_line] = [row for row in receipt.accounts if row.party]
		self.assertEqual(flt(party_line.debit_in_account_currency), 95)
		self.assertEqual(flt(party_line.exchange_rate), rate)
		self.assertEqual(balance([receipt.name], VAT_ACCOUNT), -flt(95 * rate, 2))

		final_invoice(so)

		[release] = release_entries(receipt.name)
		self.assertEqual(balance([receipt.name, release.name], VAT_ACCOUNT), 0)
		self.assertEqual(balance([receipt.name, release.name], USD_RECEIVABLE, USD_CUSTOMER), 0)

	def test_release_balances_on_half_a_cent_with_legacy_rounding(self):
		# Legacy rounding is not symmetric: 85.545 becomes 85.55, -85.545 becomes -85.54.
		original = frappe.db.get_single_value("System Settings", "rounding_method")
		self.addCleanup(frappe.db.set_single_value, "System Settings", "rounding_method", original)
		frappe.db.set_single_value("System Settings", "rounding_method", "Banker's Rounding (legacy)")
		so = make_order(2000, customer=USD_CUSTOMER, currency="USD", conversion_rate=0.9)
		pe = make_payment_entry(submitted_advance_invoice(so).name)  # 1190 USD incl. 190 VAT
		pe.source_exchange_rate = 0.9
		pe.insert()
		pe.submit()
		self.assertEqual(flt(pe.source_exchange_rate), 0.9)

		final_invoice(so, allocated=595.31)  # VAT share 95.05 USD = 85.545 in company currency

		[release] = release_entries(receipt_entry(pe.name))
		self.assertEqual(balance([release.name], USD_RECEIVABLE, USD_CUSTOMER), -85.55)
		self.assertEqual(balance([release.name], VAT_ACCOUNT), 85.55)

	def test_vat_that_rounds_to_nothing_in_company_currency_is_left_out(self):
		so = make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 2000},
				{"item_code": ITEM_2, "qty": 1, "rate": 0.3, "item_tax_template": make_item_tax_template()},
			],
			taxes=(VAT_19, {**VAT_19, "account_head": VAT_7_ACCOUNT, "rate": 0}),
			customer=USD_CUSTOMER,
			currency="USD",
			conversion_rate=0.2,
		)
		pe = make_payment_entry(submitted_advance_invoice(so).name)  # VAT 190 USD and 0.01 USD
		pe.source_exchange_rate = 0.2
		pe.insert()
		pe.submit()

		receipt = receipt_entry(pe.name)

		self.assertEqual(balance([receipt], VAT_ACCOUNT), -38)
		self.assertEqual(balance([receipt], VAT_7_ACCOUNT), 0)

	def test_release_that_rounds_to_nothing_in_company_currency_is_not_booked(self):
		so = make_order(1000, customer=USD_CUSTOMER, currency="USD", conversion_rate=0.2)
		pe = make_payment_entry(submitted_advance_invoice(so).name)  # 595 USD incl. 95 VAT
		pe.source_exchange_rate = 0.2
		pe.insert()
		pe.submit()

		final_invoice(so, allocated=0.05)  # VAT share 0.01 USD = 0.002 in company currency

		self.assertFalse(release_entries(receipt_entry(pe.name)))

	def test_setting_switched_on_later_books_nothing_for_earlier_payments(self):
		frappe.db.set_single_value("Advance Invoice Settings", "book_advance_vat", 0)
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		frappe.db.set_single_value("Advance Invoice Settings", "book_advance_vat", 1)

		final_invoice(so)

		self.assertFalse(journal_entries(pe.name))

	def test_overpayment_books_vat_on_the_whole_payment(self):
		pe = pay(submitted_advance_invoice(make_order(1000)), 700)  # invoice: 595 incl. 95 VAT

		self.assertEqual(balance([receipt_entry(pe.name)], VAT_ACCOUNT), -111.76)

	def test_two_invoices_release_their_shares_and_cancelling_one_keeps_the_other(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		first = final_invoice(so, allocated=200, qty=1)
		second = final_invoice(so, qty=1)
		receipt = receipt_entry(pe.name)
		self.assertEqual(balance([receipt, *[r.name for r in release_entries(receipt)]], VAT_ACCOUNT), 0)

		first.cancel()

		[release] = release_entries(receipt)
		self.assertEqual(release.cheque_no, second.name)
		self.assertEqual(balance([receipt, release.name], VAT_ACCOUNT), -31.93)

	def test_allocating_again_after_unreconcile_releases_again(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		si = final_invoice(so)
		receipt = receipt_entry(pe.name)
		unreconcile(pe, si)
		self.assertFalse(release_entries(receipt))

		reconcile(pe, si)

		[release] = release_entries(receipt)
		self.assertEqual(balance([receipt, release.name], VAT_ACCOUNT), 0)

	def test_refund_releases_the_vat_and_its_cancellation_books_it_again(self):
		pe = pay(submitted_advance_invoice(make_order(1000)))
		receipt = receipt_entry(pe.name)

		refund_entry = refund(pe)

		[release] = release_entries(receipt)
		self.assertEqual(release.cheque_no, refund_entry.name)
		self.assertEqual(balance([receipt, release.name], VAT_ACCOUNT), 0)

		refund_entry.cancel()

		self.assertFalse(release_entries(receipt))
		self.assertEqual(balance([receipt], VAT_ACCOUNT), -95)

	def test_reversal_made_by_a_user_is_left_alone(self):
		pe = pay(submitted_advance_invoice(make_order(1000)))
		reversal = make_reverse_journal_entry(receipt_entry(pe.name))
		reversal.posting_date = nowdate()
		reversal.insert()
		reversal.submit()

		sync_vat_entries(pe.name)

		self.assertEqual(frappe.db.get_value("Journal Entry", reversal.name, "docstatus"), 1)

	def test_sync_twice_changes_nothing_for_a_payment_with_a_credit_note_row(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so)
		# A linked payment may reference invoices of the order only.
		si = make_sales_invoice(so.name)
		si.items[0].qty = 1
		si.insert()
		si.submit()
		credit_note = make_return_doc("Sales Invoice", si.name)
		credit_note.insert()
		credit_note.submit()
		pe = make_payment_entry(ai.name, 595 + 595 - 595)
		pe.reference_date = nowdate()
		pe.references[0].allocated_amount = 595
		for invoice, amount in ((si, 595), (credit_note, -595)):
			pe.append(
				"references",
				{
					"reference_doctype": "Sales Invoice",
					"reference_name": invoice.name,
					"total_amount": invoice.grand_total,
					"outstanding_amount": amount,
					"allocated_amount": amount,
					"exchange_rate": 1,
					"account": pe.paid_from,
				},
			)
		pe.set_amounts()
		pe.insert()
		pe.submit()
		receipt = receipt_entry(pe.name)
		releases = release_entries(receipt)
		self.assertEqual(balance([receipt, *[r.name for r in releases]], VAT_ACCOUNT), -95)

		sync_vat_entries(pe.name)

		self.assertEqual(release_entries(receipt), releases)

	def test_setting_switched_off_still_releases_booked_vat(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		receipt = receipt_entry(pe.name)
		frappe.db.set_single_value("Advance Invoice Settings", "book_advance_vat", 0)

		final_invoice(so)

		[release] = release_entries(receipt)
		self.assertEqual(balance([receipt, release.name], VAT_ACCOUNT), 0)


class TestClearingAccountMethod(IntegrationTestCase):
	"""Booking method "Clearing Account" (DATEV variant 2a): the customer's account
	stays as it is; clearing account at VAT and an advance account per tax account."""

	def setUp(self):
		for account in (CLEARING_ACCOUNT, ADVANCES_19, ADVANCES_7):
			make_account(account)
		set_clearing_method({VAT_ACCOUNT: ADVANCES_19, VAT_7_ACCOUNT: ADVANCES_7})

	def test_receipt_books_from_the_clearing_account(self):
		pe = pay(submitted_advance_invoice(make_order(1000)))  # 595 incl. 95 VAT

		receipt = receipt_entry(pe.name)

		self.assertEqual(balance([receipt], CLEARING_ACCOUNT), 595)
		self.assertEqual(balance([receipt], VAT_ACCOUNT), -95)
		self.assertEqual(balance([receipt], ADVANCES_19), -500)
		self.assertEqual(balance([receipt], pe.paid_from), 0)

	def test_mixed_rates_go_to_their_own_advance_accounts(self):
		so = make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 600},
				{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": make_item_tax_template()},
			],
			taxes=(VAT_19, {**VAT_19, "account_head": VAT_7_ACCOUNT, "rate": 0}),
		)
		pe = pay(submitted_advance_invoice(so))  # 300 at 19 %, 200 at 7 %

		receipt = receipt_entry(pe.name)

		self.assertEqual(balance([receipt], CLEARING_ACCOUNT), 571)
		self.assertEqual((balance([receipt], VAT_ACCOUNT), balance([receipt], ADVANCES_19)), (-57, -300))
		self.assertEqual((balance([receipt], VAT_7_ACCOUNT), balance([receipt], ADVANCES_7)), (-14, -200))

	def test_final_invoice_releases_what_it_consumes(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))  # 595
		receipt = receipt_entry(pe.name)

		si = final_invoice(so, allocated=119)

		[release] = release_entries(receipt)
		self.assertEqual(release.cheque_no, si.name)
		self.assertEqual(balance([release.name], CLEARING_ACCOUNT), -119)
		self.assertEqual(balance([release.name], VAT_ACCOUNT), 19)
		self.assertEqual(balance([release.name], ADVANCES_19), 100)

	def test_final_invoice_consuming_all_leaves_nothing(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		receipt = receipt_entry(pe.name)

		final_invoice(so)

		[release] = release_entries(receipt)
		for account in (CLEARING_ACCOUNT, VAT_ACCOUNT, ADVANCES_19):
			self.assertEqual(balance([receipt, release.name], account), 0)

	def test_sync_twice_changes_nothing(self):
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		si = final_invoice(so, allocated=119)
		before = journal_entries(pe.name, si.name)

		sync_vat_entries(pe.name)
		sync_vat_entries(pe.name)

		self.assertEqual(journal_entries(pe.name, si.name), before)

	def test_final_invoice_cancelled_and_redone_nets_to_zero(self):
		assert_redone_final_invoice_nets_to_zero(self, CLEARING_ACCOUNT)

	def test_share_without_vat_releases_its_net(self):
		_pe, receipt, releases = consume_with_a_share_without_vat()

		self.assertEqual(len(releases), 2)
		for account in (VAT_7_ACCOUNT, ADVANCES_7, CLEARING_ACCOUNT):
			self.assertEqual(balance([receipt, *releases], account), 0)

	def test_missing_tax_account_refuses_the_payment(self):
		set_clearing_method({VAT_7_ACCOUNT: ADVANCES_7})
		ai = submitted_advance_invoice(make_order(1000))

		self.assertRaisesRegex(frappe.ValidationError, "Advance Invoice Settings", pay, ai)

	def test_receivable_advance_account_gets_the_customer(self):
		# The advance accounts of ERPNext's SKR04 are of type "Receivable".
		make_advance_account()
		set_clearing_method({VAT_ACCOUNT: ADVANCE_ACCOUNT})
		so = make_order(1000)
		pe = pay(submitted_advance_invoice(so))
		receipt = receipt_entry(pe.name)
		self.assertEqual(balance([receipt], ADVANCE_ACCOUNT, CUSTOMER), -500)

		final_invoice(so)

		[release] = release_entries(receipt)
		self.assertEqual(balance([receipt, release.name], ADVANCE_ACCOUNT, CUSTOMER), 0)

	def test_foreign_currency_payment_is_booked_in_company_currency(self):
		so = make_order(1000, customer=USD_CUSTOMER, currency="USD", conversion_rate=0.9)
		pe = pay(submitted_advance_invoice(so))  # 595 USD incl. 95 VAT
		rate = flt(pe.source_exchange_rate)

		receipt = receipt_entry(pe.name)

		vat, net = flt(95 * rate, 2), flt(500 * rate, 2)
		self.assertEqual((balance([receipt], VAT_ACCOUNT), balance([receipt], ADVANCES_19)), (-vat, -net))
		self.assertEqual(balance([receipt], CLEARING_ACCOUNT), flt(vat + net, 2))

	def test_an_advance_is_released_the_way_it_was_booked(self):
		first_order, second_order = make_order(1000), make_order(1000)
		first = pay(submitted_advance_invoice(first_order))
		frappe.db.set_single_value("Advance Invoice Settings", "booking_method", "Customer Account")
		second = pay(submitted_advance_invoice(second_order))

		final_invoice(first_order)

		first_receipt = receipt_entry(first.name)
		[release] = release_entries(first_receipt)
		self.assertEqual(balance([first_receipt, release.name], CLEARING_ACCOUNT), 0)
		self.assertEqual(balance([release.name], first.paid_from), 0)

		frappe.db.set_single_value("Advance Invoice Settings", "booking_method", "Clearing Account")
		final_invoice(second_order)

		second_receipt = receipt_entry(second.name)
		[release] = release_entries(second_receipt)
		self.assertEqual(balance([release.name], second.paid_from, CUSTOMER), -95)
		self.assertEqual(balance([release.name], CLEARING_ACCOUNT), 0)

	def test_a_tax_account_is_listed_only_once(self):
		settings = frappe.get_doc("Advance Invoice Settings")
		settings.append("accounts", settings.accounts[0].as_dict(no_default_fields=True))

		self.assertRaisesRegex(frappe.ValidationError, "more than once", settings.save)

	def test_accounts_belong_to_the_company_of_the_row(self):
		settings = frappe.get_doc("Advance Invoice Settings")
		settings.accounts[0].clearing_account = "Cash - _TC"

		self.assertRaisesRegex(frappe.ValidationError, "does not belong", settings.save)


def assert_redone_final_invoice_nets_to_zero(test, offset_account):
	"""A payment consumed by one final invoice, cancelled and done again: receipt and
	releases leave nothing on the VAT account and on ``offset_account`` (default: the
	party account of the payment)."""
	so = make_order(999.99)
	pe = pay(submitted_advance_invoice(so, 33), 333.33)
	final_invoice(so).cancel()

	# ERPNext left the payment unallocated; only allocated payments are deducted.
	redone = make_sales_invoice(so.name)
	redone.allocate_advances_automatically = 0
	redone.advances = []
	redone.insert()
	redone.submit()
	reconcile(pe, redone)

	receipt = receipt_entry(pe.name)
	[release] = release_entries(receipt)
	test.assertEqual(release.cheque_no, redone.name)
	for account in (VAT_ACCOUNT, offset_account or pe.paid_from):
		test.assertEqual(balance([receipt, release.name], account), 0)


def consume_with_a_share_without_vat():
	"""An Advance Invoice of 1.07 incl. 0.07 VAT at 7 %, paid in full and consumed by
	two final invoices: 1.00, then 0.07, whose VAT share rounds to 0 (its net to 0.07).
	Returns the payment, its receipt and its releases."""
	so = make_order(2, taxes=({**VAT_19, "account_head": VAT_7_ACCOUNT, "rate": 7},))
	pe = pay(submitted_advance_invoice(so, 50))
	final_invoice(so, allocated=1, qty=1)
	final_invoice(so, qty=1)
	receipt = receipt_entry(pe.name)
	return pe, receipt, [release.name for release in release_entries(receipt)]


def set_clearing_method(advance_accounts: dict):
	"""Setting on, method "Clearing Account", with one row per tax account → advance account."""
	settings = frappe.get_doc("Advance Invoice Settings")
	settings.book_advance_vat = 1
	settings.booking_method = "Clearing Account"
	settings.accounts = []
	for tax_account, advance_account in advance_accounts.items():
		settings.append(
			"accounts",
			{
				"company": COMPANY,
				"tax_account": tax_account,
				"advance_account": advance_account,
				"clearing_account": CLEARING_ACCOUNT,
			},
		)
	settings.save()


def make_account(name: str):
	if not frappe.db.exists("Account", name):
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": name.removesuffix(" - _TC2"),
				"parent_account": "Current Liabilities - _TC2",
				"company": COMPANY,
			}
		).insert()


def make_cost_center(company: str) -> str:
	name = "_Test Advance VAT"
	existing = frappe.db.get_value("Cost Center", {"cost_center_name": name, "company": company})
	if existing:
		return existing
	parent = frappe.db.get_value("Cost Center", {"company": company, "is_group": 1})
	return (
		frappe.get_doc(
			{
				"doctype": "Cost Center",
				"cost_center_name": name,
				"company": company,
				"parent_cost_center": parent,
			}
		)
		.insert()
		.name
	)


def make_advance_account():
	if not frappe.db.exists("Account", ADVANCE_ACCOUNT):
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": "_Test Advance Invoice Advances",
				"parent_account": "Current Liabilities - _TC2",
				"company": COMPANY,
				"account_type": "Receivable",
			}
		).insert()
