"""Advance Invoice: document, creation from the Sales Order, due date, payment,
Storno and final invoice.

The Advance Invoice posts nothing and does not bill the Sales Order; the final
Sales Invoice bills the full order and deducts only paid advances.
"""

import json
import re
from unittest.mock import patch

import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.model.mapper import make_mapped_doc, map_docs
from frappe.model.naming import NamingSeries
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, fmt_money, formatdate, getdate, money_in_words, nowdate

from erpnext_anzahlungsrechnung.advance_invoice.custom_fields import make_custom_fields
from erpnext_anzahlungsrechnung.advance_invoice.payment_entry import get_open_advance_invoices
from erpnext_anzahlungsrechnung.advance_invoice.sales_invoice import (
	get_advance_payments,
	get_unpaid_advance_invoices,
)
from erpnext_anzahlungsrechnung.advance_invoice.sales_order import extend_bootinfo
from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	get_dialog_data,
	make_advance_invoice,
	make_advance_return,
	make_payment_entry,
	set_closed,
	update_overdue_advance_invoices,
)

COMPANY = "_Test Company 2"
CUSTOMER = "_Test Advance Invoice Customer"
OTHER_CUSTOMER = "_Test Advance Invoice Customer 2"
ITEM = "_Test Advance Invoice Item"
ITEM_2 = "_Test Advance Invoice Item 2"
USD_CUSTOMER = "_Test Advance Invoice Customer USD"
USD_RECEIVABLE = "_Test Advance Invoice Debtors USD - _TC2"
VAT_ACCOUNT = "Umsatzsteuer 19 % - _TC2"
DISCOUNT_TERM = "_Test Advance Invoice 14 days, 2 % in 7"
VAT_19 = {"charge_type": "On Net Total", "account_head": VAT_ACCOUNT, "description": "VAT 19 %", "rate": 19}
MAKE_ADVANCE_INVOICE = "erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice.make_advance_invoice"


def ensure_masters():
	if not frappe.db.exists("Address", {"address_title": COMPANY}):
		frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": COMPANY,
				"address_line1": "Teststraße 1",
				"pincode": "10115",
				"city": "Berlin",
				"country": "Germany",
				"is_your_company_address": 1,
				"links": [{"link_doctype": "Company", "link_name": COMPANY}],
			}
		).insert()

	for item_code in (ITEM, ITEM_2):
		if not frappe.db.exists("Item", item_code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": item_code,
					"item_group": "_Test Item Group",
					"is_stock_item": 0,
					"stock_uom": "Nos",
				}
			).insert()

	if not frappe.db.exists("Account", USD_RECEIVABLE):
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": "_Test Advance Invoice Debtors USD",
				"parent_account": "Accounts Receivable - _TC2",
				"company": COMPANY,
				"account_type": "Receivable",
				"account_currency": "USD",
			}
		).insert()

	for customer in (CUSTOMER, OTHER_CUSTOMER, USD_CUSTOMER):
		if not frappe.db.exists("Customer", customer):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": customer,
					"customer_group": "_Test Customer Group",
					"territory": "_Test Territory",
				}
			).insert()
	if not frappe.db.get_value("Customer", USD_CUSTOMER, "default_currency"):
		usd_customer = frappe.get_doc("Customer", USD_CUSTOMER)
		usd_customer.default_currency = "USD"
		usd_customer.append("accounts", {"company": COMPANY, "account": USD_RECEIVABLE})
		usd_customer.save()
	# A rate of our own: without one ERPNext asks a web service for today's rate.
	if not frappe.db.exists("Currency Exchange", {"from_currency": "USD", "to_currency": "EUR"}):
		frappe.get_doc(
			{
				"doctype": "Currency Exchange",
				"date": "2020-01-01",
				"from_currency": "USD",
				"to_currency": "EUR",
				"exchange_rate": 0.9,
				"for_buying": 1,
				"for_selling": 1,
			}
		).insert()


def make_order(
	amount=1000,
	discount_amount=0,
	discount_percentage=0,
	apply_discount_on="Net Total",
	customer=CUSTOMER,
	transaction_date=None,
	schedule=None,
	payment_terms_template=None,
	taxes=(VAT_19,),
	items=None,
	currency="EUR",
	conversion_rate=1,
	shipping_rule=None,
):
	"""Submitted Sales Order, by default 1000 net with 19 % VAT. ``schedule``:
	list of ``(invoice_portion, due_date)`` or ``(invoice_portion, due_date, payment_term)``
	for the payment schedule."""
	ensure_masters()
	so = frappe.new_doc("Sales Order")
	so.company = COMPANY
	so.customer = customer
	so.currency = currency
	so.conversion_rate = conversion_rate
	if currency != "EUR":
		so.selling_price_list = "_Test Selling Price List"
		so.plc_conversion_rate = conversion_rate
	so.transaction_date = transaction_date or nowdate()
	so.delivery_date = add_days(nowdate(), 10)
	so.payment_terms_template = payment_terms_template
	so.shipping_rule = shipping_rule
	for item in items or [{"item_code": ITEM, "qty": 2, "rate": amount / 2}]:
		so.append("items", item)
	for tax in taxes:
		so.append("taxes", dict(tax))
	if discount_amount or discount_percentage:
		so.apply_discount_on = apply_discount_on
		so.discount_amount = discount_amount
		so.additional_discount_percentage = discount_percentage
	for invoice_portion, due_date, *payment_term in schedule or []:
		so.append(
			"payment_schedule",
			{
				"invoice_portion": invoice_portion,
				"due_date": due_date,
				"payment_term": next(iter(payment_term), None),
			},
		)
	so.insert()
	so.submit()
	return so


def make_shipping_rule(amount=50) -> str:
	label = f"_Test Advance Invoice Shipping {amount}"
	if not frappe.db.exists("Shipping Rule", label):
		frappe.get_doc(
			{
				"doctype": "Shipping Rule",
				"label": label,
				"company": COMPANY,
				"account": "Freight and Forwarding Charges - _TC2",
				"cost_center": "Main - _TC2",
				"shipping_rule_type": "Selling",
				"calculate_based_on": "Fixed",
				"shipping_amount": amount,
				"worldwide_shipping": 1,
			}
		).insert()
	return label


def submitted_advance_invoice(so, percentage=50):
	ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": percentage})
	ai.insert()
	ai.submit()
	return ai


def pay(ai, amount=None):
	pe = make_payment_entry(ai.name, amount)
	pe.reference_date = nowdate()
	pe.insert()
	pe.submit()
	ai.reload()
	return pe


def partial_final_invoice(so, qty):
	"""Submitted Sales Invoice for ``qty`` of the order's first line, deducting the paid advances."""
	si = make_sales_invoice(so.name)
	si.items[0].qty = qty
	si.advances = []  # mapped for the whole order
	si.calculate_taxes_and_totals()
	si.set_advances()
	# Else validate allocates the whole advance again, more than this invoice.
	si.allocate_advances_automatically = 0
	si.advances[0].allocated_amount = min(flt(si.advances[0].advance_amount), flt(si.grand_total))
	si.insert()
	si.submit()
	return si


def add_reference(pe, doctype, name, amount):
	pe.append(
		"references", {"reference_doctype": doctype, "reference_name": name, "allocated_amount": amount}
	)
	pe.paid_amount += amount
	pe.received_amount += amount


class TestAdvanceInvoiceFormAssets(IntegrationTestCase):
	def test_sales_order_connections_show_advance_invoices(self):
		transactions = frappe.get_meta("Sales Order").get_dashboard_data().transactions
		self.assertTrue(any("Advance Invoice" in group["items"] for group in transactions))


