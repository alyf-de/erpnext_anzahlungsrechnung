from frappe.custom.doctype.property_setter.property_setter import make_property_setter

PRINT_FORMAT_NAME = "Advance Invoice"


def set_default_print_format():
	"""Make the app's standard print format the default. A standard DocType cannot
	carry a default print format itself, hence the property setter."""
	make_property_setter(
		"Advance Invoice", None, "default_print_format", PRINT_FORMAT_NAME, "Data", for_doctype=True
	)
