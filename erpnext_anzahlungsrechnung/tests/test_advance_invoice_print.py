"""The standard print format renders an Advance Invoice whose rows add up."""

import json
import re

import frappe
from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests import IntegrationTestCase
from frappe.translate import print_language
from frappe.utils import add_days, nowdate

from erpnext_anzahlungsrechnung.advance_invoice.print_format import (
	PRINT_FORMAT_NAME,
	SALES_INVOICE_PRINT_FORMAT_NAME,
	get_tax_base,
)
from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	make_advance_invoice,
	make_advance_return,
)
from erpnext_anzahlungsrechnung.install import make_property_setters
from erpnext_anzahlungsrechnung.tests.test_advance_invoice import (
	ITEM,
	ITEM_2,
	VAT_19,
	make_item_tax_template,
	make_order,
	pay,
	submitted_advance_invoice,
)


def render(doc) -> str:
	return frappe.get_print("Advance Invoice", doc.name, print_format=PRINT_FORMAT_NAME, no_letterhead=1)


def printed_text(doc) -> str:
	return " ".join(re.sub(r"<[^>]+>", " ", render(doc)).split())


class TestAdvanceInvoicePrint(IntegrationTestCase):
	def test_format_is_the_default(self):
		frappe.delete_doc("Property Setter", "Advance Invoice-main-default_print_format")
		make_property_setters()
		self.assertEqual(frappe.get_meta("Advance Invoice").default_print_format, PRINT_FORMAT_NAME)

	def test_invoice_shows_number_order_and_totals(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 30)

		html = render(ai)

		self.assertIn(ai.title, html)
		self.assertIn(so.name, html)
		for fieldname in ("net_total", "grand_total", "due_date"):
			self.assertIn(ai.get_formatted(fieldname), html)
		self.assertIn(ai.taxes[0].get_formatted("tax_amount"), html)

	def test_discount_on_grand_total_prints_the_tax_after_discount(self):
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
		ai.apply_discount_on = "Grand Total"
		ai.discount_amount = 119
		ai.insert()
		ai.submit()
		tax = ai.taxes[0]
		self.assertEqual((tax.tax_amount, tax.tax_amount_after_discount_amount), (190, 171))

		html = render(ai)

		# 1000 - 100 = 900, plus 171 VAT = 1071
		for amount in (1000, -100, 900, 171, 1071):
			self.assertIn(frappe.utils.fmt_money(amount, currency="EUR"), html)
		self.assertNotIn(frappe.utils.fmt_money(190, currency="EUR"), html)

	def test_discount_on_grand_total_prints_the_net_amount_each_tax_is_charged_on(self):
		# ERPNext leaves `net_amount` of the tax rows at 0 with a discount on the grand total.
		seven_percent = {
			**VAT_19,
			"account_head": "Umsatzsteuer 7 % - _TC2",
			"description": "VAT 7 %",
			"rate": 0,
		}
		ai = make_advance_invoice(
			make_order(1000, taxes=(VAT_19, seven_percent)).name, args={"mode": "items"}
		)
		ai.apply_discount_on = "Grand Total"
		ai.discount_amount = 119
		ai.insert()
		ai.submit()

		html = " ".join(render(ai).split())

		self.assertIn(f"(on {frappe.utils.fmt_money(900, currency='EUR')})", html)
		self.assertNotIn(f"(on {frappe.utils.fmt_money(0, currency='EUR')})", html)

	def test_mixed_rates_print_the_net_amount_of_each_rate(self):
		# ERPNext's own `net_amount` of a tax row counts every line, whatever its rate.
		seven_percent = {
			**VAT_19,
			"account_head": "Umsatzsteuer 7 % - _TC2",
			"description": "VAT 7 %",
			"rate": 0,
		}
		so = make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 600},
				{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": make_item_tax_template()},
			],
			taxes=(VAT_19, seven_percent),
		)

		ai = submitted_advance_invoice(so, 50)
		html = " ".join(render(ai).split())

		self.assertIn(f"VAT 19 % (on {frappe.utils.fmt_money(300, currency='EUR')})", html)
		self.assertIn(f"VAT 7 % (on {frappe.utils.fmt_money(200, currency='EUR')})", html)
		# A line without an entry for the account is taxed at the rate of the row, as ERPNext does.
		ai.items[0].item_tax_rate = json.dumps({"Umsatzsteuer 7 % - _TC2": 0})
		self.assertEqual(get_tax_base(ai, ai.taxes[0]), 300)

	def test_tax_exemption_reason_is_printed_when_set_and_kept_by_the_cancellation_invoice(self):
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
		ai.insert()
		self.assertNotIn("Reverse charge", printed_text(ai))

		ai.tax_exemption_reason = "Reverse charge"
		ai.save()
		ai.submit()

		self.assertIn("Reverse charge", printed_text(ai))
		self.assertEqual(make_advance_return(ai.name).tax_exemption_reason, "Reverse charge")

	def test_prices_including_tax_are_printed_net(self):
		so = make_order(1190, taxes=({**VAT_19, "included_in_print_rate": 1},))
		ai = make_advance_invoice(so.name, args={"mode": "items"})
		ai.insert()
		ai.submit()
		self.assertEqual((ai.net_total, ai.grand_total), (1000, 1190))

		html = render(ai)

		self.assertIn(ai.items[0].get_formatted("net_amount"), html)
		self.assertEqual(html.count(frappe.utils.fmt_money(1190, currency="EUR")), 1)  # only the grand total

	def test_draft_is_marked_and_shows_no_number(self):
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "percentage", "percentage": 30})
		ai.insert()

		html = render(ai)

		self.assertIn("(Draft)", html)
		self.assertNotIn(f"invoice number {ai.title}", html)

	def test_expected_delivery_or_service_is_one_line_by_what_is_known(self):
		def draft(**dates):
			ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
			ai.update({"delivery_date": None, "from_date": None, "to_date": None, **dates})
			ai.insert()
			return ai

		ai = draft(delivery_date="2027-01-15", from_date="2027-02-01", to_date="2027-02-28")
		from_date, to_date = ai.get_formatted("from_date"), ai.get_formatted("to_date")
		text = printed_text(ai)
		self.assertIn(f"Expected Service Period: {from_date} \u2013 {to_date}", text)
		self.assertNotIn("Expected Delivery or Service Date", text)

		text = printed_text(draft(from_date="2027-02-01"))
		self.assertIn(f"Expected Service Period: from {from_date} onwards", text)

		text = printed_text(draft(to_date="2027-02-28"))
		self.assertIn(f"Expected Service Period: until {to_date}", text)

		ai = draft(delivery_date="2027-01-15")
		text = printed_text(ai)
		self.assertIn(f"Expected Delivery or Service Date: {ai.get_formatted('delivery_date')}", text)
		self.assertNotIn("Service Period", text)

		text = printed_text(draft())
		self.assertIn("Delivery or Service Date: not yet agreed", text)
		self.assertNotIn("Expected", text)

	def test_expected_delivery_or_service_is_printed_in_the_language_of_the_print(self):
		translation = frappe.get_doc(
			{
				"doctype": "Translation",
				"language": "de",
				"source_text": "not yet agreed",
				"translated_text": "noch offen (Test)",
			}
		).insert()
		self.addCleanup(translation.delete)
		ai = make_advance_invoice(make_order(1000).name, args={"mode": "items"})
		ai.update({"delivery_date": None, "from_date": None, "to_date": None})
		ai.insert()

		with print_language("de"):
			text = printed_text(ai)

		self.assertIn("noch offen (Test)", text)
		self.assertNotIn("not yet agreed", text)

	def test_the_print_does_not_read_the_date_from_the_order(self):
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 30)
		so.db_set("delivery_date", add_days(so.delivery_date, 30))

		text = printed_text(ai)

		self.assertIn(f"Expected Delivery or Service Date: {ai.get_formatted('delivery_date')}", text)
		self.assertNotIn(frappe.utils.formatdate(so.delivery_date), text)

	def test_cancellation_invoice_prints_no_expected_delivery_or_service(self):
		so = make_order(1000)
		so.db_set({"from_date": "2027-02-01", "to_date": "2027-02-28"})
		storno = make_advance_return(submitted_advance_invoice(so, 30).name)
		storno.insert()
		storno.submit()

		text = printed_text(storno)

		self.assertNotIn("Service Period", text)
		self.assertNotIn("Delivery or Service Date", text)

	def test_storno_refers_to_the_cancelled_invoice(self):
		ai = submitted_advance_invoice(make_order(1000), 30)
		storno = make_advance_return(ai.name)
		storno.insert()
		storno.submit()

		html = render(storno)

		self.assertIn(storno.title, html)
		self.assertIn(ai.title, html)
		self.assertIn(storno.get_formatted("grand_total"), html)