class TestAdvanceInvoiceCreation(IntegrationTestCase):
	def test_percentage_invoice_bills_share_of_order_without_touching_it(self):
		so = make_order(1000)

		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})
		ai.insert()
		self.assertEqual(ai.title, ai.name)  # placeholder while draft

		ai.submit()
		so.reload()

		self.assertEqual(flt(ai.net_total), 500)
		self.assertAlmostEqual(flt(ai.grand_total), flt(so.grand_total) / 2, places=2)
		self.assertEqual(ai.status, "Unpaid")
		self.assertFalse(frappe.db.exists("GL Entry", {"voucher_no": ai.name}))
		self.assertEqual(flt(so.per_billed), 0)

	def test_number_comes_from_naming_series_on_submit(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "items"})
		ai.insert()
		self.assertEqual(ai.naming_series, "ARE-.YYYY.-.#####")
		self.assertFalse(ai.name.startswith("ARE-"))  # the name stays a hash

		ai.submit()
		self.assertTrue(ai.title.startswith(f"ARE-{getdate().year}-"))
		self.assertFalse(ai.name.startswith("ARE-"))

	def test_header_fields_come_from_order_and_company(self):
		self.addCleanup(
			frappe.db.set_value,
			"Company",
			COMPANY,
			"tax_id",
			frappe.db.get_value("Company", COMPANY, "tax_id"),
		)
		frappe.db.set_value("Company", COMPANY, "tax_id", "DE123456789")
		so = make_order()
		so.db_set({"po_no": "PO-4711", "po_date": "2026-01-15"})

		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()

		self.assertEqual(ai.po_no, "PO-4711")
		self.assertEqual(getdate(ai.po_date), getdate("2026-01-15"))
		self.assertEqual(ai.company_tax_id, "DE123456789")

	def test_expected_dates_come_from_the_order_and_can_be_changed_on_the_draft(self):
		so = make_order()
		so.db_set({"from_date": "2027-02-01", "to_date": "2027-02-28"})

		for mode in ("items", "percentage"):
			with self.subTest(mode=mode):
				ai = make_advance_invoice(so.name, args={"mode": mode, "percentage": 30})
				ai.insert()

				self.assertEqual(getdate(ai.delivery_date), getdate(so.delivery_date))
				self.assertEqual(getdate(ai.from_date), getdate("2027-02-01"))
				self.assertEqual(getdate(ai.to_date), getdate("2027-02-28"))

		ai.delivery_date = "2027-03-15"
		ai.from_date = None
		ai.save()
		ai.reload()
		self.assertEqual(getdate(ai.delivery_date), getdate("2027-03-15"))
		self.assertIsNone(ai.from_date)
		self.assertEqual(getdate(ai.to_date), getdate("2027-02-28"))

		ai.submit()
		ai.delivery_date = "2027-04-01"
		with self.assertRaises(frappe.UpdateAfterSubmitError):
			ai.save()

	def test_service_period_must_not_end_before_it_starts(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "items"})
		ai.from_date = "2027-03-01"
		ai.to_date = "2027-02-28"

		with self.assertRaises(frappe.exceptions.InvalidDates):
			ai.insert()

		ai.to_date = "2027-03-01"
		ai.insert()

	def test_advance_invoice_is_never_rounded(self):
		# With a smallest fraction of 0.05 ERPNext would round 595.06 to 595.05, and the
		# payment schedule would ask for less than the outstanding amount.
		original = frappe.db.get_value("Currency", "EUR", "smallest_currency_fraction_value")
		self.addCleanup(frappe.db.set_value, "Currency", "EUR", "smallest_currency_fraction_value", original)
		frappe.db.set_value("Currency", "EUR", "smallest_currency_fraction_value", 0.05)

		ai = submitted_advance_invoice(make_order(1000.10))

		self.assertEqual(flt(ai.grand_total), 595.06)
		self.assertEqual(flt(ai.rounded_total), 0)
		self.assertEqual(flt(ai.payment_schedule[0].payment_amount), 595.06)
		self.assertEqual(flt(ai.outstanding_amount), 595.06)

	def test_percentage_invoice_does_not_repeat_order_discount(self):
		so = make_order(1000, discount_amount=100)

		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})

		self.assertEqual(flt(ai.net_total), 450)
		self.assertAlmostEqual(flt(ai.grand_total), flt(so.grand_total) / 2, places=2)

	def test_percentage_line_takes_name_description_and_uom_from_settings(self):
		settings = frappe.get_single("Advance Invoice Settings")
		original = {field: settings.get(field) for field in ("item_name", "item_description", "uom")}
		self.addCleanup(frappe.db.set_single_value, "Advance Invoice Settings", original)
		settings.item_name = "Abschlag"
		settings.item_description = "{percentage} % of {sales_order} from {order_date}, PO {po_no}"
		settings.uom = "Unit"
		settings.save()
		so = make_order()
		so.db_set("po_no", "PO-4711")

		[line] = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30}).items

		self.assertEqual(line.item_name, "Abschlag")
		self.assertEqual(
			line.description, f"30 % of {so.name} from {formatdate(so.transaction_date)}, PO PO-4711"
		)
		self.assertEqual(line.uom, "Unit")

	def test_item_text_from_settings_is_translated_into_the_language_of_the_order(self):
		settings = frappe.get_single("Advance Invoice Settings")
		self.addCleanup(
			frappe.db.set_single_value,
			"Advance Invoice Settings",
			"item_description",
			settings.item_description,
		)
		settings.item_description = "{percentage} % of {sales_order}"
		settings.save()
		translation = frappe.get_doc(
			{
				"doctype": "Translation",
				"language": "de",
				"source_text": "{percentage} % of {sales_order}",
				"translated_text": "{percentage} % von {sales_order}",
			}
		).insert()
		self.addCleanup(translation.delete)
		so = make_order(1000)
		so.db_set("language", "de")
		self.assertNotEqual(frappe.local.lang, "de")

		[line] = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30}).items

		self.assertEqual(line.description, f"30 % von {so.name}")

	def test_settings_accept_only_the_plain_placeholders(self):
		settings = frappe.get_single("Advance Invoice Settings")
		settings.item_description = "{percentage} % {sales_order} {order_date} {po_no}"
		settings.validate()

		for text in ("{customer}", "{percentage", "{percentage.upper}", "{percentage:{po_no}}", "{po_no!r}"):
			settings.item_description = text
			with self.subTest(text=text):
				self.assertRaisesRegex(frappe.ValidationError, "placeholders", settings.validate)

	def test_percentage_line_is_worded_in_the_language_of_the_order(self):
		translation = frappe.get_doc(
			{
				"doctype": "Translation",
				"language": "de",
				"source_text": "Advance Payment",
				"translated_text": "Anzahlung (Test)",
			}
		).insert()
		self.addCleanup(translation.delete)
		so = make_order(1000)
		so.db_set("language", "de")
		self.assertNotEqual(frappe.local.lang, "de")

		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30})

		self.assertEqual(ai.items[0].item_name, "Anzahlung (Test)")

	def test_items_mode_leaves_full_quantity_for_the_final_invoice(self):
		# No billing via so_detail, otherwise make_sales_invoice would take the rest only.
		so = make_order(1000)
		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()
		ai.submit()

		si = make_sales_invoice(so.name)

		self.assertEqual(flt(si.items[0].qty), 2)
		self.assertEqual(flt(si.net_total), 1000)

	def test_foreign_currency_order_keeps_currency_and_amounts(self):
		so = make_order(1000, customer=USD_CUSTOMER, currency="USD", conversion_rate=0.9)

		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()

		self.assertEqual(ai.currency, "USD")
		self.assertEqual(flt(ai.conversion_rate), 0.9)
		self.assertEqual(flt(ai.grand_total), 1190)
		self.assertEqual(flt(ai.base_grand_total), 1071)

	def test_party_account_in_other_currency_is_rejected(self):
		# A USD order against the customer's EUR receivable account: payments
		# would be in EUR and could not be compared with the invoice.
		so = make_order(1000, currency="USD", conversion_rate=0.9)

		ai = make_advance_invoice(so.name, args={"mode": "items"})
		with self.assertRaises(frappe.ValidationError):
			ai.insert()

	def test_company_customer_currency_and_price_list_come_from_the_order(self):
		so = make_order(1000, customer=USD_CUSTOMER, currency="USD", conversion_rate=0.9)
		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})
		ai.company = "_Test Company"
		ai.customer = CUSTOMER
		ai.currency = "EUR"
		ai.selling_price_list = "Standard Selling"

		ai.insert()

		self.assertEqual(
			(ai.company, ai.customer, ai.currency, ai.selling_price_list),
			(COMPANY, USD_CUSTOMER, "USD", so.selling_price_list),
		)
		self.assertNotEqual(so.selling_price_list, "Standard Selling")

	def test_submit_refuses_a_customer_that_is_not_the_one_of_the_order(self):
		# Submitting a saved draft does not fetch from the order again.
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
		ai.insert()
		ai.customer = OTHER_CUSTOMER

		self.assertRaisesRegex(frappe.ValidationError, "Customer must match", ai.submit)

	def test_lines_of_another_order_are_refused(self):
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
		ai.insert()
		ai.sales_order = make_order(1000).name

		self.assertRaisesRegex(frappe.ValidationError, "belongs to Sales Order", ai.save)

	def test_percentage_lines_of_another_order_are_refused(self):
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "percentage", "percentage": 50})
		ai.insert()
		ai.sales_order = make_order(1000).name

		self.assertRaisesRegex(frappe.ValidationError, "belongs to Sales Order", ai.save)

	def test_percentage_scales_actual_charges(self):
		freight = {
			"charge_type": "Actual",
			"account_head": "Administrative Expenses - _TC2",
			"description": "Freight",
			"tax_amount": 100,
		}
		so = make_order(1000, taxes=(VAT_19, freight))

		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 10})
		ai.insert()

		self.assertEqual(flt(ai.net_total), 100)
		self.assertEqual([flt(tax.tax_amount) for tax in ai.taxes], [19, 10])
		self.assertFalse(ai.shipping_rule)

	def test_percentage_of_order_with_tax_inclusive_prices(self):
		so = make_order(1190, taxes=({**VAT_19, "included_in_print_rate": 1},))
		self.assertEqual(flt(so.net_total), 1000)

		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30})
		ai.insert()

		self.assertEqual(flt(ai.net_total), 300)
		self.assertEqual(flt(ai.total_taxes_and_charges), 57)
		self.assertEqual(flt(ai.grand_total), 357)

	def test_order_without_taxes_gives_invoice_without_taxes(self):
		so = make_order(1000, taxes=())

		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()

		self.assertEqual(flt(so.total_taxes_and_charges), 0)
		self.assertFalse(ai.taxes)
		self.assertEqual(flt(ai.grand_total), 1000)

	def test_fully_billed_order_is_refused(self):
		so = make_order(1000)
		make_sales_invoice(so.name).insert().submit()

		with self.assertRaises(frappe.ValidationError):
			make_advance_invoice(so.name, args={"mode": "items"})

	def test_draft_is_not_submitted_once_the_order_is_fully_billed(self):
		so = make_order(1000)
		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()
		make_sales_invoice(so.name).insert().submit()

		with self.assertRaises(frappe.ValidationError):
			ai.submit()

	def test_percentage_lines_per_tax_group_show_rate_not_template_name(self):
		template = make_item_tax_template()
		so = make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 600},
				{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": template},
			],
			taxes=(VAT_19, {**VAT_19, "account_head": "Umsatzsteuer 7 % - _TC2", "rate": 0}),
		)

		lines = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50}).items

		self.assertEqual([flt(line.rate) for line in lines], [300, 200])
		self.assertFalse(any(template in line.description for line in lines))
		self.assertIn("7 %", lines[1].description)

	def test_unsaved_invoice_carries_item_tax_rates_for_the_form(self):
		"""The form computes VAT from `item_tax_rate`; without it an unsaved
		invoice shows no VAT when the rate comes from an Item Tax Template."""
		template = make_item_tax_template()
		so = make_order(
			items=[{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": template}],
			taxes=({**VAT_19, "account_head": "Umsatzsteuer 7 % - _TC2", "rate": 0},),
		)

		unsaved = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50}).as_dict()

		item_tax_rate = frappe.parse_json(unsaved["items"][0]["item_tax_rate"])
		self.assertEqual(item_tax_rate["Umsatzsteuer 7 % - _TC2"], 7)
		self.assertEqual(flt(unsaved["grand_total"]), 214)

	def test_draft_status_and_unique_number(self):
		so = make_order(1000)
		first = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})
		first.insert()
		self.assertEqual(first.status, "Draft")
		first.submit()

		# A series reset must not issue the same number twice.
		series = NamingSeries(first.naming_series)
		series.update_counter(series.get_current_value() - 1)
		second = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})
		second.insert()
		with self.assertRaises(frappe.UniqueValidationError):
			second.submit()

	def test_cancelled_invoice_can_be_amended(self):
		ai = submitted_advance_invoice(make_order(1000))
		set_closed(ai.name, 1)
		ai.reload()
		ai.cancel()

		# Desk's Amend copies the no-copy fields too: the number and the close flag.
		amended = frappe.copy_doc(ai)
		amended.docstatus = 0
		amended.amended_from = ai.name
		self.assertEqual(amended.title, ai.title)
		amended.insert()

		self.assertNotEqual(amended.title, ai.title)
		self.assertFalse(amended.is_closed)

		amended.submit()

		self.assertTrue(amended.title.startswith(f"ARE-{getdate().year}-"))
		self.assertNotEqual(amended.title, ai.title)
		self.assertEqual(amended.status, "Unpaid")

	def test_deleting_the_last_cancelled_invoice_gives_its_number_back(self):
		ai = submitted_advance_invoice(make_order(1000), 20)
		number = ai.title
		ai.cancel()
		frappe.delete_doc("Advance Invoice", ai.name)

		self.assertEqual(submitted_advance_invoice(make_order(1000), 20).title, number)

	def test_deleting_an_earlier_cancelled_invoice_leaves_the_number_gap(self):
		so = make_order(1000)
		first = submitted_advance_invoice(so, 20)
		second = submitted_advance_invoice(so, 20)
		first.cancel()
		frappe.delete_doc("Advance Invoice", first.name)

		third = submitted_advance_invoice(so, 20)
		self.assertEqual(int(third.title[-5:]), int(second.title[-5:]) + 1)

	def test_duplicate_does_not_keep_the_posting_date(self):
		self.assertTrue(frappe.get_meta("Advance Invoice").get_field("posting_date").no_copy)

		ai = make_advance_invoice(make_order(1000).name, args={"mode": "percentage", "percentage": 50})
		ai.posting_date = add_days(nowdate(), -5)
		ai.insert()
		duplicate = frappe.copy_doc(ai, ignore_no_copy=False)  # as the form does
		duplicate.insert()

		self.assertEqual(getdate(duplicate.posting_date), getdate(nowdate()))

	def test_in_words_state_the_amount_of_the_invoice_not_of_the_order(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 30)

		self.assertEqual(flt(ai.grand_total), 357)
		self.assertEqual(ai.in_words, money_in_words(357, "EUR"))
		self.assertEqual(ai.base_in_words, money_in_words(357, "EUR"))
		self.assertNotEqual(ai.in_words, so.in_words)

	def test_advance_invoice_needs_a_positive_net_total(self):
		so = make_order(1000)
		# The empty starting row of a new form.
		empty = frappe.new_doc("Advance Invoice")
		empty.sales_order = so.name
		empty.append("items", {})
		negative = make_advance_invoice(so.name, args={"mode": "items"})
		negative.items[0].qty = -1
		# A duplicate loses is_return but keeps the negative quantities.
		storno = make_advance_return(submitted_advance_invoice(so, 50).name).insert()
		duplicate = frappe.copy_doc(storno, ignore_no_copy=False)

		for draft in (empty, negative, duplicate):
			with self.assertRaisesRegex(frappe.ValidationError, "needs a positive amount"):
				draft.insert()

	def test_advances_cannot_exceed_the_order(self):
		so = make_order(1000)
		submitted_advance_invoice(so, 60)

		# Refused when the dialog creates the lines, not only on save.
		with self.assertRaisesRegex(frappe.ValidationError, re.escape(fmt_money(400, currency="EUR"))):
			make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})

		# The lines of the items mode are reduced on the draft; checked on save.
		self.assertRaisesRegex(
			frappe.ValidationError,
			"cannot exceed",
			make_advance_invoice(so.name, args={"mode": "items"}).insert,
		)
		self.assertEqual(flt(submitted_advance_invoice(so, 40).net_total), 400)

	def test_final_invoices_count_towards_the_limit(self):
		# 1,000 net: an Advance Invoice of 300 that no final invoice deducts, a final invoice of 500.
		so = make_order(items=[{"item_code": ITEM, "qty": 10, "rate": 100}])
		submitted_advance_invoice(so, 30)
		si = make_sales_invoice(so.name)
		si.items[0].qty = 5
		si.insert()
		si.submit()

		with self.assertRaisesRegex(frappe.ValidationError, re.escape(fmt_money(200, currency="EUR"))):
			make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 21})
		make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 20}).insert()

	def test_advance_deducted_on_a_final_invoice_counts_once(self):
		so = make_order(items=[{"item_code": ITEM, "qty": 10, "rate": 100}])
		pay(submitted_advance_invoice(so, 30))
		partial_final_invoice(so, 5)  # 500 net, deducting the 300

		with self.assertRaisesRegex(frappe.ValidationError, "left to bill"):
			make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 51})
		make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50}).insert()

	def test_closed_advance_invoice_counts_only_with_what_was_paid(self):
		so = make_order(items=[{"item_code": ITEM, "qty": 10, "rate": 100}])
		unpaid = submitted_advance_invoice(so, 30)
		partly_paid = submitted_advance_invoice(so, 60)
		pay(partly_paid, 119)  # 100 net

		with self.assertRaisesRegex(frappe.ValidationError, "left to bill"):
			make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 11})

		# Closed: not to be paid (any more). What was paid stays an advance.
		for ai in (unpaid, partly_paid):
			set_closed(ai.name, 1)
		with self.assertRaisesRegex(frappe.ValidationError, "left to bill"):
			make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 91})
		make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 90}).insert()

	def test_order_must_be_submitted_and_neither_closed_nor_on_hold(self):
		for status in ("Closed", "On Hold"):
			with self.subTest(status=status):
				so = make_order(1000)
				ai = make_advance_invoice(so.name, args={"mode": "items"})
				ai.insert()
				so.update_status(status)

				self.assertRaisesRegex(frappe.ValidationError, status, ai.save)
				ai.reload()
				self.assertRaisesRegex(frappe.ValidationError, status, ai.submit)

		draft_order = frappe.copy_doc(make_order(1000))
		draft_order.docstatus = 0  # kept by copy_doc in tests
		draft_order.insert()
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
		ai.sales_order = draft_order.name

		self.assertRaisesRegex(frappe.ValidationError, f"{draft_order.name} is", ai.insert)

	def test_closed_order_still_takes_cancellation_invoices_and_cancelling(self):
		so = make_order(1000)
		returned = submitted_advance_invoice(so, 30)
		cancelled = submitted_advance_invoice(so, 30)
		so.reload()
		so.update_status("Closed")

		make_advance_return(returned.name).insert().submit()
		cancelled.cancel()

		self.assertEqual(frappe.db.get_value("Advance Invoice", returned.name, "status"), "Return Issued")
		self.assertEqual(cancelled.docstatus, 2)

	def test_all_items_only_without_discount_or_with_a_percentage_on_the_net_total(self):
		for apply_discount_on, amount, percentage in (
			("Grand Total", 119, 0),
			("Grand Total", 0, 10),
			("Net Total", 100, 0),
		):
			with self.subTest(apply_discount_on=apply_discount_on, amount=amount, percentage=percentage):
				so = make_order(
					1000,
					discount_amount=amount,
					discount_percentage=percentage,
					apply_discount_on=apply_discount_on,
				)

				self.assertTrue(get_dialog_data(so.name)["only_percentage"])
				with self.assertRaisesRegex(frappe.ValidationError, "Only a percentage"):
					make_advance_invoice(so.name, args={"mode": "items"})
				make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30}).insert()

		so = make_order(
			items=[{"item_code": ITEM, "qty": 1, "rate": 600}, {"item_code": ITEM_2, "qty": 1, "rate": 400}],
			discount_percentage=10,
		)
		self.assertFalse(get_dialog_data(so.name)["only_percentage"])
		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.remove(ai.items[1])
		ai.insert()

		self.assertEqual((flt(ai.discount_amount), flt(ai.net_total)), (60, 540))

	def test_percentage_out_of_range_is_rejected(self):
		so = make_order()
		for percentage in (0, 101):
			with self.assertRaises(frappe.ValidationError):
				make_advance_invoice(so.name, args={"mode": "percentage", "percentage": percentage})

	def test_sales_order_opens_a_new_invoice(self):
		# The Sales Order's dialog calls make_mapped_doc, which passes args as flags.
		so = make_order(1000)

		ai = make_mapped_doc(
			MAKE_ADVANCE_INVOICE, so.name, args=json.dumps({"mode": "percentage", "percentage": 25})
		)
		frappe.flags.args = None

		self.assertEqual(ai.sales_order, so.name)
		self.assertEqual(flt(ai.net_total), 250)

	def test_form_maps_into_the_open_draft(self):
		# "Get Items from Sales Order" calls map_docs with the unsaved form document.
		so = make_order(1000)
		draft = frappe.new_doc("Advance Invoice")
		draft.name = "new-advance-invoice-1"
		draft.posting_date = add_days(nowdate(), 2)
		draft.sales_order = so.name
		# A default template filled in by the form; the order's taxes must win.
		draft.append(
			"taxes",
			{"charge_type": "On Net Total", "account_head": VAT_ACCOUNT, "description": "zero", "rate": 0},
		)

		for args in ({"mode": "items"}, {"mode": "percentage", "percentage": 20}):
			ai = map_docs(MAKE_ADVANCE_INVOICE, json.dumps([so.name]), draft.as_json(), json.dumps(args))
			self.assertEqual(ai.name, draft.name)
			self.assertEqual(getdate(ai.posting_date), getdate(add_days(nowdate(), 2)))
			self.assertEqual([flt(tax.rate) for tax in ai.taxes], [19])

		self.assertEqual(flt(ai.net_total), 200)
		self.assertEqual(flt(ai.grand_total), 238)

	def test_getting_items_again_replaces_the_lines_of_the_draft(self):
		so = make_order(1000)
		draft = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 20})
		draft.insert()

		for args, net_total in (
			({"mode": "percentage", "percentage": 30}, 300),
			({"mode": "items"}, 1000),
			({"mode": "items"}, 1000),
		):
			draft = map_docs(MAKE_ADVANCE_INVOICE, json.dumps([so.name]), draft.as_json(), json.dumps(args))
			self.assertEqual(len(draft.items), 1)
			self.assertEqual(flt(draft.net_total), net_total)

	def test_getting_items_again_takes_the_taxes_of_the_order(self):
		template = make_vat_19_template()
		for so, template_on_draft in ((make_order(1000, taxes=()), template), (make_order(1000), None)):
			so.db_set("taxes_and_charges", None if template_on_draft else template)
			# A new draft from the list gets the default template from ERPNext.
			draft = frappe.new_doc("Advance Invoice")
			draft.name = "new-advance-invoice-1"
			draft.sales_order = so.name
			draft.taxes_and_charges = template_on_draft
			if template_on_draft:
				draft.append("taxes", VAT_19)

			ai = map_docs(MAKE_ADVANCE_INVOICE, json.dumps([so.name]), draft.as_json(), json.dumps({}))

			with self.subTest(template_on_draft=template_on_draft):
				self.assertEqual(ai.taxes_and_charges, so.taxes_and_charges)
				self.assertEqual([flt(tax.rate) for tax in ai.taxes], [flt(tax.rate) for tax in so.taxes])
				self.assertEqual(flt(ai.grand_total), flt(so.grand_total))

	def test_getting_items_again_takes_the_dates_of_the_order(self):
		so = make_order(1000)
		so.db_set({"from_date": "2027-02-01", "to_date": "2027-02-28"})
		draft = make_advance_invoice(so.name, args={"mode": "items"})
		draft.insert()
		so.db_set({"from_date": None, "to_date": "2027-03-31"})

		draft = map_docs(MAKE_ADVANCE_INVOICE, json.dumps([so.name]), draft.as_json(), json.dumps({}))
		draft.save()

		self.assertEqual(getdate(draft.delivery_date), getdate(so.delivery_date))
		self.assertIsNone(draft.from_date)
		self.assertEqual(getdate(draft.to_date), getdate("2027-03-31"))


