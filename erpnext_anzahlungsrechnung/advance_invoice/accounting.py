"""VAT on advance payments (setting *Book VAT on Advance Payments*).

German VAT on an advance is due when the money is received and is released when
the final invoice, which carries the full VAT, consumes the advance. ERPNext
books the payment gross on the party account; two kinds of Journal Entry
correct that:

- receipt, dated like the payment: Dr party account of the payment / Cr VAT;
- release, one per Sales Invoice (or refund) consuming the payment, dated like
  it (never before the payment): the reverse, pro rata to the allocated amount.

Every line references the payment, so ERPNext nets the party lines into the
payment's own row in Accounts Receivable. The entries are found through header
fields only: the receipt by ``cheque_no`` = payment, the releases by
``reversal_of`` = receipt and ``cheque_no`` = the consuming voucher.
"""

import frappe
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import get_accounting_dimensions
from frappe import _
from frappe.utils import flt, getdate

from erpnext_anzahlungsrechnung.advance_invoice.sales_invoice import get_vat_share


def on_payment_entry_submit(doc, method=None):
	if doc.payment_type == "Receive":
		sync_vat_entries(doc.name, create_receipt=True)


def on_payment_entry_update(doc, method=None):
	"""ERPNext saves the submitted payment whenever something consumes it."""
	if doc.payment_type == "Receive":
		sync_vat_entries(doc.name)


def on_payment_entry_cancel(doc, method=None):
	"""Before cancel: ERPNext's own cancel clears the line references to the payment."""
	receipt = get_receipt_entry(doc.name)
	if receipt:
		cancel_entries([*[release.name for release in get_release_entries(receipt)], receipt])


def on_consumer_cancel(doc, method=None):
	"""A Sales Invoice, refund or Journal Entry that consumed payments is cancelled.
	ERPNext unlinks the payments by SQL, without a Payment Entry event."""
	receipts = frappe.get_all(
		"Journal Entry",
		filters=[
			["Journal Entry", "docstatus", "=", 1],
			["Journal Entry", "is_system_generated", "=", 1],
			["Journal Entry", "reversal_of", "is", "set"],
			["Journal Entry", "cheque_no", "=", doc.name],
		],
		pluck="reversal_of",
	)
	if not receipts:
		return

	payments = frappe.get_all(
		"Journal Entry", filters=[["Journal Entry", "name", "in", receipts]], pluck="cheque_no"
	)
	for payment in set(payments):
		sync_vat_entries(payment)


def on_unreconcile(doc, method=None):
	"""ERPNext unlinks the payment by SQL, without a Payment Entry event."""
	if doc.voucher_type == "Payment Entry":
		sync_vat_entries(doc.voucher_no)


def sync_vat_entries(payment_entry_name: str, create_receipt: bool = False):
	"""Make the VAT Journal Entries of this payment match its current state:
	keep what matches, cancel what is stale or differs, create what is missing.

	The receipt is booked once, when the payment is submitted (``create_receipt``),
	and only with the setting on. A payment without receipt is left alone, so
	switching the setting on books nothing into the periods of earlier payments;
	a payment with one keeps getting its releases after the setting is switched off.
	"""
	receipt = get_receipt_entry(payment_entry_name)
	book_receipt = create_receipt and frappe.db.get_single_value(
		"Advance Invoice Settings", "book_advance_vat"
	)
	if not receipt and not book_receipt:
		return

	pe = frappe.get_doc("Payment Entry", payment_entry_name)
	if not pe.advance_invoice:
		return

	precision = pe.precision("total_allocated_amount")
	# What the payment credits to the customer; it does not change after submit.
	# A part that pays an invoice directly is booked too and released at once.
	gross = flt(pe.total_allocated_amount + pe.unallocated_amount, precision)
	# A payment or share of a few cents can round to no VAT; a zero line is not postable.
	vat_rows = [row for row in get_vat_share(pe.advance_invoice, gross, precision) if row.tax_amount]
	if not vat_rows:
		return

	title = frappe.db.get_value("Advance Invoice", pe.advance_invoice, "title")
	if not receipt:
		receipt = make_entry(
			pe,
			pe.posting_date,
			pe.name,
			get_lines(pe, vat_rows, 1, precision),
			_("VAT on advance payment {0} for Advance Invoice {1}").format(pe.name, title),
		).name

	# ponytail: each release is rounded on its own, so three or more partial invoices on
	# one payment can leave a cent; give the last release the remainder if that ever matters.
	releases = get_release_entries(receipt)
	missing = {}
	for (doctype, name), allocated in get_consumed(pe).items():
		release_rows = [
			frappe._dict(
				account_head=row.account_head, tax_amount=flt(row.tax_amount * allocated / gross, precision)
			)
			for row in vat_rows
		]
		release_rows = [row for row in release_rows if row.tax_amount]
		if not release_rows:
			continue
		existing = next(
			(
				release
				for release in releases
				if release.cheque_no == name
				# abs: a credit note row is a negative share and reverses the release
				and flt(release.total_debit, precision) == abs(company_amount(pe, release_rows, precision))
			),
			None,
		)
		if existing:
			releases.remove(existing)
		else:
			missing[(doctype, name)] = release_rows

	cancel_entries([release.name for release in releases])
	for (doctype, name), release_rows in missing.items():
		# ponytail: a release dated into a frozen or closed period is refused, and with it
		# the allocation that triggered it. Unfreeze, or date it later if that gets in the way.
		posting_date = max(
			getdate(frappe.db.get_value(doctype, name, "posting_date")), getdate(pe.posting_date)
		)
		make_entry(
			pe,
			posting_date,
			name,
			get_lines(pe, release_rows, -1, precision),
			_(
				"Release of the VAT on advance payment {0} for Advance Invoice {1}, consumed by {2} {3}"
			).format(pe.name, title, _(doctype), name),
			reversal_of=receipt,
		)