def money(amount) -> str:
	return frappe.utils.fmt_money(amount, currency="EUR")


def render_sales_invoice(doc) -> str:
	"""The text of the print, without markup."""
	html = frappe.get_print(
		"Sales Invoice", doc.name, print_format=SALES_INVOICE_PRINT_FORMAT_NAME, no_letterhead=1
	)
	text_only = re.sub(r"<[^>]+>", " ", html)
	return " ".join(text_only.split())


def pay_order(so, amount):
	"""A payment against the order that belongs to no Advance Invoice."""
	pe = get_payment_entry("Sales Order", so.name, party_amount=amount)
	pe.reference_no = "_Test plain payment"
	pe.reference_date = nowdate()
	pe.insert()
	pe.submit()
	return pe


def final_invoice(so):
	si = make_sales_invoice(so.name)
	si.set_advances()
	si.insert()
	si.submit()
	return si


class TestFinalInvoicePrint(IntegrationTestCase):
	def test_final_invoice_states_the_vat_in_each_deducted_advance(self):
		seven_percent = {
			**VAT_19,
			"account_head": "Umsatzsteuer 7 % - _TC2",
			"description": "VAT 7 %",
			"rate": 0,
		}
		so = make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 600},
				{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": make_item_tax_template()},
			],
			taxes=(VAT_19, seven_percent),
		)
		paid = submitted_advance_invoice(so, 30)  # 180 + 34.20 and 120 + 8.40
		pay(paid)
		partly_paid = submitted_advance_invoice(so, 20)  # 228.40, of which 100 arrive
		pay(partly_paid, 100)
		unpaid = submitted_advance_invoice(so, 10)
		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()
		si.submit()
		self.assertEqual((si.grand_total, si.total_advance), (1142, 442.6))

		html = render_sales_invoice(si)
		received_on = frappe.utils.formatdate(nowdate())

		self.assertIn(f"Advance payment for {paid.title} dated {received_on}", html)
		self.assertIn(f"(incl. VAT 19 % {money(34.2)}, 7 % {money(8.4)})", html)
		self.assertIn(money(-342.6), html)
		# Only what was received of the second one, with the VAT contained in it.
		self.assertIn(f"Advance payment for {partly_paid.title} dated {received_on}", html)
		self.assertIn(f"(incl. VAT 19 % {money(9.98)}, 7 % {money(2.45)})", html)
		self.assertIn(money(-100), html)
		self.assertNotIn(unpaid.title, html)
		self.assertIn(f"Amount Due {money(699.4)}", html)

	def test_invoice_without_advances_has_no_deduction(self):
		si = make_sales_invoice(make_order(1000).name)
		si.insert()
		si.submit()

		html = render_sales_invoice(si)

		self.assertIn(si.name, html)
		self.assertIn(money(1190), html)
		self.assertNotIn("incl. VAT", html)
		self.assertNotIn("Amount Due", html)

	def test_payment_without_advance_invoice_is_deducted_without_vat(self):
		so = make_order(1000)
		pay(submitted_advance_invoice(so, 30))
		payment = pay_order(so, 100)
		self.assertFalse(payment.advance_invoice)

		html = render_sales_invoice(final_invoice(so))

		self.assertIn(f"(incl. VAT 19 % {money(57)}) {money(-357)}", html)
		self.assertIn(f"Advance payment dated {frappe.utils.formatdate(nowdate())} {money(-100)}", html)
		self.assertIn(f"Amount Due {money(733)}", html)

	def test_later_payment_does_not_change_the_print(self):
		so = make_order(1000)
		pay(submitted_advance_invoice(so, 30))
		si = final_invoice(so)
		before = render_sales_invoice(si)
		self.assertIn(f"Amount Due {money(833)}", before)

		pe = get_payment_entry("Sales Invoice", si.name)
		pe.reference_no = "_Test final payment"
		pe.reference_date = nowdate()
		pe.insert()
		pe.submit()
		si.reload()
		self.assertEqual(si.outstanding_amount, 0)

		self.assertEqual(render_sales_invoice(si), before)

	def test_advances_in_another_currency_are_not_mixed_into_the_totals(self):
		# USD invoice, EUR receivable account: ERPNext keeps the advance in EUR.
		so = make_order(1000, currency="USD", conversion_rate=0.9)
		pay_order(so, 500)
		si = final_invoice(so)
		self.assertEqual((si.currency, si.party_account_currency, si.total_advance), ("USD", "EUR", 500))

		html = render_sales_invoice(si)

		self.assertNotIn("Amount Due", html)
		self.assertIn(f"Total Advance {money(500)}", html)
		self.assertIn(f"Outstanding Amount {si.get_formatted('outstanding_amount')}", html)