class TestAdvanceInvoicePricing(IntegrationTestCase):
	def test_items_mode_keeps_order_prices_when_pricing_rules_change(self):
		pricing_rule = frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "_Test Advance Invoice Rate",
				"apply_on": "Item Code",
				"items": [{"item_code": ITEM}],
				"selling": 1,
				"company": COMPANY,
				"currency": "EUR",
				"rate_or_discount": "Rate",
				"rate": 400,
			}
		).insert()
		self.addCleanup(frappe.db.set_value, "Pricing Rule", pricing_rule.name, "disable", 1)
		so = make_order(1000)
		self.assertEqual(flt(so.items[0].rate), 400)

		pricing_rule.rate = 300
		pricing_rule.save()
		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()
		ai.save()

		self.assertEqual(flt(ai.items[0].rate), 400)
		self.assertEqual(flt(ai.net_total), 800)


class TestAdvanceInvoiceDueDate(IntegrationTestCase):
	def test_default_percentage_prefills_orders_without_a_plan(self):
		original = frappe.db.get_single_value("Advance Invoice Settings", "default_percentage")
		self.addCleanup(
			frappe.db.set_single_value, "Advance Invoice Settings", "default_percentage", original
		)
		frappe.db.set_single_value("Advance Invoice Settings", "default_percentage", 30)

		so = make_order(1000)
		self.assertEqual(get_dialog_data(so.name)["percentage"], 30)
		# After the first advance, the default would be a guess.
		submitted_advance_invoice(so, 30)
		self.assertIsNone(get_dialog_data(so.name)["percentage"])

		# A payment schedule with advance rows wins over the default.
		planned = make_order(1000, schedule=[(50, add_days(nowdate(), 7)), (50, add_days(nowdate(), 30))])
		self.assertEqual(get_dialog_data(planned.name)["percentage"], 50)

	def test_plan_row_sets_share_and_due_date(self):
		first_due, second_due = add_days(nowdate(), 7), add_days(nowdate(), 30)
		so = make_order(1000, schedule=[(30, first_due), (30, second_due), (40, add_days(nowdate(), 60))])
		self.assertEqual(get_dialog_data(so.name)["percentage"], 30)

		first = submitted_advance_invoice(so, 20)
		self.assertEqual([getdate(row.due_date) for row in first.payment_schedule], [getdate(first_due)])
		# 20 % of the first 30 % invoiced: 10 % of that row are left
		self.assertEqual(get_dialog_data(so.name)["percentage"], 10)

		submitted_advance_invoice(so, 10)
		second = submitted_advance_invoice(so, 30)
		self.assertEqual(getdate(second.due_date), getdate(second_due))

		# The last row belongs to the final invoice: no prefill, credit days apply.
		self.assertIsNone(get_dialog_data(so.name)["percentage"])
		third = submitted_advance_invoice(so, 10)
		credit_days = frappe.db.get_single_value("Advance Invoice Settings", "credit_days")
		self.assertEqual(getdate(third.due_date), getdate(add_days(third.posting_date, credit_days)))

	def test_plan_row_date_is_never_before_posting_date(self):
		so = make_order(
			transaction_date=add_days(nowdate(), -30),
			schedule=[(50, add_days(nowdate(), -20)), (50, add_days(nowdate(), 30))],
		)

		ai = submitted_advance_invoice(so, 50)

		self.assertEqual(getdate(ai.due_date), getdate(ai.posting_date))

	def test_single_term_template_applies_to_posting_date(self):
		template = make_single_term_template(discount=0)
		so = make_order(payment_terms_template=template)

		ai = submitted_advance_invoice(so, 30)

		[row] = ai.payment_schedule
		self.assertEqual(ai.payment_terms_template, template)
		self.assertEqual(getdate(row.due_date), getdate(add_days(ai.posting_date, 14)))

	def test_discount_term_of_the_order_is_not_taken_over(self):
		# The discount of the order is for the final invoice: credit days apply.
		so = make_order(payment_terms_template=make_single_term_template())

		ai = submitted_advance_invoice(so, 30)

		[row] = ai.payment_schedule
		credit_days = frappe.db.get_single_value("Advance Invoice Settings", "credit_days")
		self.assertIsNone(ai.payment_terms_template)
		self.assertFalse(row.payment_term)
		self.assertEqual(flt(row.discount), 0)
		self.assertEqual(getdate(row.due_date), getdate(add_days(ai.posting_date, credit_days)))

	def test_discount_term_of_a_plan_row_is_not_taken_over(self):
		make_single_term_template()
		net_term = make_single_term_template(discount=0).removesuffix(" only")
		# The description of a discount term usually states the discount, and it is printed.
		frappe.db.set_value("Payment Term", DISCOUNT_TERM, "description", "2 % discount within 7 days")
		frappe.db.set_value("Payment Term", net_term, "description", "Net within 14 days")
		due_date = add_days(nowdate(), 5)
		so = make_order(
			schedule=[
				(30, due_date, DISCOUNT_TERM),
				(30, add_days(nowdate(), 20), net_term),
				(40, add_days(nowdate(), 30)),
			]
		)
		self.assertEqual(flt(so.payment_schedule[0].discount), 2)
		self.assertEqual(so.payment_schedule[0].description, "2 % discount within 7 days")

		ai = submitted_advance_invoice(so, 30)

		[row] = ai.payment_schedule
		self.assertFalse(row.payment_term)
		self.assertFalse(row.description)
		self.assertEqual(flt(row.discount), 0)
		self.assertEqual(getdate(row.due_date), getdate(due_date))

		[row] = submitted_advance_invoice(so, 30).payment_schedule
		self.assertEqual((row.payment_term, row.description), (net_term, "Net within 14 days"))

	def test_discount_term_is_refused(self):
		make_single_term_template()
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "percentage", "percentage": 30})
		ai.payment_schedule[0].payment_term = DISCOUNT_TERM  # Frappe fetches its discount on save

		self.assertRaisesRegex(frappe.ValidationError, "early-payment discount", ai.insert)

	def test_without_plan_or_template_credit_days_apply(self):
		original = frappe.db.get_single_value("Advance Invoice Settings", "credit_days")
		self.addCleanup(frappe.db.set_single_value, "Advance Invoice Settings", "credit_days", original)
		frappe.db.set_single_value("Advance Invoice Settings", "credit_days", 21)
		so = make_order()

		ai = submitted_advance_invoice(so, 30)

		self.assertEqual(len(ai.payment_schedule), 1)
		self.assertEqual(getdate(ai.due_date), getdate(add_days(ai.posting_date, 21)))
		self.assertFalse(ai.payment_terms_template)

	def test_credit_days_default_applies_while_the_settings_were_never_saved(self):
		# An upgraded site has no Singles rows for a new field.
		frappe.db.savepoint("no_settings")
		self.addCleanup(frappe.clear_document_cache, "Advance Invoice Settings", "Advance Invoice Settings")
		self.addCleanup(frappe.db.rollback, save_point="no_settings")
		frappe.db.delete("Singles", {"doctype": "Advance Invoice Settings"})
		frappe.clear_document_cache("Advance Invoice Settings", "Advance Invoice Settings")

		ai = make_advance_invoice(make_order().name, args={"mode": "items"})

		self.assertEqual(getdate(ai.due_date), getdate(add_days(ai.posting_date, 8)))

	def test_multi_row_template_next_to_a_one_row_schedule_is_refused(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "percentage", "percentage": 30})
		ai.insert()
		template = make_two_term_template()

		ai.payment_terms_template = template

		self.assertRaisesRegex(frappe.ValidationError, template, ai.save)

	def test_template_picked_on_the_draft_is_kept_when_the_schedule_is_emptied(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "percentage", "percentage": 30})
		ai.insert()
		template = make_single_term_template(discount=0)

		# The form clears the schedule when the posting date changes.
		ai.payment_terms_template = template
		ai.posting_date = add_days(nowdate(), 5)
		ai.set("payment_schedule", [])
		ai.save()

		[row] = ai.payment_schedule
		self.assertEqual(ai.payment_terms_template, template)
		self.assertEqual(getdate(row.due_date), getdate(add_days(ai.posting_date, 14)))

	def test_multi_row_template_picked_on_the_draft_is_refused_not_replaced(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "percentage", "percentage": 30})
		ai.insert()

		ai.payment_terms_template = make_two_term_template()
		ai.set("payment_schedule", [])

		self.assertRaisesRegex(frappe.ValidationError, "exactly one row", ai.save)

	def test_discount_template_picked_on_the_draft_is_refused_not_replaced(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "percentage", "percentage": 30})
		ai.insert()

		ai.payment_terms_template = make_single_term_template()
		ai.set("payment_schedule", [])

		self.assertRaisesRegex(frappe.ValidationError, "early-payment discount", ai.save)

	def test_creation_from_an_order_with_a_multi_row_template_takes_the_plan_row(self):
		so = make_order(payment_terms_template=make_two_term_template())
		self.assertEqual(len(so.payment_schedule), 2)

		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30})
		ai.insert()

		[row] = ai.payment_schedule
		self.assertEqual(getdate(row.due_date), getdate(so.payment_schedule[0].due_date))
		self.assertIsNone(ai.payment_terms_template)

	def test_draft_without_template_follows_the_order_after_a_date_change(self):
		due_date = add_days(nowdate(), 20)
		so = make_order(schedule=[(50, due_date), (50, add_days(nowdate(), 30))])
		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30})
		ai.insert()

		ai.posting_date = add_days(nowdate(), 5)
		ai.set("payment_schedule", [])
		ai.save()

		[row] = ai.payment_schedule
		self.assertEqual(getdate(row.due_date), getdate(due_date))

	def test_default_terms_of_the_customer_do_not_replace_the_order_rule(self):
		for index, template in enumerate((make_single_term_template(discount=0), make_two_term_template())):
			with self.subTest(template=template):
				customer = frappe.get_doc(
					{
						"doctype": "Customer",
						"customer_name": f"_Test Advance Invoice Customer Terms {index}",
						"customer_group": "_Test Customer Group",
						"territory": "_Test Territory",
						"payment_terms": template,
					}
				).insert()
				due_date = add_days(nowdate(), 20)
				so = make_order(
					customer=customer.name, schedule=[(50, due_date), (50, add_days(nowdate(), 30))]
				)
				ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 30})
				ai.insert()

				ai.posting_date = add_days(nowdate(), 5)
				ai.set("payment_schedule", [])
				ai.save()

				[row] = ai.payment_schedule
				self.assertEqual(getdate(row.due_date), getdate(due_date))
				self.assertFalse(ai.payment_terms_template)

	def test_due_date_changed_on_the_draft_survives_a_save(self):
		ai = make_advance_invoice(make_order().name, args={"mode": "percentage", "percentage": 30})
		ai.insert()
		due_date = add_days(nowdate(), 45)

		ai.payment_schedule[0].due_date = due_date
		ai.save()

		self.assertEqual(getdate(ai.payment_schedule[0].due_date), getdate(due_date))
		self.assertEqual(getdate(ai.due_date), getdate(due_date))


