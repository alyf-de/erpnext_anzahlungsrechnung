"""E-invoice hooks. eu_einvoice is optional: without it, or with a version too
old to have e-invoice generators (before 16.4.0 / 15.18.0), these do nothing.

eu_einvoice is imported inside the functions only, so this module loads on
sites without it.
"""

import frappe
from frappe import _
from frappe.utils import flt, fmt_money, formatdate

from erpnext_anzahlungsrechnung.advance_invoice.sales_invoice import get_advance_payments


def has_einvoice() -> bool:
	"""eu_einvoice is installed and new enough: it registers its own generator."""
	return "Sales Invoice" in frappe.get_hooks("einvoice_generators")


def validate(doc, method=None):
	"""Advance Invoice: profile from the customer, then eu_einvoice's validation."""
	if not has_einvoice():
		return

	from eu_einvoice.european_e_invoice.einvoice import validate_doc

	# Sales Invoice gets this through fetch_from, which would break without eu_einvoice.
	if not doc.einvoice_profile:
		doc.einvoice_profile = frappe.db.get_value("Customer", doc.customer, "einvoice_profile")
	validate_doc(doc, method)


def on_submit(doc, method=None):
	"""Advance Invoice: attach the XML, if E Invoice Settings ask for it."""
	if not has_einvoice():
		return

	from eu_einvoice.european_e_invoice.einvoice import attach_xml_on_submit

	attach_xml_on_submit(doc, method)


def add_advance_payments_note(doc, method=None, einvoice=None):
	"""Sales Invoice, after_einvoice_generation: list the deducted payments in a
	header note, with the same rows as the print format "Sales Invoice with
	Advance Payments". eu_einvoice writes their sum as prepaid amount (BT-113)."""
	from drafthorse.models.document import IncludedNote

	# Like the print: payments in another currency than the invoice are not listed.
	if doc.party_account_currency and doc.party_account_currency != doc.currency:
		return

	payments = get_advance_payments(doc)
	if not payments:
		return

	def money(amount):
		return fmt_money(amount, currency=doc.currency)

	def percent(rate):
		return fmt_money(rate, precision=0 if flt(rate).is_integer() else 2)

	lines = [_("Advance payments deducted in this invoice:", lang=doc.language)]
	for payment in payments:
		received_on = formatdate(payment.posting_date)
		if payment.title:
			line = _("Advance payment for {0} dated {1}", lang=doc.language).format(
				payment.title, received_on
			)
		else:
			line = _("Advance payment dated {0}", lang=doc.language).format(received_on)
		line += f": {money(payment.amount)}"
		if payment.taxes:
			incl_vat = _("incl. VAT", lang=doc.language)
			vat = ", ".join(f"{percent(tax.rate)} % {money(tax.tax_amount)}" for tax in payment.taxes)
			line += f" ({incl_vat} {vat})"
		lines.append(line)

	note = IncludedNote(subject_code="TXD")  # Tax declaration (UNTDID 4451)
	note.content = "\n".join(lines)
	einvoice.header.notes.add(note)
