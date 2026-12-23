"""The older Down Payment Invoice solution is gone: no ban on cancelling, no old
customizations, and install, uninstall and the cleanup patch leave a working site."""

from contextlib import nullcontext
from unittest.mock import patch

import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from erpnext_anzahlungsrechnung.install import after_install
from erpnext_anzahlungsrechnung.tests.test_advance_invoice import make_order, pay, submitted_advance_invoice

OLD_SALES_INVOICE_PRINT_FORMAT = "Rechnung (inkl. Anzahlungs- und Schlussrechnung)"

APP = "erpnext_anzahlungsrechnung"
CLEANUP_PATCH = "erpnext_anzahlungsrechnung.patches.remove_down_payment_invoice"
SALES_INVOICE_DEFAULTS = (
	"Sales Invoice-allocate_advances_automatically-default",
	"Sales Invoice-only_include_allocated_payments-default",
)
HIDDEN_SEPARATE_PARTY_ACCOUNT = "Company-book_advance_payments_in_separate_party_account-hidden"


class TestOldSolutionRemoved(IntegrationTestCase):
	def test_submitted_sales_invoice_can_be_cancelled(self):
		si = make_sales_invoice(make_order(1000).name)
		si.insert()
		si.submit()

		si.cancel()

		self.assertEqual(si.docstatus, 2)

	def test_old_customizations_are_gone(self):
		self.assertFalse(frappe.get_meta("Sales Order").has_field("custom_invoice_type"))
		self.assertFalse(frappe.get_meta("Sales Invoice").has_field("custom_invoice_type"))
		field = frappe.get_meta("Company").get_field("book_advance_payments_in_separate_party_account")
		self.assertFalse(field.hidden)
		self.assertFalse(frappe.db.exists("DocType", "Down Payment Invoice"))

		transactions = frappe.get_meta("Sales Order").get_dashboard_data().transactions
		self.assertFalse(any("Down Payment Invoice" in group["items"] for group in transactions))

	def test_final_invoice_from_the_order_deducts_paid_advance_by_itself(self):
		# As on a fresh site: only what after_install creates. Without the custom fields:
		# create_custom_fields runs DDL, which commits halfway through the test.
		self.assertIn(f"{APP}.install.after_install", frappe.get_hooks("after_install"))
		for name in SALES_INVOICE_DEFAULTS:
			frappe.delete_doc("Property Setter", name)
		with patch(f"{APP}.install.make_custom_fields"):
			after_install()
		so = make_order(1000)
		ai = submitted_advance_invoice(so, 50)
		pay(ai)

		si = make_sales_invoice(so.name)
		si.insert()

		self.assertEqual([row.advance_invoice for row in si.advances], [ai.name])
		self.assertAlmostEqual(
			flt(si.outstanding_amount), flt(si.grand_total) - flt(ai.grand_total), places=2
		)

	def test_uninstall_removes_what_would_break_other_forms(self):
		# A Payment Entry with an Advance Invoice could not be opened after uninstall.
		frappe.db.savepoint("before_uninstall")
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback, save_point="before_uninstall")

		for method in frappe.get_hooks("before_uninstall", app_name=APP):
			frappe.get_attr(method)()

		self.assertFalse(frappe.db.exists("Custom Field", "Payment Entry-advance_invoice"))
		self.assertFalse(frappe.db.exists("Custom Field", "Sales Invoice Advance-advance_invoice"))
		for name in SALES_INVOICE_DEFAULTS:
			self.assertFalse(frappe.db.exists("Property Setter", name))
		self.assertFalse(frappe.db.exists("Property Setter", "Advance Invoice-main-default_print_format"))
		self.assertFalse(frappe.db.exists("Dock", APP))
		self.assertFalse(frappe.db.exists("Desktop Icon", "Advance Invoices"))


class TestCleanupPatch(IntegrationTestCase):
	def test_removes_old_custom_field_and_property_setter(self):
		from erpnext_anzahlungsrechnung.patches.remove_down_payment_invoice import execute

		# db_insert: no column, so no DDL that would commit and outlive the test.
		frappe.get_doc(
			{
				"doctype": "Custom Field",
				"name": "Sales Order-custom_invoice_type",
				"dt": "Sales Order",
				"fieldname": "custom_invoice_type",
				"label": "Invoice Type",
				"fieldtype": "Select",
				"options": "Invoice\nDown Payment Invoice",
				"insert_after": "transaction_date",
			}
		).db_insert()
		make_property_setter(
			"Company", "book_advance_payments_in_separate_party_account", "hidden", 1, "Check"
		)

		if not frappe.db.exists("Print Format", OLD_SALES_INVOICE_PRINT_FORMAT):
			frappe.get_doc(
				{
					"doctype": "Print Format",
					"name": OLD_SALES_INVOICE_PRINT_FORMAT,
					"doc_type": "Sales Invoice",
					"custom_format": 1,
					"print_format_type": "Jinja",
					"html": "<p>{{ doc.name }}</p>",
				}
			).insert()

		execute()

		# A site may use it as default, in a Notification or in an Auto Repeat.
		self.assertTrue(frappe.db.exists("Print Format", OLD_SALES_INVOICE_PRINT_FORMAT))
		self.assertFalse(frappe.db.exists("Custom Field", "Sales Order-custom_invoice_type"))
		self.assertFalse(frappe.db.exists("Property Setter", HIDDEN_SEPARATE_PARTY_ACCOUNT))
		for name in SALES_INVOICE_DEFAULTS:
			self.assertTrue(frappe.db.exists("Property Setter", name))

	def test_stops_a_site_holding_down_payment_invoices_until_told_to_go_on(self):
		from erpnext_anzahlungsrechnung.patches.remove_down_payment_invoice import execute

		make_property_setter(
			"Company", "book_advance_payments_in_separate_party_account", "hidden", 1, "Check"
		)
		if frappe.db.table_exists("Down Payment Invoice"):
			frappe.db.sql("insert into `tabDown Payment Invoice` (name, docstatus) values ('_Test DPI', 1)")
			self.addCleanup(frappe.db.sql, "delete from `tabDown Payment Invoice` where name = '_Test DPI'")
			held = nullcontext()
		else:
			# A site that never had the old solution has no table to insert into.
			held = patch(f"{CLEANUP_PATCH}.count_down_payment_invoices", return_value=(1, 0))

		with held, self.assertRaises(frappe.ValidationError) as stopped:
			execute()

		self.assertTrue(frappe.db.exists("Property Setter", HIDDEN_SEPARATE_PARTY_ACCOUNT))
		message = str(stopped.exception)
		self.assertIn("version-16-legacy", message)
		self.assertIn("set-config remove_down_payment_invoices 1", message)

		with held, patch.dict(frappe.conf, {"remove_down_payment_invoices": 1}):
			execute()

		self.assertFalse(frappe.db.exists("Property Setter", HIDDEN_SEPARATE_PARTY_ACCOUNT))