def make_item_tax_template():
	name = "_Test Advance Invoice 7 % - _TC2"
	if not frappe.db.exists("Item Tax Template", name):
		frappe.get_doc(
			{
				"doctype": "Item Tax Template",
				"title": "_Test Advance Invoice 7 %",
				"company": COMPANY,
				"taxes": [
					{"tax_type": VAT_ACCOUNT, "tax_rate": 0},
					{"tax_type": "Umsatzsteuer 7 % - _TC2", "tax_rate": 7},
				],
			}
		).insert()
	return name


def make_vat_19_template() -> str:
	name = "_Test Advance Invoice VAT 19 % - _TC2"
	if not frappe.db.exists("Sales Taxes and Charges Template", name):
		frappe.get_doc(
			{
				"doctype": "Sales Taxes and Charges Template",
				"title": "_Test Advance Invoice VAT 19 %",
				"company": COMPANY,
				"taxes": [VAT_19],
			}
		).insert()
	return name


def make_single_term_template(discount=2):
	"""14 days net; with a discount, 2 % within 7 days."""
	term = DISCOUNT_TERM if discount else "_Test Advance Invoice 14 days"
	if not frappe.db.exists("Payment Term", term):
		early_payment = {
			"discount_type": "Percentage",
			"discount": discount,
			"discount_validity_based_on": "Day(s) after invoice date",
			"discount_validity": 7,
		}
		frappe.get_doc(
			{
				"doctype": "Payment Term",
				"payment_term_name": term,
				"due_date_based_on": "Day(s) after invoice date",
				"credit_days": 14,
				"invoice_portion": 100,
				**(early_payment if discount else {}),
			}
		).insert()
	template = f"{term} only"
	if not frappe.db.exists("Payment Terms Template", template):
		frappe.get_doc(
			{
				"doctype": "Payment Terms Template",
				"template_name": template,
				"terms": [{"payment_term": term, "invoice_portion": 100}],
			}
		).insert()
	return template


