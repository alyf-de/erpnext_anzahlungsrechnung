app_name = "erpnext_anzahlungsrechnung"
app_title = "ERPNext Anzahlungsrechnung"
app_publisher = "ALYF GmbH"
app_description = "German advance invoices (Anzahlungsrechnungen) for ERPNext: issue them from a Sales Order, deduct the payments on the final invoice, with print, e-invoice and optional VAT booking."
app_email = "support@alyf.de"
app_license = "mit"

# Apps
# ------------------

required_apps = ["frappe", "erpnext"]

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
ignore_translatable_strings_from = ["frappe", "erpnext"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "erpnext_anzahlungsrechnung",
# 		"logo": "/assets/erpnext_anzahlungsrechnung/logo.png",
# 		"title": "ERPNext Anzahlungsrechnung",
# 		"route": "/erpnext_anzahlungsrechnung",
# 		"has_permission": "erpnext_anzahlungsrechnung.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/erpnext_anzahlungsrechnung/css/erpnext_anzahlungsrechnung.css"
# app_include_js = "/assets/erpnext_anzahlungsrechnung/js/erpnext_anzahlungsrechnung.js"

# include js, css files in header of web template
# web_include_css = "/assets/erpnext_anzahlungsrechnung/css/erpnext_anzahlungsrechnung.css"
# web_include_js = "/assets/erpnext_anzahlungsrechnung/js/erpnext_anzahlungsrechnung.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "erpnext_anzahlungsrechnung/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Sales Order": [
		"public/js/advance_invoice_dialog.js",
		"public/js/sales_order_advance_invoice.js",
	],
	"Advance Invoice": "public/js/advance_invoice_dialog.js",
}
doctype_list_js = {"Sales Order": "public/js/sales_order_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "erpnext_anzahlungsrechnung/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": [
		"erpnext_anzahlungsrechnung.advance_invoice.sales_invoice.get_advance_payments",
		"erpnext_anzahlungsrechnung.advance_invoice.print_format.get_tax_base",
	],
}

# Installation
# ------------

# before_install = "erpnext_anzahlungsrechnung.install.before_install"
after_install = [
	"erpnext_anzahlungsrechnung.advance_invoice.custom_fields.make_custom_fields",
	"erpnext_anzahlungsrechnung.advance_invoice.custom_fields.make_property_setters",
	"erpnext_anzahlungsrechnung.advance_invoice.print_format.set_default_print_format",
]

# Uninstallation
# ------------

before_uninstall = "erpnext_anzahlungsrechnung.advance_invoice.custom_fields.before_uninstall"
# after_uninstall = "erpnext_anzahlungsrechnung.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "erpnext_anzahlungsrechnung.utils.before_app_install"
# after_app_install = "erpnext_anzahlungsrechnung.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "erpnext_anzahlungsrechnung.utils.before_app_uninstall"
# after_app_uninstall = "erpnext_anzahlungsrechnung.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "erpnext_anzahlungsrechnung.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

extend_bootinfo = "erpnext_anzahlungsrechnung.advance_invoice.sales_order.extend_bootinfo"

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Advance Invoice": {
		"validate": "erpnext_anzahlungsrechnung.advance_invoice.einvoice.validate",
		"on_submit": "erpnext_anzahlungsrechnung.advance_invoice.einvoice.on_submit",
	},
	"Journal Entry": {
		"on_cancel": "erpnext_anzahlungsrechnung.advance_invoice.accounting.on_consumer_cancel",
	},
	"Payment Entry": {
		"validate": "erpnext_anzahlungsrechnung.advance_invoice.payment_entry.validate",
		"on_submit": [
			"erpnext_anzahlungsrechnung.advance_invoice.payment_entry.on_submit",
			"erpnext_anzahlungsrechnung.advance_invoice.accounting.on_payment_entry_submit",
		],
		"on_update_after_submit": "erpnext_anzahlungsrechnung.advance_invoice.accounting.on_payment_entry_update",
		"before_cancel": "erpnext_anzahlungsrechnung.advance_invoice.accounting.on_payment_entry_cancel",
		"on_cancel": [
			"erpnext_anzahlungsrechnung.advance_invoice.payment_entry.on_cancel",
			"erpnext_anzahlungsrechnung.advance_invoice.accounting.on_consumer_cancel",
		],
	},
	"Sales Order": {
		"onload": "erpnext_anzahlungsrechnung.advance_invoice.sales_order.onload",
	},
	"Sales Invoice": {
		"after_einvoice_generation": "erpnext_anzahlungsrechnung.advance_invoice.einvoice.add_advance_payments_note",
		"validate": "erpnext_anzahlungsrechnung.advance_invoice.sales_invoice.validate",
		"on_submit": "erpnext_anzahlungsrechnung.advance_invoice.sales_invoice.update_advance_invoice_status",
		"on_cancel": [
			"erpnext_anzahlungsrechnung.advance_invoice.accounting.on_consumer_cancel",
			"erpnext_anzahlungsrechnung.advance_invoice.sales_invoice.update_advance_invoice_status",
		],
	},
	"Unreconcile Payment": {
		"on_submit": "erpnext_anzahlungsrechnung.advance_invoice.accounting.on_unreconcile",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"daily": [
		"erpnext_anzahlungsrechnung.erpnext_anzahlungsrechnung.doctype.advance_invoice.advance_invoice.update_overdue_advance_invoices",
	],
}

# scheduler_events = {
# 	"all": [
# 		"erpnext_anzahlungsrechnung.tasks.all"
# 	],
# 	"daily": [
# 		"erpnext_anzahlungsrechnung.tasks.daily"
# 	],
# 	"hourly": [
# 		"erpnext_anzahlungsrechnung.tasks.hourly"
# 	],
# 	"weekly": [
# 		"erpnext_anzahlungsrechnung.tasks.weekly"
# 	],
# 	"monthly": [
# 		"erpnext_anzahlungsrechnung.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "erpnext_anzahlungsrechnung.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "erpnext_anzahlungsrechnung.custom.task.CustomTaskMixin"
# }

# Used by eu_einvoice only, if installed.
einvoice_generators = {
	"Advance Invoice": "erpnext_anzahlungsrechnung.advance_invoice.einvoice_generator.AdvanceInvoiceGenerator",
}

# Used by banking's Bank Reconciliation Tool Beta, if installed. The doctype list is
# ERPNext's: it adds the "Advance Invoice" checkbox to the tool's match filters.
bank_reconciliation_doctypes = ["Advance Invoice"]
get_matching_queries = "erpnext_anzahlungsrechnung.advance_invoice.bank_reconciliation.get_matching_queries"
get_payment_entries = "erpnext_anzahlungsrechnung.advance_invoice.bank_reconciliation.get_payment_entries"

override_doctype_dashboards = {
	"Sales Order": "erpnext_anzahlungsrechnung.advance_invoice.sales_order.get_dashboard_data",
}

# Overriding Methods
# ------------------------------

# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "erpnext_anzahlungsrechnung.event.get_events"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["erpnext_anzahlungsrechnung.utils.before_request"]
# after_request = ["erpnext_anzahlungsrechnung.utils.after_request"]

# Job Events
# ----------
# before_job = ["erpnext_anzahlungsrechnung.utils.before_job"]
# after_job = ["erpnext_anzahlungsrechnung.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"erpnext_anzahlungsrechnung.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }
