import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

CUSTOM_FIELDS = {
	"Payment Entry": [
		{
			"fieldname": "advance_invoice",
			"label": "Advance Invoice",
			"fieldtype": "Link",
			"options": "Advance Invoice",
			"insert_after": "party_name",
			"depends_on": "eval:doc.party_type == 'Customer'",
			"link_filters": json.dumps(
				[
					["Advance Invoice", "customer", "=", "eval:doc.party"],
					["Advance Invoice", "docstatus", "=", 1],
					["Advance Invoice", "is_return", "=", 0],
				]
			),
			"search_index": 1,
			"no_copy": 1,
			"print_hide": 1,
		},
	],
	"Sales Order": [
		{
			# Sum of the grand totals of the order's Advance Invoices, kept by the
			# Advance Invoice controller (update_advance_invoiced).
			"fieldname": "advance_invoiced",
			"label": "Advance Invoiced",
			"fieldtype": "Currency",
			"options": "currency",
			"insert_after": "advance_paid",
			"depends_on": "eval:doc.advance_invoiced",
			"read_only": 1,
			"no_copy": 1,
			"print_hide": 1,
		},
	],
	"Sales Invoice Advance": [
		{
			"fieldname": "advance_invoice",
			"label": "Advance Invoice",
			"fieldtype": "Link",
			"options": "Advance Invoice",
			"insert_after": "reference_name",
			"in_list_view": 1,
			"read_only": 1,
			"no_copy": 1,
			"print_hide": 1,
		},
	],
}

# Without them a Sales Invoice made from the order does not deduct the advances by itself.
SALES_INVOICE_DEFAULTS = ("allocate_advances_automatically", "only_include_allocated_payments")


def make_custom_fields():
	# in_list_view follows Advance Invoice Settings, also on migrate.
	in_list_view = frappe.db.get_single_value("Advance Invoice Settings", "show_advance_in_sales_order_list")
	sales_order_field = {**CUSTOM_FIELDS["Sales Order"][0], "in_list_view": in_list_view}
	create_custom_fields({**CUSTOM_FIELDS, "Sales Order": [sales_order_field]})


def make_property_setters():
	for fieldname in SALES_INVOICE_DEFAULTS:
		make_property_setter("Sales Invoice", fieldname, "default", "1", "Text")


def before_uninstall():
	# Left behind, a Payment Entry with an Advance Invoice cannot be opened: the
	# link field names a DocType that is gone.
	for doctype, fields in CUSTOM_FIELDS.items():
		for field in fields:
			frappe.delete_doc_if_exists("Custom Field", f"{doctype}-{field['fieldname']}")
	for fieldname in SALES_INVOICE_DEFAULTS:
		frappe.delete_doc_if_exists("Property Setter", f"Sales Invoice-{fieldname}-default")
	# Frappe deletes the sidebar, but neither the Dock nor the Desktop Icon that open it.
	frappe.delete_doc_if_exists("Dock", "erpnext_anzahlungsrechnung")
	# Not delete_doc: in developer mode it would also delete the icon's file from the app.
	frappe.db.delete("Desktop Icon", {"name": "Advance Invoices"})