def get_consumed(pe) -> dict[tuple[str, str], float]:
	"""Amount of the payment consumed per voucher: every reference but the order
	itself, so final invoices as well as a refund reconciled against the payment."""
	consumed = {}
	for row in pe.references:
		if row.reference_doctype != "Sales Order" and flt(row.allocated_amount):
			key = (row.reference_doctype, row.reference_name)
			consumed[key] = consumed.get(key, 0) + flt(row.allocated_amount)
	return consumed


def get_receipt_entry(payment_entry_name: str) -> str | None:
	return frappe.db.get_value(
		"Journal Entry",
		[
			["Journal Entry", "docstatus", "=", 1],
			["Journal Entry", "is_system_generated", "=", 1],
			["Journal Entry", "voucher_type", "=", "Journal Entry"],
			["Journal Entry", "cheque_no", "=", payment_entry_name],
			["Journal Entry", "reversal_of", "is", "not set"],
		],
	)


def get_release_entries(receipt: str) -> list:
	return frappe.get_all(
		"Journal Entry",
		filters=[
			["Journal Entry", "docstatus", "=", 1],
			["Journal Entry", "is_system_generated", "=", 1],
			["Journal Entry", "reversal_of", "=", receipt],
		],
		fields=["name", "cheque_no", "total_debit"],
	)


def cancel_entries(names: list[str]):
	for name in names:
		journal_entry = frappe.get_doc("Journal Entry", name)
		journal_entry.flags.ignore_permissions = True
		journal_entry.cancel()


def company_amount(pe, vat_rows: list, precision: int) -> float:
	"""Total of the entry in company currency, as the Journal Entry computes it
	for the party line."""
	return flt(
		flt(sum(row.tax_amount for row in vat_rows), precision) * flt(pe.source_exchange_rate), precision
	)


def get_lines(pe, vat_rows: list, sign: int, precision: int) -> list[dict]:
	"""Party account debited (sign 1) or credited (sign -1) with the VAT, the VAT
	accounts the other way. Amounts of ``vat_rows`` are in the party account's
	currency; the VAT accounts get them in company currency."""
	# ponytail: the payment's exchange rate is used for the VAT, not the rate of the
	# Advance Invoice or of the final invoice.
	exchange_rate = flt(pe.source_exchange_rate)
	party_amount = flt(sum(row.tax_amount for row in vat_rows), precision)
	lines = [
		get_line(
			pe, pe.paid_from, party_amount * sign, exchange_rate, party_type=pe.party_type, party=pe.party
		)
	]
	# The last VAT line takes the remainder, so the entry balances in company currency.
	remainder = company_amount(pe, vat_rows, precision)
	for row in vat_rows[:-1]:
		amount = flt(row.tax_amount * exchange_rate, precision)
		lines.append(get_line(pe, row.account_head, -amount * sign))
		remainder = flt(remainder - amount, precision)
	lines.append(get_line(pe, vat_rows[-1].account_head, -remainder * sign))
	return lines


def get_line(pe, account: str, amount: float, exchange_rate: float = 1, **party) -> dict:
	"""Debit for a positive amount, credit for a negative one, in account currency."""
	return {
		"account": account,
		"debit_in_account_currency" if amount > 0 else "credit_in_account_currency": abs(amount),
		"exchange_rate": exchange_rate,
		"reference_type": "Payment Entry",
		"reference_name": pe.name,
		**get_dimensions(pe),
		**party,
	}


def get_dimensions(pe) -> dict:
	"""Cost center, project and accounting dimensions of the payment, where set:
	a site can make them mandatory for the ledger."""
	fieldnames = ["cost_center", "project", *get_accounting_dimensions()]
	return {fieldname: pe.get(fieldname) for fieldname in fieldnames if pe.get(fieldname)}


def make_entry(
	pe, posting_date, cheque_no: str, lines: list[dict], remark: str, reversal_of: str | None = None
):
	journal_entry = frappe.get_doc(
		{
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": pe.company,
			"posting_date": posting_date,
			"is_system_generated": 1,
			"multi_currency": pe.paid_from_account_currency
			!= frappe.get_cached_value("Company", pe.company, "default_currency"),
			"cheque_no": cheque_no,
			"cheque_date": posting_date,
			"user_remark": remark,
			"reversal_of": reversal_of,
			"accounts": lines,
		}
	)
	journal_entry.flags.ignore_permissions = True
	journal_entry.insert()
	journal_entry.submit()
	return journal_entry