def make_two_term_template():
	"""50 % after 14 days, 50 % after 30 days."""
	terms = {"_Test Advance Invoice 14 days": 14, "_Test Advance Invoice 30 days": 30}
	for term, credit_days in terms.items():
		if not frappe.db.exists("Payment Term", term):
			frappe.get_doc(
				{
					"doctype": "Payment Term",
					"payment_term_name": term,
					"due_date_based_on": "Day(s) after invoice date",
					"credit_days": credit_days,
					"invoice_portion": 50,
				}
			).insert()
	template = "_Test Advance Invoice 14 and 30 days"
	if not frappe.db.exists("Payment Terms Template", template):
		frappe.get_doc(
			{
				"doctype": "Payment Terms Template",
				"template_name": template,
				"terms": [{"payment_term": term, "invoice_portion": 50} for term in terms],
			}
		).insert()
	return template


def make_vat_accounts() -> tuple[str, str]:
	"""Two VAT accounts: the first without a tax rate, the second with 5 %."""
	parent_account = frappe.db.get_value("Account", VAT_ACCOUNT, "parent_account")
	accounts = []
	for account_name, tax_rate in (("_Test Advance Invoice VAT A", 0), ("_Test Advance Invoice VAT B", 5)):
		account = f"{account_name} - _TC2"
		if not frappe.db.exists("Account", account):
			frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": account_name,
					"parent_account": parent_account,
					"company": COMPANY,
					"account_type": "Tax",
					"tax_rate": tax_rate,
				}
			).insert()
		accounts.append(account)
	return tuple(accounts)


def make_vat_template(rates: dict) -> str:
	"""Item Tax Template with the given rate per tax account."""
	title = "_Test Advance Invoice VAT " + ", ".join(
		f"{rate} on {account}" for account, rate in rates.items()
	)
	name = f"{title} - _TC2"
	if not frappe.db.exists("Item Tax Template", name):
		frappe.get_doc(
			{
				"doctype": "Item Tax Template",
				"title": title,
				"company": COMPANY,
				"taxes": [{"tax_type": account, "tax_rate": rate} for account, rate in rates.items()],
			}
		).insert()
	return name


