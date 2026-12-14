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
			"search_index": 1,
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
	create_custom_fields(CUSTOM_FIELDS)
