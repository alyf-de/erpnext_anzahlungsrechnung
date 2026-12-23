"""E-invoice XML of the Advance Invoice and the note on the final invoice.

Runs against eu_einvoice's real generator and validator. Skipped as a whole on
sites without eu_einvoice.
"""

import unittest
from unittest.mock import patch

import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, flt, formatdate, getdate
from lxml import etree

from erpnext_anzahlungsrechnung.advance_invoice.einvoice import add_advance_payments_note, has_einvoice
from erpnext_anzahlungsrechnung.advance_invoice.sales_invoice import get_advance_payments
from erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice import (
	make_advance_invoice,
	make_advance_return,
	make_payment_entry,
)
from erpnext_anzahlungsrechnung.tests.test_advance_invoice import (
	COMPANY,
	ITEM,
	ITEM_2,
	VAT_19,
	make_item_tax_template,
	make_order,
	pay,
)
from erpnext_anzahlungsrechnung.tests.test_advance_invoice_print import money, pay_order, render_sales_invoice

if has_einvoice():
	from drafthorse.models.document import Document, IncludedNote
	from eu_einvoice.european_e_invoice.einvoice import get_einvoice, validate_einvoice

CUSTOMER = "_Test Advance Invoice E-Invoice Customer"
CONTACT = "_Test Advance Invoice Seller Contact"
HOOKS = "erpnext_anzahlungsrechnung.tests.test_advance_invoice_einvoice"
NAMESPACES = {
	"rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
	"ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
	"udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
}
PREPAYMENT_TYPE_CODE_WARNING = "[BR-DE-17]"
DELIVERY_DATE = (
	"//ram:ApplicableHeaderTradeDelivery/ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime"
)
PERIOD = "//ram:ApplicableHeaderTradeSettlement/ram:BillingSpecifiedPeriod"


def before_einvoice_generation(doc, method=None):
	doc.buyer_reference = "FROM-BEFORE-HOOK"


def after_einvoice_generation(doc, method=None, einvoice=None):
	note = IncludedNote()
	note.content = f"After hook for {doc.title}"
	einvoice.header.notes.add(note)


def xml_values(xml: bytes, path: str) -> list[str]:
	return [element.text for element in etree.fromstring(xml).xpath(path, namespaces=NAMESPACES)]


def xml_value(xml: bytes, path: str) -> str | None:
	values = xml_values(xml, path)
	return values[0] if values else None


def xml_date(xml: bytes, path: str):
	value = xml_value(xml, f"{path}/udt:DateTimeString")
	return value and getdate(value)


def ensure_einvoice_masters():
	"""A customer and a seller contact complete enough for XRECHNUNG."""
	if not frappe.db.exists("Customer", CUSTOMER):
		frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": CUSTOMER,
				"customer_group": "_Test Customer Group",
				"territory": "_Test Territory",
				"tax_id": "DE987654321",
				"buyer_reference": "04011000-12345-03",
				"einvoice_profile": "XRECHNUNG",
			}
		).insert()
		frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": CUSTOMER,
				"address_line1": "Kundenweg 2",
				"pincode": "20095",
				"city": "Hamburg",
				"country": "Germany",
				"email_id": "invoices@example.com",
				"is_primary_address": 1,
				"links": [{"link_doctype": "Customer", "link_name": CUSTOMER}],
			}
		).insert()

	if not frappe.db.exists("Contact", {"first_name": CONTACT}):
		frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": CONTACT,
				"email_ids": [{"email_id": "seller@example.com", "is_primary": 1}],
				"phone_nos": [{"phone": "+49 30 1234567", "is_primary_phone": 1}],
			}
		).insert()

	return frappe.db.get_value("Contact", {"first_name": CONTACT})


