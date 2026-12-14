"""The standard print format renders an Advance Invoice whose rows add up."""

import frappe
from frappe.tests import IntegrationTestCase

from erpnext_anzahlungsrechnung.advance_invoice.print_format import (
	PRINT_FORMAT_NAME,
	set_default_print_format,
)
from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	make_advance_invoice,
	make_advance_return,
)
from erpnext_anzahlungsrechnung.tests.test_advance_invoice import (
	ITEM,
	ITEM_2,
	VAT_19,
	make_item_tax_template,
	make_order,
	submitted_advance_invoice,
)


def render(doc) -> str:
	return frappe.get_print("Advance Invoice", doc.name, print_format=PRINT_FORMAT_NAME, no_letterhead=1)


class TestAdvanceInvoicePrint(IntegrationTestCase):
	def test_format_is_the_default(self):
		set_default_print_format()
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

		html = " ".join(render(submitted_advance_invoice(so, 50)).split())

		self.assertIn(f"VAT 19 % (on {frappe.utils.fmt_money(300, currency='EUR')})", html)
		self.assertIn(f"VAT 7 % (on {frappe.utils.fmt_money(200, currency='EUR')})", html)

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

	def test_storno_refers_to_the_cancelled_invoice(self):
		ai = submitted_advance_invoice(make_order(1000), 30)
		storno = make_advance_return(ai.name)
		storno.insert()
		storno.submit()

		html = render(storno)

		self.assertIn(storno.title, html)
		self.assertIn(ai.title, html)
		self.assertIn(storno.get_formatted("grand_total"), html)
