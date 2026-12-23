from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from .custom_fields import get_custom_fields
from .property_setters import get_property_setters


def after_install():
	make_custom_fields()
	make_property_setters()


def make_custom_fields():
	create_custom_fields(get_custom_fields())


def make_property_setters():
	for doctype, property_setters in get_property_setters().items():
		for fieldname, property_name, value, property_type in property_setters:
			make_property_setter(
				doctype, fieldname, property_name, value, property_type, for_doctype=not fieldname
			)