@unittest.skipUnless(has_einvoice(), "eu_einvoice is not installed or too old")
class TestAdvanceInvoiceEInvoice(IntegrationTestCase):
	def setUp(self):
		company = frappe.db.get_value("Company", COMPANY, ["tax_id", "email"], as_dict=True)
		self.addCleanup(frappe.db.set_value, "Company", COMPANY, company)
		frappe.db.set_value("Company", COMPANY, {"tax_id": "DE123456789", "email": "billing@example.com"})

		pinned = {
			"validate_sales_invoice_on_save": 1,
			"validate_sales_invoice_on_submit": 1,
			"error_action_on_save": "",
			"error_action_on_submit": "",
			"auto_attach_xml": 0,
			"attach_field_for_xml_file": None,
		}
		settings = frappe.get_single("E Invoice Settings")
		original = {field: settings.get(field) for field in pinned}
		self.addCleanup(frappe.db.set_single_value, "E Invoice Settings", original)
		frappe.db.set_single_value("E Invoice Settings", pinned)

	def make_order(self, **kwargs):
		contact = ensure_einvoice_masters()
		so = make_order(1000, customer=CUSTOMER, **kwargs)
		so.db_set("company_contact_person", contact)
		return so

	def make_advance_invoice(self, so, mode="percentage", percentage=30):
		ai = make_advance_invoice(so.name, args={"mode": mode, "percentage": percentage})
		ai.insert()
		ai.submit()
		return ai

	def make_final_invoice(self, so):
		"""Unsaved final invoice with ERPNext's advances; our validate hook has not
		mirrored the Advance Invoice onto the rows yet."""
		si = make_sales_invoice(so.name)
		si.set_advances()
		self.assertFalse(any(row.advance_invoice for row in si.advances))
		return si

	def assert_valid(self, doc, profile):
		doc.einvoice_profile = profile
		validate_einvoice(doc)
		self.assertTrue(doc.einvoice_is_correct, doc.validation_errors)
		return doc._einvoice_xml_bytes

	def test_xml_validates_for_each_profile_and_mode(self):
		for mode in ("items", "percentage"):
			# One order each: together they would bill more than the order.
			so = self.make_order()
			ai = self.make_advance_invoice(so, mode)
			[schedule_row] = ai.payment_schedule
			for profile in ("BASIC", "EN 16931", "EXTENDED", "XRECHNUNG"):
				with self.subTest(mode=mode, profile=profile):
					xml = self.assert_valid(ai, profile)

					self.assertEqual(xml_value(xml, "//rsm:ExchangedDocument/ram:TypeCode"), "386")
					self.assertEqual(xml_value(xml, "//rsm:ExchangedDocument/ram:ID"), ai.title)
					# The BASIC schema has no seller order reference.
					self.assertEqual(
						xml_value(xml, "//ram:SellerOrderReferencedDocument/ram:IssuerAssignedID"),
						None if profile == "BASIC" else so.name,
					)
					self.assertEqual(
						xml_date(xml, "//ram:SpecifiedTradePaymentTerms/ram:DueDateDateTime"),
						getdate(schedule_row.due_date),
					)
					summation = "//ram:SpecifiedTradeSettlementHeaderMonetarySummation"
					self.assertEqual(flt(xml_value(xml, f"{summation}/ram:LineTotalAmount")), ai.net_total)
					self.assertEqual(flt(xml_value(xml, f"{summation}/ram:GrandTotalAmount")), ai.grand_total)
					self.assertEqual(flt(xml_value(xml, f"{summation}/ram:TotalPrepaidAmount")), 0)
					self.assertEqual(flt(xml_value(xml, f"{summation}/ram:DuePayableAmount")), ai.grand_total)
					# XRechnung lists 386 as "should not", which is a warning only.
					self.assertEqual(
						PREPAYMENT_TYPE_CODE_WARNING in ai.validation_warnings, profile == "XRECHNUNG"
					)

	def test_totals_state_the_invoice_as_issued(self):
		# Payments and a Storno must not change the XML of an issued invoice.
		def assert_as_issued(doc):
			xml = self.assert_valid(doc, "XRECHNUNG")
			summation = "//ram:SpecifiedTradeSettlementHeaderMonetarySummation"
			self.assertEqual(flt(xml_value(xml, f"{summation}/ram:TotalPrepaidAmount")), 0)
			self.assertEqual(flt(xml_value(xml, f"{summation}/ram:DuePayableAmount")), flt(doc.grand_total))

		so = self.make_order()
		ai = self.make_advance_invoice(so)
		assert_as_issued(ai)
		pay(ai, 100)
		self.assertEqual(ai.status, "Partly Paid")
		assert_as_issued(ai)
		pay(ai)
		self.assertEqual(ai.status, "Paid")
		assert_as_issued(ai)

		returned = self.make_advance_invoice(so)
		storno = make_advance_return(returned.name)
		storno.insert()
		storno.submit()
		returned.reload()
		self.assertEqual(returned.status, "Return Issued")
		assert_as_issued(storno)
		assert_as_issued(returned)

	def test_xml_validated_on_submit_has_the_number(self):
		ai = self.make_advance_invoice(self.make_order())

		self.assertEqual(xml_value(ai._einvoice_xml_bytes, "//rsm:ExchangedDocument/ram:ID"), ai.title)

	def test_delivery_date_is_the_one_on_the_invoice_not_the_orders(self):
		so = self.make_order()
		ai = self.make_advance_invoice(so)

		delivery_date = getdate(so.delivery_date)
		xml = self.assert_valid(ai, "EN 16931")
		self.assertEqual(xml_date(xml, DELIVERY_DATE), delivery_date)
		self.assertNotEqual(delivery_date, getdate(ai.posting_date))

		so.db_set("delivery_date", add_days(delivery_date, 30))
		xml = self.assert_valid(ai, "EN 16931")
		self.assertEqual(xml_date(xml, DELIVERY_DATE), delivery_date)

	def test_without_a_delivery_date_the_xml_has_none(self):
		so = self.make_order()
		so.db_set("delivery_date", None)
		ai = self.make_advance_invoice(so)
		self.assertIsNone(ai.delivery_date)

		for profile in ("EN 16931", "EXTENDED", "XRECHNUNG"):
			with self.subTest(profile=profile):
				xml = self.assert_valid(ai, profile)
				self.assertIsNone(xml_date(xml, DELIVERY_DATE))
				self.assertIsNone(xml_value(xml, f"{PERIOD}/ram:StartDateTime"))
				self.assertIsNone(xml_value(xml, f"{PERIOD}/ram:EndDateTime"))

	def test_service_period_is_written_to_the_billing_period(self):
		for from_date, to_date in (
			("2027-02-01", "2027-02-28"),
			("2027-02-01", None),
			(None, "2027-02-28"),
		):
			so = self.make_order()
			so.db_set({"delivery_date": None, "from_date": from_date, "to_date": to_date})
			ai = self.make_advance_invoice(so)
			for profile in ("EN 16931", "EXTENDED", "XRECHNUNG"):
				with self.subTest(from_date=from_date, to_date=to_date, profile=profile):
					xml = self.assert_valid(ai, profile)

					start = xml_date(xml, f"{PERIOD}/ram:StartDateTime")
					end = xml_date(xml, f"{PERIOD}/ram:EndDateTime")
					self.assertEqual(start, from_date and getdate(from_date))
					self.assertEqual(end, to_date and getdate(to_date))
					self.assertIsNone(xml_date(xml, DELIVERY_DATE))

	def test_cancellation_is_a_credit_note_referencing_the_original_number(self):
		original = self.make_advance_invoice(self.make_order())
		storno = make_advance_return(original.name)
		storno.insert()
		storno.submit()

		for profile in ("EN 16931", "XRECHNUNG"):
			with self.subTest(profile=profile):
				xml = self.assert_valid(storno, profile)
				self.assertEqual(xml_value(xml, "//rsm:ExchangedDocument/ram:TypeCode"), "381")
				self.assertEqual(xml_value(xml, "//rsm:ExchangedDocument/ram:ID"), storno.title)
				self.assertEqual(
					xml_value(xml, "//ram:InvoiceReferencedDocument/ram:IssuerAssignedID"), original.title
				)

	def test_cancellation_states_the_dates_of_the_original(self):
		so = self.make_order()
		so.db_set({"from_date": "2027-02-01", "to_date": "2027-02-28"})
		original = self.make_advance_invoice(so)
		storno = make_advance_return(original.name)
		storno.insert()
		storno.submit()

		xml = self.assert_valid(storno, "EN 16931")

		self.assertEqual(xml_date(xml, DELIVERY_DATE), getdate(so.delivery_date))
		self.assertEqual(xml_date(xml, f"{PERIOD}/ram:StartDateTime"), getdate("2027-02-01"))
		self.assertEqual(xml_date(xml, f"{PERIOD}/ram:EndDateTime"), getdate("2027-02-28"))

	def test_generation_hooks_fire_for_advance_invoice(self):
		ai = self.make_advance_invoice(self.make_order())
		doc_events = {
			"Advance Invoice": {
				"before_einvoice_generation": [f"{HOOKS}.before_einvoice_generation"],
				"after_einvoice_generation": [f"{HOOKS}.after_einvoice_generation"],
			}
		}

		with patch("frappe.get_doc_hooks", return_value=doc_events):
			xml = get_einvoice(ai)

		self.assertEqual(xml_value(xml, "//ram:BuyerReference"), "FROM-BEFORE-HOOK")
		self.assertIn(f"After hook for {ai.title}", xml_values(xml, "//ram:IncludedNote/ram:Content"))

	def test_profile_comes_from_customer_and_attached_xml_has_the_number(self):
		frappe.db.set_single_value("E Invoice Settings", "auto_attach_xml", 1)

		ai = self.make_advance_invoice(self.make_order())

		self.assertEqual(ai.einvoice_profile, "XRECHNUNG")
		self.assertTrue(ai.einvoice_is_correct, ai.validation_errors)
		[file] = frappe.get_all(
			"File",
			filters=[
				["File", "attached_to_doctype", "=", "Advance Invoice"],
				["File", "attached_to_name", "=", ai.name],
			],
			pluck="name",
		)
		file = frappe.get_doc("File", file)
		xml = file.get_content(encodings=[])
		self.assertEqual(xml_value(xml, "//rsm:ExchangedDocument/ram:ID"), ai.title)
		# eu_einvoice names the file after the document name, a hash here.
		# ponytail: needs eu_einvoice to name it by the generator's invoice number.
		self.assertEqual(file.file_name, f"{ai.name}.xml")

	def test_hooks_do_nothing_without_eu_einvoice_generators(self):
		# eu_einvoice before 16.4.0 / 15.18.0 registers no generators and lacks the
		# functions the hooks call.
		frappe.db.set_single_value("E Invoice Settings", "auto_attach_xml", 1)
		get_hooks = frappe.get_hooks

		def get_hooks_without_eu_einvoice(hook=None, *args, **kwargs):
			hooks = get_hooks(hook, *args, **kwargs)
			if hook == "einvoice_generators":
				return {"Advance Invoice": hooks["Advance Invoice"]}
			return hooks

		with patch("frappe.get_hooks", side_effect=get_hooks_without_eu_einvoice):
			ai = self.make_advance_invoice(self.make_order())

		self.assertFalse(ai.einvoice_profile)
		self.assertFalse(ai.einvoice_is_correct)
		self.assertFalse(frappe.db.exists("File", {"attached_to_name": ai.name}))

	def test_final_invoice_lists_deducted_advances(self):
		so = self.make_order()
		paid = self.make_advance_invoice(so)
		payment = pay(paid)
		unpaid = self.make_advance_invoice(so)  # not deducted, not listed

		si = make_sales_invoice(so.name)
		si.set_advances()
		si.insert()

		xml = self.assert_valid(si, "XRECHNUNG")
		note = get_xml_note(xml)
		self.assertEqual(
			note_rows(note),
			[
				f"Advance payment for {paid.title} dated {formatdate(payment.posting_date)}: "
				f"{money(357)} (incl. VAT 19 % {money(57)})"
			],
		)
		self.assertNotIn(unpaid.title, note)
		summation = "//ram:SpecifiedTradeSettlementHeaderMonetarySummation"
		self.assertEqual(flt(xml_value(xml, f"{summation}/ram:TotalPrepaidAmount")), 357)
		self.assertEqual(flt(xml_value(xml, f"{summation}/ram:DuePayableAmount")), flt(si.outstanding_amount))

	def test_note_is_in_the_invoice_language(self):
		translation = frappe.get_doc(
			{
				"doctype": "Translation",
				"language": "de",
				"source_text": "Advance payments deducted in this invoice:",
				"translated_text": "Abgezogene Anzahlungen (Test):",
			}
		).insert()
		self.addCleanup(translation.delete)  # also drops the cached translations
		so = self.make_order()
		pay(self.make_advance_invoice(so))
		si = self.make_final_invoice(so)
		si.language = "de"
		si.insert()

		xml = self.assert_valid(si, "XRECHNUNG")

		notes = xml_values(xml, "//ram:IncludedNote/ram:Content")
		self.assertTrue(any(note.startswith("Abgezogene Anzahlungen (Test):") for note in notes), notes)

	def test_note_is_dated_with_the_payment_not_the_advance_invoice(self):
		so = self.make_order()
		ai = self.make_advance_invoice(so)
		pe = make_payment_entry(ai.name)
		pe.posting_date = pe.reference_date = add_days(ai.posting_date, -5)
		pe.insert()
		pe.submit()
		si = self.make_final_invoice(so)
		si.insert()

		note = get_xml_note(self.assert_valid(si, "XRECHNUNG"))

		self.assertIn(f"Advance payment for {ai.title} dated {formatdate(pe.posting_date)}:", note)
		self.assertNotIn(formatdate(ai.posting_date), note)

	def test_note_states_the_same_rows_as_the_print(self):
		so = self.make_order()
		ai = self.make_advance_invoice(so)
		linked = pay(ai)
		plain = pay_order(so, 100)
		si = self.make_final_invoice(so)
		si.insert()
		si.submit()

		note = get_xml_note(self.assert_valid(si, "XRECHNUNG"))
		printed = render_sales_invoice(si)

		with_invoice = f"Advance payment for {ai.title} dated {formatdate(linked.posting_date)}"
		vat = f"(incl. VAT 19 % {money(57)})"
		without_invoice = f"Advance payment dated {formatdate(plain.posting_date)}"
		self.assertIn(f"{with_invoice} {vat} {money(-357)}", printed)
		self.assertIn(f"{without_invoice} {money(-100)}", printed)
		# Both payments are dated today; their order is ERPNext's.
		self.assertCountEqual(
			note_rows(note),
			[f"{with_invoice}: {money(357)} {vat}", f"{without_invoice}: {money(100)}"],
		)

	def test_deducted_vat_leaves_freight_out(self):
		freight = {
			"charge_type": "Actual",
			"account_head": "Administrative Expenses - _TC2",
			"description": "Freight",
			"tax_amount": 100,
		}
		so = self.make_order(taxes=(VAT_19, freight))
		ai = self.make_advance_invoice(so, percentage=10)  # net 100, VAT 19, freight 10
		pay(ai)

		[payment] = get_advance_payments(self.make_final_invoice(so))

		self.assertEqual(payment.amount, 129)
		self.assertEqual(
			payment.taxes,
			[
				{
					"description": "VAT 19 %",
					"rate": 19,
					"account_head": VAT_19["account_head"],
					"tax_amount": 19,
					"net_amount": 100,
				}
			],
		)

	def test_deducted_vat_per_rate(self):
		template = make_item_tax_template()
		vat_7 = {**VAT_19, "account_head": "Umsatzsteuer 7 % - _TC2", "description": "VAT 7 %", "rate": 0}
		so = self.make_order(
			items=[
				{"item_code": ITEM, "qty": 1, "rate": 600},
				{"item_code": ITEM_2, "qty": 1, "rate": 400, "item_tax_template": template},
			],
			taxes=(VAT_19, vat_7),
		)
		ai = self.make_advance_invoice(so, percentage=50)  # 300 at 19 %, 200 at 7 %
		pay(ai)
		si = self.make_final_invoice(so)

		[payment] = get_advance_payments(si)

		self.assertEqual(payment.amount, 571)
		self.assertEqual(
			[(tax.description, tax.rate, tax.tax_amount) for tax in payment.taxes],
			[("VAT 19 %", 19, 57), ("VAT 7 %", 7, 14)],
		)
		self.assertIn(f"(incl. VAT 19 % {money(57)}, 7 % {money(14)})", get_note(si))

	def test_partly_deducted_advance_is_scaled(self):
		so = self.make_order()
		pay(self.make_advance_invoice(so))  # 357
		si = self.make_final_invoice(so)
		si.advances[0].allocated_amount = 100

		[payment] = get_advance_payments(si)

		self.assertEqual(payment.amount, 100)
		self.assertEqual([tax.tax_amount for tax in payment.taxes], [15.97])

	def test_two_advance_invoices_on_one_final_invoice(self):
		so = self.make_order()
		first = self.make_advance_invoice(so, percentage=30)
		second = self.make_advance_invoice(so, percentage=20)
		pay(first)
		pay(second)

		payments = get_advance_payments(self.make_final_invoice(so))

		# Both payments are dated today; their order is ERPNext's.
		self.assertCountEqual(
			[
				(payment.title, payment.amount, [tax.tax_amount for tax in payment.taxes])
				for payment in payments
			],
			[(first.title, 357, [57]), (second.title, 238, [38])],
		)


def get_xml_note(xml: bytes) -> str:
	[note] = [
		note
		for note in xml_values(xml, "//ram:IncludedNote/ram:Content")
		if note.startswith("Advance payments deducted in this invoice:")
	]
	return note


def note_rows(note: str) -> list[str]:
	"""The note's lines after its intro, one per payment."""
	return note.splitlines()[1:]


def get_note(si) -> str:
	"""The note our after_einvoice_generation hook adds, without generating the XML."""
	einvoice = Document()
	add_advance_payments_note(si, "after_einvoice_generation", einvoice)
	[note] = einvoice.header.notes.children
	return note.content._text