def make_vat_order(account_1: str, account_2: str, rates_1: dict, rates_2: dict):
	"""Order of two lines (600 and 400 net) that take their VAT rates from Item Tax
	Templates; the tax rows have rate 0."""
	taxes = [
		{"charge_type": "On Net Total", "account_head": account, "description": account, "rate": 0}
		for account in dict.fromkeys((account_1, account_2))
	]
	items = [
		{"item_code": ITEM, "qty": 1, "rate": 600, "item_tax_template": make_vat_template(rates_1)},
		{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": make_vat_template(rates_2)},
	]
	return make_order(items=items, taxes=taxes)


def deducted_rates(sales_order: str) -> dict:
	"""The VAT rate per tax account that the final invoice states for the advance."""
	si = make_sales_invoice(sales_order)
	si.set_advances()
	[payment] = get_advance_payments(si)
	return {tax.account_head: tax.rate for tax in payment.taxes}


class TestAdvanceInvoicePayment(IntegrationTestCase):
	def test_payments_drive_outstanding_and_status(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so)

		pe = pay(ai, 100)
		self.assertEqual(pe.advance_invoice, ai.name)
		self.assertEqual(pe.reference_no, ai.title)
		self.assertEqual(flt(pe.references[0].allocated_amount), 100)  # partial payment, partial allocation
		self.assertFalse(pe.taxes)
		self.assertEqual(ai.status, "Partly Paid")
		self.assertAlmostEqual(flt(ai.outstanding_amount), flt(ai.grand_total) - 100, places=2)

		pay(ai)
		self.assertEqual(ai.status, "Paid")
		self.assertEqual(flt(ai.outstanding_amount), 0)

		pe.cancel()
		ai.reload()
		self.assertEqual(ai.status, "Partly Paid")
		self.assertAlmostEqual(flt(ai.outstanding_amount), 100, places=2)

	def test_overpayment_does_not_block_submit(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 30)

		pay(ai, flt(ai.grand_total) + 50)

		self.assertEqual(ai.status, "Paid")
		self.assertEqual(flt(ai.outstanding_amount), 0)

	def test_overpayment_shows_a_warning(self):
		ai = submitted_advance_invoice(make_order(1000), 30)

		def warnings(amount):
			pe = make_payment_entry(ai.name, amount)
			pe.reference_date = nowdate()
			frappe.clear_messages()
			pe.insert()
			return [m.get("message") for m in frappe.get_message_log() if "more than" in m.get("message")]

		self.assertFalse(warnings(357))
		[warning] = warnings(407)
		self.assertIn(fmt_money(50, currency="EUR"), warning)
		self.assertIn(ai.title, warning)

	def test_payment_ignores_the_discount_of_the_order(self):
		# ERPNext would deduct 2 % of the whole order (23.80) from this part payment.
		so = make_order(1000, payment_terms_template=make_single_term_template())
		ai = submitted_advance_invoice(so, 30)

		pe = make_payment_entry(ai.name)

		self.assertEqual((pe.paid_amount, pe.received_amount), (357, 357))
		self.assertFalse(pe.deductions)
		self.assertEqual((pe.total_allocated_amount, pe.unallocated_amount), (357, 0))
		self.assertEqual(getdate(pe.reference_date), getdate(nowdate()))

	def test_unlinked_payment_names_the_open_advance_invoices(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 20)

		def notices(pe):
			pe.reference_date = nowdate()
			frappe.clear_messages()
			pe.insert()
			return [
				m.get("message")
				for m in frappe.get_message_log()
				if m.get("title") == "Open Advance Invoices"
			]

		# The app does not guess which Advance Invoice the payment is for.
		unlinked = make_payment_entry(ai.name, 10)
		unlinked.advance_invoice = None
		[notice] = notices(unlinked)
		self.assertIn(ai.title, notice)
		unlinked.submit()
		self.assertFalse(unlinked.advance_invoice)
		self.assertEqual(frappe.db.get_value("Advance Invoice", ai.name, "status"), "Unpaid")

		self.assertFalse(notices(make_payment_entry(ai.name, 10)))
		without_advance_invoice = get_payment_entry("Sales Order", make_order(1000).name, party_amount=100)
		without_advance_invoice.reference_no = "_Test order without Advance Invoice"
		self.assertFalse(notices(without_advance_invoice))

		# A paid Advance Invoice is not offered any more.
		pay(ai)
		after_paid = make_payment_entry(ai.name, 10)
		after_paid.advance_invoice = None
		self.assertFalse(notices(after_paid))

	def test_linked_invoice_must_belong_to_order_and_customer(self):
		ai = submitted_advance_invoice(make_order(1000))
		other_order = make_order(1000)
		other_customer_order = make_order(1000, customer=OTHER_CUSTOMER)

		for so in (other_order, other_customer_order):
			pe = make_payment_entry(submitted_advance_invoice(so).name)
			pe.advance_invoice = ai.name
			pe.reference_date = nowdate()
			with self.assertRaises(frappe.ValidationError):
				pe.insert()

	def test_linked_payment_references_only_the_order_and_its_invoices(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 20)
		unrelated = make_sales_invoice(make_order(1000).name)
		unrelated.insert()
		unrelated.submit()
		own = make_sales_invoice(so.name)
		own.items[0].qty = 1
		own.insert()
		own.submit()

		def payment(invoice, advance_invoice):
			pe = make_payment_entry(ai.name)
			pe.advance_invoice = advance_invoice
			pe.reference_date = nowdate()
			add_reference(pe, "Sales Invoice", invoice.name, 100)
			return pe

		# The whole payment would count towards the Advance Invoice.
		with self.assertRaisesRegex(
			frappe.ValidationError, f"can only reference Sales Order.*{unrelated.name}"
		):
			payment(unrelated, ai.name).insert()

		# Without the link a plain payment.
		self.assertFalse(payment(unrelated, None).insert().advance_invoice)

		pe = payment(own, ai.name).insert()
		self.assertEqual(pe.advance_invoice, ai.name)

		# Two rows for the same order, as ERPNext makes them per payment term, are one order.
		add_reference(pe, "Sales Order", ai.sales_order, 10)
		make_single_term_template()
		pe.references[-1].payment_term = DISCOUNT_TERM
		pe.save()

		# With a second order the whole payment would count towards the invoice.
		add_reference(pe, "Sales Order", make_order(1000).name, 100)
		self.assertRaisesRegex(frappe.ValidationError, "can only reference Sales Order", pe.save)

	def test_payment_moved_to_a_partial_invoice_and_back_stays_paid(self):
		so = make_order(items=[{"item_code": ITEM, "qty": 10, "rate": 100}])
		ai = submitted_advance_invoice(so, 50)
		pay(ai)

		# ERPNext moves the references of the payment without validating it.
		partial_final_invoice(so, 3).cancel()
		si = partial_final_invoice(so, 3)

		self.assertTrue(si.advances)
		self.assertEqual(frappe.db.get_value("Advance Invoice", ai.name, "status"), "Paid")

	def test_amended_payment_keeps_the_invoice_of_the_order(self):
		so = make_order(items=[{"item_code": ITEM, "qty": 10, "rate": 100}])
		ai = submitted_advance_invoice(so, 50)
		pe = pay(ai)
		partial_final_invoice(so, 3)
		pe.reload()
		pe.cancel()

		amended = frappe.copy_doc(pe)
		amended.amended_from = pe.name
		amended.docstatus = 0
		amended.insert()

		self.assertEqual(
			{row.reference_doctype for row in amended.references}, {"Sales Order", "Sales Invoice"}
		)
		self.assertEqual(amended.advance_invoice, ai.name)

	def test_payment_for_several_orders_gets_no_link(self):
		so = make_order(1000)
		submitted_advance_invoice(so, 20)

		pe = get_payment_entry("Sales Order", so.name, party_amount=100)
		pe.reference_no = "_Test two orders"
		pe.reference_date = nowdate()
		add_reference(pe, "Sales Order", make_order(1000).name, 100)
		pe.insert()

		self.assertFalse(pe.advance_invoice)

	def test_invoice_with_return_cannot_be_linked(self):
		so = make_order(1000)
		returned = submitted_advance_invoice(so, 20)
		make_advance_return(returned.name).insert().submit()

		pe = make_payment_entry(submitted_advance_invoice(so, 20).name)
		pe.advance_invoice = returned.name
		pe.reference_date = nowdate()
		with self.assertRaises(frappe.ValidationError):
			pe.insert()

	def test_link_can_be_cleared_on_a_saved_payment(self):
		pe = make_payment_entry(submitted_advance_invoice(make_order(1000)).name)
		pe.reference_date = nowdate()
		pe.insert()

		pe.advance_invoice = None
		pe.save()

		self.assertFalse(pe.advance_invoice)

	def test_link_offers_only_submitted_invoices_of_the_customer(self):
		link_filters = json.loads(frappe.get_meta("Payment Entry").get_field("advance_invoice").link_filters)

		self.assertIn(["Advance Invoice", "customer", "=", "eval:doc.party"], link_filters)
		self.assertIn(["Advance Invoice", "docstatus", "=", 1], link_filters)
		self.assertIn(["Advance Invoice", "is_return", "=", 0], link_filters)

	def test_paid_invoice_cannot_be_cancelled(self):
		ai = submitted_advance_invoice(make_order(1000))
		pay(ai, 100)

		with self.assertRaises(frappe.LinkExistsError):
			ai.cancel()

	def test_overdue_job_flags_past_due_invoices(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so)
		paid = submitted_advance_invoice(so, 10)
		pay(paid)
		for invoice in (ai, paid):
			invoice.db_set("due_date", add_days(nowdate(), -1))

		update_overdue_advance_invoices()

		self.assertEqual(frappe.db.get_value("Advance Invoice", ai.name, "status"), "Overdue")
		self.assertEqual(frappe.db.get_value("Advance Invoice", paid.name, "status"), "Paid")


def advance_invoiced(so) -> float:
	return flt(frappe.db.get_value("Sales Order", so.name, "advance_invoiced"))


class TestAdvanceInvoiceReturn(IntegrationTestCase):
	def test_cancellation_invoice_frees_its_amount_on_the_order(self):
		so = make_order(1000)
		paid = submitted_advance_invoice(so)
		pay(paid, 50)
		unpaid = submitted_advance_invoice(so, 20)
		self.assertAlmostEqual(
			advance_invoiced(so), flt(paid.grand_total) + flt(unpaid.grand_total), places=2
		)

		storno = make_advance_return(unpaid.name)
		storno.insert()
		storno.submit()
		unpaid.reload()

		self.assertEqual(storno.status, "Return")
		self.assertAlmostEqual(flt(storno.grand_total), -flt(unpaid.grand_total), places=2)
		self.assertEqual(unpaid.status, "Return Issued")
		self.assertEqual(flt(unpaid.outstanding_amount), 0)
		self.assertAlmostEqual(advance_invoiced(so), flt(paid.grand_total), places=2)
		# The message names the invoice numbers, not the hash names.
		with self.assertRaisesRegex(frappe.ValidationError, f"{unpaid.title}: {storno.title}"):
			make_advance_return(unpaid.name).insert()

		storno.cancel()
		unpaid.reload()
		self.assertEqual(unpaid.status, "Unpaid")
		self.assertEqual(flt(unpaid.outstanding_amount), flt(unpaid.grand_total))
		self.assertAlmostEqual(
			advance_invoiced(so), flt(paid.grand_total) + flt(unpaid.grand_total), places=2
		)

		info = get_dialog_data(so.name)
		self.assertAlmostEqual(info["invoiced"], flt(paid.grand_total) + flt(unpaid.grand_total), places=2)
		self.assertAlmostEqual(info["received"], 50, places=2)

	def test_cancelling_a_return_cannot_exceed_the_order(self):
		so = make_order(1000)
		first = submitted_advance_invoice(so, 50)
		storno = make_advance_return(first.name).insert()
		storno.submit()
		submitted_advance_invoice(so, 100)

		# Cancelling the return would count the first invoice again: 150 %.
		self.assertRaisesRegex(frappe.ValidationError, "cannot exceed", storno.cancel)

	def test_cancellation_invoice_takes_the_freight_of_a_shipping_rule_as_it_is(self):
		so = make_order(1000, shipping_rule=make_shipping_rule(50))
		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()
		ai.submit()
		freight = [tax for tax in ai.taxes if tax.charge_type == "Actual"]
		self.assertEqual([flt(tax.tax_amount) for tax in freight], [50])

		storno = make_advance_return(ai.name).insert()
		storno.submit()

		self.assertEqual(flt(storno.grand_total), -flt(ai.grand_total))

	def test_cancellation_invoice_must_cancel_in_full(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		storno = make_advance_return(ai.name)
		storno.items[0].rate = flt(storno.items[0].rate) / 2

		# A smaller credit would still count as cancelling the whole invoice.
		self.assertRaisesRegex(frappe.ValidationError, "in full", storno.insert)

	def test_cancellation_invoice_must_cancel_net_and_vat(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		storno = make_advance_return(ai.name)
		# The same gross (595) without VAT: another net amount.
		storno.items[0].rate = flt(ai.grand_total)
		storno.taxes[0].rate = 0

		with self.assertRaisesRegex(frappe.ValidationError, "in full"):
			storno.insert()
		self.assertEqual(flt(storno.grand_total), -flt(ai.grand_total))

	def test_cancellation_invoice_is_dated_today(self):
		so = make_order(1000)
		ai = make_advance_invoice(so.name, args={"mode": "percentage", "percentage": 50})
		ai.posting_date = add_days(nowdate(), -5)
		ai.insert()
		ai.submit()

		storno = make_advance_return(ai.name)

		self.assertEqual(getdate(storno.posting_date), getdate(nowdate()))

	def test_cancelled_invoice_leaves_the_amount_billed_in_advance(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 20)
		self.assertAlmostEqual(advance_invoiced(so), flt(ai.grand_total), places=2)

		ai.cancel()

		self.assertEqual(advance_invoiced(so), 0)


def make_user(email: str, *roles: str) -> str:
	frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": "Test",
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).insert()
	return email


class TestAdvanceInvoiceDialog(IntegrationTestCase):
	def test_dialog_data_needs_read_permission_on_the_order(self):
		so = make_order(1000)

		with self.set_user("Guest"), self.assertRaises(frappe.PermissionError):
			get_dialog_data(so.name)

		with self.set_user("Administrator"):
			self.assertEqual(get_dialog_data(so.name)["order_total"], 1190)

	def test_dialog_data_needs_read_permission_on_advance_invoices(self):
		so = make_order(1000)
		submitted_advance_invoice(so, 30)
		sales_user = make_user("advance-invoice-sales@example.com", "Sales User")
		accounts_user = make_user("advance-invoice-accounts@example.com", "Sales User", "Accounts User")

		# The sums are figures of Advance Invoices.
		self.assertTrue(frappe.has_permission("Sales Order", "read", user=sales_user))
		self.assertFalse(frappe.has_permission("Advance Invoice", "read", user=sales_user))
		with self.set_user(sales_user), self.assertRaises(frappe.PermissionError):
			get_dialog_data(so.name)

		with self.set_user(accounts_user):
			self.assertEqual(flt(get_dialog_data(so.name)["invoiced"]), 357)

	def test_creation_checks_permission_before_telling_about_the_order(self):
		so = make_order(1000, discount_amount=100, apply_discount_on="Grand Total")

		with self.set_user("Guest"), self.assertRaises(frappe.PermissionError):
			make_advance_invoice(so.name, args={"mode": "items"})


class TestAdvanceInvoiceClose(IntegrationTestCase):
	def test_closed_invoice_is_not_offered_until_reopened(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 20)

		set_closed(ai.name, 1)
		ai.reload()
		self.assertEqual(ai.status, "Closed")
		self.assertFalse(get_open_advance_invoices([so.name], CUSTOMER))

		set_closed(ai.name, 0)
		ai.reload()
		self.assertEqual(ai.status, "Unpaid")
		self.assertEqual(
			[invoice.name for invoice in get_open_advance_invoices([so.name], CUSTOMER)], [ai.name]
		)

	def test_closed_invoice_paid_in_full_is_paid(self):
		ai = submitted_advance_invoice(make_order(1000), 20)
		set_closed(ai.name, 1)

		pay(ai)

		self.assertEqual(ai.status, "Paid")

	def test_closing_needs_write_permission(self):
		ai = submitted_advance_invoice(make_order(1000), 20)

		with self.set_user("Guest"), self.assertRaises(frappe.PermissionError):
			set_closed(ai.name, 1)


class TestSalesOrderListColumn(IntegrationTestCase):
	def test_list_script_learns_the_setting_at_boot(self):
		def show_bar(value):
			settings = frappe.get_single("Advance Invoice Settings")
			settings.show_advance_in_sales_order_list = value
			settings.save()

		original = frappe.db.get_single_value("Advance Invoice Settings", "show_advance_in_sales_order_list")
		self.addCleanup(show_bar, original)
		self.assertIn(
			"erpnext_anzahlungsrechnung.advance_invoice.sales_order.extend_bootinfo",
			frappe.get_hooks("extend_bootinfo"),
		)

		for value in (1, 0):
			show_bar(value)
			bootinfo = frappe._dict()
			extend_bootinfo(bootinfo)
			self.assertEqual(bootinfo.show_advance_in_sales_order_list, value)

	def test_desk_boots_while_the_settings_doctype_is_missing(self):
		# A migration from the old solution stops before the DocType exists: no Singles rows,
		# and loading the document fails as it does for a DocType that is not there.
		frappe.db.savepoint("no_doctype")
		self.addCleanup(frappe.clear_document_cache, "Advance Invoice Settings", "Advance Invoice Settings")
		self.addCleanup(frappe.db.rollback, save_point="no_doctype")
		frappe.db.delete("Singles", {"doctype": "Advance Invoice Settings"})
		bootinfo = frappe._dict()

		with patch("frappe.get_cached_doc", side_effect=ImportError("Module import failed")):
			extend_bootinfo(bootinfo)

		self.assertEqual(bootinfo.show_advance_in_sales_order_list, 0)

	def test_advance_invoiced_stays_out_of_the_list_view(self):
		# The bar is drawn in the column "% Amount Billed"; migrate removes the old column.
		original = frappe.db.get_single_value("Advance Invoice Settings", "show_advance_in_sales_order_list")
		self.addCleanup(
			frappe.db.set_single_value,
			"Advance Invoice Settings",
			"show_advance_in_sales_order_list",
			original,
		)
		frappe.db.set_single_value("Advance Invoice Settings", "show_advance_in_sales_order_list", 1)
		frappe.db.set_value("Custom Field", "Sales Order-advance_invoiced", "in_list_view", 1)

		make_custom_fields()

		self.assertEqual(frappe.get_meta("Sales Order").get_field("advance_invoiced").in_list_view, 0)

	def test_form_learns_whether_to_hide_the_payment_buttons_of_erpnext(self):
		def hide_buttons(value):
			settings = frappe.get_single("Advance Invoice Settings")
			settings.hide_sales_order_payment_buttons = value
			settings.save()

		def hidden():
			# Sales users may not read the settings; the form gets the value with the order.
			so.run_method("onload")
			return so.get_onload().hide_sales_order_payment_buttons

		original = frappe.db.get_single_value("Advance Invoice Settings", "hide_sales_order_payment_buttons")
		self.addCleanup(hide_buttons, original)
		so = make_order()

		# Hidden by default, also while the settings were never saved.
		frappe.db.savepoint("no_settings")
		frappe.db.delete("Singles", {"doctype": "Advance Invoice Settings"})
		frappe.clear_document_cache("Advance Invoice Settings", "Advance Invoice Settings")
		self.assertEqual(hidden(), 1)
		frappe.db.rollback(save_point="no_settings")
		frappe.clear_document_cache("Advance Invoice Settings", "Advance Invoice Settings")

		for value in (0, 1):
			hide_buttons(value)
			self.assertEqual(hidden(), value)


class TestFinalInvoice(IntegrationTestCase):
	def test_final_invoice_deducts_paid_advances_only(self):
		so = make_order(1000)
		paid = submitted_advance_invoice(so, 50)
		pay(paid)
		unpaid = submitted_advance_invoice(so, 40)

		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()

		self.assertEqual(flt(si.net_total), 1000)  # the full order
		self.assertEqual([row.advance_invoice for row in si.advances], [paid.name])
		self.assertEqual([row.name for row in get_unpaid_advance_invoices(si)], [unpaid.name])

		si.submit()
		self.assertAlmostEqual(
			flt(si.outstanding_amount), flt(si.grand_total) - flt(paid.grand_total), places=2
		)
		# ERPNext moves the payment's reference to the invoice; still paid.
		paid.reload()
		self.assertEqual(paid.status, "Paid")

	def test_unpaid_warning_shows_on_the_draft_only(self):
		so = make_order(1000)
		submitted_advance_invoice(so, 40)
		si = make_sales_invoice(so.name)

		def warnings(action):
			frappe.clear_messages()
			action()
			return [m for m in frappe.get_message_log() if m.get("title") == "Unpaid Advance Invoice"]

		self.assertEqual(len(warnings(si.insert)), 1)
		self.assertEqual(len(warnings(si.submit)), 0)

	def test_redone_final_invoice_ignores_payments_without_an_advance_invoice(self):
		# Another customer: the payment stays unallocated, and the tests of this class share a transaction.
		so = make_order(1000, customer=OTHER_CUSTOMER)
		# A plain payment against the order, deducted on an invoice that is cancelled.
		pe = get_payment_entry("Sales Order", so.name, party_amount=100)
		pe.reference_no = "_Test plain payment"
		pe.reference_date = nowdate()
		pe.insert()
		pe.submit()
		first = make_sales_invoice(so.name)
		first.set_advances()
		first.insert()
		first.submit()
		first.cancel()

		redone = make_sales_invoice(so.name)
		frappe.clear_messages()
		redone.insert()

		self.assertFalse([m for m in frappe.get_message_log() if m.get("title") == "Payment not deducted"])

	def test_redone_final_invoice_warns_about_the_payment_of_the_cancelled_one(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		pe = pay(ai)

		def make_final_invoice():
			si = make_sales_invoice(so.name)
			si.set_advances()
			return si

		def warnings(action):
			frappe.clear_messages()
			action()
			return [
				line
				for m in frappe.get_message_log()
				if m.get("title") == "Payment not deducted"
				for line in m["message"]
			]

		# The first final invoice of an order: nothing to warn about.
		first = make_final_invoice()
		self.assertEqual(warnings(first.insert), [])
		first.submit()
		first.cancel()

		# ERPNext leaves the payment unallocated; only allocated payments are deducted.
		redone = make_final_invoice()
		self.assertFalse(redone.advances)
		[message] = warnings(redone.insert)
		self.assertIn(pe.name, message)
		self.assertIn(ai.title, message)
		self.assertIn(first.name, message)

		# With the payment on the invoice there is nothing left to warn about.
		deducting = make_sales_invoice(so.name)
		deducting.only_include_allocated_payments = 0
		deducting.set_advances()
		self.assertEqual([row.reference_name for row in deducting.advances], [pe.name])
		self.assertEqual(warnings(deducting.insert), [])

		self.assertEqual(warnings(redone.submit), [])

	def test_deducted_advance_states_the_rate_of_the_item_tax_template(self):
		# The tax rows have rate 0; the accounts hold no or another rate.
		vat_a, vat_b = make_vat_accounts()
		so = make_vat_order(vat_a, vat_b, {vat_a: 19, vat_b: 0}, {vat_a: 0, vat_b: 7})
		ai = submitted_advance_invoice(so, 50)
		pay(ai)

		self.assertEqual(deducted_rates(so.name), {vat_a: 19, vat_b: 7})

	def test_deducted_advance_without_item_tax_template_states_the_rate_of_the_row(self):
		vat_a, _vat_b = make_vat_accounts()
		taxes = ({**VAT_19, "account_head": vat_a},)
		ai = submitted_advance_invoice(make_order(1000, taxes=taxes), 50)
		pay(ai)

		self.assertEqual(deducted_rates(ai.sales_order), {vat_a: 19})

	def test_deducted_advance_with_two_rates_on_one_account_keeps_the_fallback(self):
		_vat_a, vat_b = make_vat_accounts()
		so = make_vat_order(vat_b, vat_b, {vat_b: 19}, {vat_b: 7})
		pay(submitted_advance_invoice(so, 50))

		# The tax rate of the account.
		self.assertEqual(deducted_rates(so.name), {vat_b: 5})

	def test_not_applicable_rates_are_ignored(self):
		vat_a, vat_b = make_vat_accounts()
		so = make_vat_order(vat_a, vat_b, {vat_a: 19, vat_b: 0}, {vat_a: 0, vat_b: 7})
		ai = submitted_advance_invoice(so, 50)
		pay(ai)
		first, second = (row.name for row in ai.items)
		frappe.db.set_value(
			"Advance Invoice Item", first, "item_tax_rate", json.dumps({vat_a: 19, vat_b: "N/A"})
		)
		frappe.db.set_value(
			"Advance Invoice Item", second, "item_tax_rate", json.dumps({vat_a: "N/A", vat_b: "N/A"})
		)

		# Account A: 19 and "not applicable" are one rate. Account B: no rate, the tax rate of the account.
		self.assertEqual(deducted_rates(so.name), {vat_a: 19, vat_b: 5})

	def test_status_stays_paid_after_final_invoice_is_cancelled(self):
		# Regression: the paid amount was read from the payment's references,
		# which ERPNext removes when the final invoice is cancelled.
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		pay(ai)
		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()
		si.submit()

		si.cancel()

		self.assertEqual(frappe.db.get_value("Advance Invoice", ai.name, "status"), "Paid")
		ai.update_outstanding_amount()
		self.assertEqual(ai.status, "Paid")
		self.assertEqual(flt(ai.outstanding_amount), 0)

	def test_status_stays_paid_after_final_invoice_is_unreconciled(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		pe = pay(ai)
		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()
		si.submit()

		unreconcile = frappe.get_doc(
			{
				"doctype": "Unreconcile Payment",
				"company": COMPANY,
				"voucher_type": "Payment Entry",
				"voucher_no": pe.name,
			}
		)
		unreconcile.add_references()
		unreconcile.allocations = [row for row in unreconcile.allocations if row.reference_name == si.name]
		unreconcile.insert()
		unreconcile.submit()

		self.assertEqual(frappe.db.get_value("Advance Invoice", ai.name, "status"), "Paid")
		ai.update_outstanding_amount()
		self.assertEqual(ai.status, "Paid")
		self.assertEqual(flt(ai.outstanding_amount), 0)

	def test_unpaid_advance_invoices_are_closed_while_the_order_is_fully_billed(self):
		so = make_order(1000)
		paid = submitted_advance_invoice(so, 30)
		pay(paid)
		partly_paid = submitted_advance_invoice(so, 30)
		pay(partly_paid, 100)
		unpaid = submitted_advance_invoice(so, 30)
		invoices = (paid, partly_paid, unpaid)

		def statuses():
			return [frappe.db.get_value("Advance Invoice", ai.name, "status") for ai in invoices]

		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()
		si.submit()

		self.assertEqual(statuses(), ["Paid", "Closed", "Closed"])
		self.assertFalse(get_unpaid_advance_invoices(si))

		si.cancel()

		self.assertEqual(statuses(), ["Paid", "Partly Paid", "Unpaid"])

	def test_invoice_deducted_on_a_final_invoice_gets_no_cancellation(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		pay(ai)
		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()
		si.submit()

		# The final invoice names this Advance Invoice and its VAT.
		with self.assertRaisesRegex(frappe.ValidationError, si.name):
			make_advance_return(ai.name).insert()

	def test_cancellation_invoice_stays_once_a_final_invoice_deducts_the_payment(self):
		# Another customer: the payment ends unallocated, and the tests of this class share a transaction.
		so = make_order(1000, customer=OTHER_CUSTOMER)
		ai = submitted_advance_invoice(so, 50)
		pay(ai)
		storno = make_advance_return(ai.name).insert()
		storno.submit()
		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()
		si.submit()

		# Cancelling it would turn the plain payment on that invoice back into one of ai.
		with self.assertRaisesRegex(frappe.ValidationError, f"{si.name}.*{ai.title}"):
			storno.cancel()

		si.cancel()
		storno.reload()
		storno.cancel()
		self.assertEqual(frappe.db.get_value("Advance Invoice", ai.name, "status"), "Paid")

	def test_paid_invoice_with_cancellation_is_deducted_as_plain_payment(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		pe = pay(ai, 100)

		make_advance_return(ai.name).insert().submit()
		ai.reload()

		self.assertEqual(ai.status, "Return Issued")
		self.assertEqual(flt(ai.outstanding_amount), 0)
		self.assertEqual(advance_invoiced(so), 0)
		self.assertEqual(frappe.db.get_value("Payment Entry", pe.name, "advance_invoice"), ai.name)

		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()

		self.assertEqual(
			[(row.reference_name, row.advance_invoice) for row in si.advances], [(pe.name, None)]
		)
		[payment] = get_advance_payments(si)
		self.assertEqual((payment.amount, payment.title, payment.taxes), (100, None, []))
