import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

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


def make_custom_fields():
	# in_list_view follows Advance Invoice Settings, also on migrate.
	in_list_view = frappe.db.get_single_value("Advance Invoice Settings", "show_advance_in_sales_order_list")
	sales_order_field = {**CUSTOM_FIELDS["Sales Order"][0], "in_list_view": in_list_view}
	create_custom_fields({**CUSTOM_FIELDS, "Sales Order": [sales_order_field]})
