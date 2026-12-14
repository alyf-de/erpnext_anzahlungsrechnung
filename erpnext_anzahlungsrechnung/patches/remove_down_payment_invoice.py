"""Remove what the older Down Payment Invoice solution left on a site."""

import frappe
from frappe import _
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from erpnext_anzahlungsrechnung.advance_invoice.print_format import SALES_INVOICE_PRINT_FORMAT_NAME

OLD_DOCTYPES = (
	"Down Payment Invoice",
	"Down Payment Settings",
	"Sales Invoice Down Payment",
	"Company Down Payment Account",
)
OLD_CUSTOM_FIELDS = {
	"Company": (
		"custom_down_payment_section",
		"custom_requested_payments_account",
		"custom_down_payment_accounts",
		"custom_received_prepayments_account",
	),
	"Journal Entry": ("custom_dp_sales_invoice", "custom_dp_payment_entry", "custom_dp_down_payment_invoice"),
	"Sales Invoice": (
		"custom_invoice_type",
		"custom_down_payments",
		"custom_outstanding_after_down_payments",
		"custom_summarize_positions",
		"custom_down_payment_invoice_description",
	),
	"Sales Order": ("custom_invoice_type", "debit_to"),
	"Sales Order Item": ("income_account",),
}
OLD_PROPERTY_SETTERS = (
	"Company-book_advance_payments_in_separate_party_account-default",
	"Company-book_advance_payments_in_separate_party_account-hidden",
	"Quotation-payment_schedule-description",
	"Sales Order-payment_schedule-description",
	"Sales Invoice-update_billed_amount_in_sales_order-description",
)
OLD_SALES_INVOICE_PRINT_FORMAT = "Rechnung (inkl. Anzahlungs- und Schlussrechnung)"


def execute():
	if has_down_payment_invoices():
		# Placeholder: what happens on such sites is still being decided.
		frappe.throw(
			_(
				"This site holds submitted or cancelled Down Payment Invoices. They are not migrated automatically yet. Keep this site on the previous version of ERPNext Anzahlungsrechnung until they are."
			)
		)

	for doctype, fieldnames in OLD_CUSTOM_FIELDS.items():
		for fieldname in fieldnames:
			frappe.delete_doc_if_exists("Custom Field", f"{doctype}-{fieldname}")

	for name in OLD_PROPERTY_SETTERS:
		frappe.delete_doc_if_exists("Property Setter", name)

	if (
		frappe.db.get_value("Property Setter", "Sales Invoice-main-default_print_format", "value")
		== OLD_SALES_INVOICE_PRINT_FORMAT
	):
		make_property_setter(
			"Sales Invoice",
			None,
			"default_print_format",
			SALES_INVOICE_PRINT_FORMAT_NAME,
			"Data",
			for_doctype=True,
		)
	# force: a Notification or Auto Repeat naming the format must not stop the migration.
	frappe.delete_doc_if_exists("Print Format", OLD_SALES_INVOICE_PRINT_FORMAT, force=True)
	frappe.delete_doc_if_exists("Print Format", "Anzahlungsrechnung", force=True)

	# Customize Form rows on the Sales Order's connections, and customizations of
	# the old DocTypes themselves (naming series); deleting a DocType keeps them.
	frappe.db.delete("DocType Link", {"link_doctype": ("in", OLD_DOCTYPES)})
	frappe.db.delete("Property Setter", {"doc_type": ("in", OLD_DOCTYPES)})
	frappe.db.delete("Custom Field", {"dt": ("in", OLD_DOCTYPES)})

	for doctype in OLD_DOCTYPES:
		# ponytail: Frappe does not drop the tables; they stay, empty or with drafts.
		frappe.delete_doc("DocType", doctype, force=True, ignore_missing=True)
	frappe.db.delete("Singles", {"doctype": "Down Payment Settings"})


def has_down_payment_invoices() -> bool:
	return frappe.db.table_exists("Down Payment Invoice") and bool(
		frappe.db.sql("select 1 from `tabDown Payment Invoice` where docstatus in (1, 2) limit 1")
	)
