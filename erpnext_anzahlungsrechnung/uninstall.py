import frappe
from frappe.custom.doctype.property_setter.property_setter import delete_property_setter

from .custom_fields import get_custom_fields
from .property_setters import get_property_setters


def before_uninstall():
	# Left behind, a Payment Entry with an Advance Invoice cannot be opened: the
	# link field names a DocType that is gone.
	for doctype, fields in get_custom_fields().items():
		for field in fields:
			frappe.delete_doc_if_exists("Custom Field", f"{doctype}-{field['fieldname']}")
	for doctype, property_setters in get_property_setters().items():
		for fieldname, property_name, _value, _property_type in property_setters:
			delete_property_setter(doctype, property_name, fieldname)
	# Frappe deletes the sidebar, but neither the Dock nor the Desktop Icon that open it.
	frappe.delete_doc_if_exists("Dock", "erpnext_anzahlungsrechnung")
	# Not delete_doc: in developer mode it would also delete the icon's file from the app.
	frappe.db.delete("Desktop Icon", {"name": "Advance Invoices"})
