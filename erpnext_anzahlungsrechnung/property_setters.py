def get_property_setters():
	"""(fieldname, property, value, property type) per DocType; no fieldname: set on the DocType.

	Created by install.py. After a change, update the date of the line in patches.txt; a
	migrate then sets all of them again, also those a site has changed."""
	return {
		# A standard DocType cannot carry a default print format itself.
		"Advance Invoice": [
			(None, "default_print_format", "Advance Invoice", "Data"),
		],
		# Without them a Sales Invoice made from the order does not deduct the advances by itself.
		"Sales Invoice": [
			("allocate_advances_automatically", "default", "1", "Text"),
			("only_include_allocated_payments", "default", "1", "Text"),
		],
	}
