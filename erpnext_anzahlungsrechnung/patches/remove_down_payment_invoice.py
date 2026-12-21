"""Remove what the older Down Payment Invoice solution left on a site."""

import frappe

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

LEGACY_BRANCH = "version-16-legacy"
OVERRIDE = "remove_down_payment_invoices"
# Read in a terminal, by whoever runs the migration: plain text, not translated.
STOP_MESSAGE = """
ERPNext Anzahlungsrechnung: the migration stopped and changed nothing.

Until you take one of the two ways below, the site runs the code of this version on the old
data: Sales Orders do not open, payments cannot be submitted (incoming payments from customers
cannot even be saved), and Sales Invoices for a Sales Order cannot be saved. Take one of the
two ways right away, before users go on working.

This site holds {total} submitted or cancelled Down Payment Invoices; {on_open_orders} of them
belong to a Sales Order that is not fully billed. This version of the app bills advances with
the Advance Invoice (a new DocType). It removes the Down Payment Invoice and does not convert
existing ones.

To keep working as before: switch the app to the branch "{branch}" and migrate again.

To move to this version:
1. Still on the old version, bill every Sales Order that has Down Payment Invoices with its
   final invoice, so that none is outstanding. Journal Entries for an outstanding one are
   not reversed any more afterwards.
2. Keep the PDFs of the Down Payment Invoices and of the final invoices that deducted them.
3. Run `bench --site [site] set-config remove_down_payment_invoices 1` and migrate again.

The migration then removes the DocTypes Down Payment Invoice, Down Payment Settings, Sales
Invoice Down Payment and Company Down Payment Account, the print format of the Down Payment
Invoice and the custom fields of the old solution (Invoice Type on Sales Order and Sales
Invoice, the Down Payment section on Company, the Down Payment links on Journal Entry). Down
Payment Invoices can then no longer be opened or printed. Their database tables, all Journal
Entries, Payment Entries and Sales Invoices are kept. The Sales Invoice print format of the
old solution is kept too, but no longer lists down payments or the tax rate of an item: check
the print formats you use for Sales Invoices.
"""


def execute():
	total, on_open_orders = count_down_payment_invoices()
	if total and not frappe.conf.get(OVERRIDE):
		frappe.throw(STOP_MESSAGE.format(total=total, on_open_orders=on_open_orders, branch=LEGACY_BRANCH))

	for doctype, fieldnames in OLD_CUSTOM_FIELDS.items():
		for fieldname in fieldnames:
			frappe.delete_doc_if_exists("Custom Field", f"{doctype}-{fieldname}")

	for name in OLD_PROPERTY_SETTERS:
		frappe.delete_doc_if_exists("Property Setter", name)

	# The Sales Invoice print format of the old solution stays: a site may use it as
	# default, in a Notification or in an Auto Repeat. Its down payment rows depend on
	# the fields removed above and its tax rate column on a print hook that is gone;
	# both are simply left empty from now on.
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


def count_down_payment_invoices() -> tuple[int, int]:
	"""Submitted and cancelled Down Payment Invoices on this site, and how many of the
	submitted ones belong to a Sales Order that is not fully billed."""
	if not frappe.db.table_exists("Down Payment Invoice"):
		return 0, 0

	total = frappe.db.sql("select count(*) from `tabDown Payment Invoice` where docstatus in (1, 2)")[0][0]
	on_open_orders = frappe.db.sql(
		"""
		select count(*)
		from `tabDown Payment Invoice` dpi
		join `tabSales Order` so on so.name = dpi.sales_order
		where dpi.docstatus = 1 and so.docstatus = 1 and so.per_billed < 100
		"""
	)[0][0]
	return total, on_open_orders
