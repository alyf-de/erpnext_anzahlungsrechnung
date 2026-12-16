"""VAT on advance payments (setting *Book VAT on Advance Payments*).

German VAT on an advance is due when the money is received and is released when
the final invoice, which carries the full VAT, consumes the advance. ERPNext
books the payment gross on the party account; two kinds of Journal Entry
correct that:

- receipt, dated like the payment, by the *Booking Method* of the settings:
  - "Customer Account": Dr party account of the payment / Cr VAT;
  - "Clearing Account" (DATEV variant 2a): Dr clearing account / Cr VAT and an
    advance account per tax account; the party account stays as it is;
- release, one per Sales Invoice (or refund) consuming the payment, dated like
  it (never before the payment): the receipt the other way round, pro rata to
  the allocated amount. So an advance is released the way it was booked,
  whatever the settings say by then.

Every line references the payment, so ERPNext nets the party lines into the
payment's own row in Accounts Receivable. The entries are found through header
fields only: the receipt by ``cheque_no`` = payment, the releases by
``reversal_of`` = receipt and ``cheque_no`` = the consuming voucher.
"""

from math import copysign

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
	settings = frappe.get_cached_doc("Advance Invoice Settings")
	if not receipt and not (create_receipt and settings.book_advance_vat):
		return

	pe = frappe.get_doc("Payment Entry", payment_entry_name)
	if not pe.advance_invoice:
		return

	precision = pe.precision("total_allocated_amount")
	# What the payment credits to the customer; it does not change after submit.
	# A part that pays an invoice directly is booked too and released at once.
	gross = flt(pe.total_allocated_amount + pe.unallocated_amount, precision)
	title = frappe.db.get_value("Advance Invoice", pe.advance_invoice, "title")
	if not receipt:
		# A payment or share of a few cents can round to no VAT; a zero line is not postable.
		vat_rows = [row for row in get_vat_share(pe.advance_invoice, gross, precision) if row.tax_amount]
		if not vat_rows:
			return

		get_receipt_lines = (
			get_clearing_lines if settings.booking_method == "Clearing Account" else get_party_lines
		)
		lines = without_zero_lines(get_receipt_lines(pe, vat_rows, precision), precision)
		if not lines:
			return

		receipt = make_entry(
			pe,
			pe.posting_date,
			pe.name,
			lines,
			_("VAT on advance payment {0} for Advance Invoice {1}").format(pe.name, title),
		).name

	# ponytail: each release is rounded on its own, so three or more partial invoices on
	# one payment can leave a cent; give the last release the remainder if that ever matters.
	receipt_lines = frappe.get_doc("Journal Entry", receipt).accounts
	releases = get_release_entries(receipt)
	missing = {}
	for (doctype, name), allocated in get_consumed(pe).items():
		lines = without_zero_lines(
			get_release_lines(pe, receipt_lines, allocated / gross, precision), precision
		)
		if not lines:
			continue
		total_debit = sum(
			flt(line.get("debit_in_account_currency", 0) * line["exchange_rate"], precision) for line in lines
		)
		existing = next(
			(
				release
				for release in releases
				if release.cheque_no == name
				and flt(release.total_debit, precision) == flt(total_debit, precision)
			),
			None,
		)
		if existing:
			releases.remove(existing)
		else:
			missing[(doctype, name)] = lines

	cancel_entries([release.name for release in releases])
	for (doctype, name), lines in missing.items():
		# ponytail: a release dated into a frozen or closed period is refused, and with it
		# the allocation that triggered it. Unfreeze, or date it later if that gets in the way.
		posting_date = max(
			getdate(frappe.db.get_value(doctype, name, "posting_date")), getdate(pe.posting_date)
		)
		make_entry(
			pe,
			posting_date,
			name,
			lines,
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


def get_party_lines(pe, vat_rows: list, precision: int) -> list[dict]:
	"""Booking method "Customer Account": party account debited with the VAT, the
	VAT accounts credited. Amounts of ``vat_rows`` are in the party account's
	currency; the VAT accounts get them in company currency."""
	# ponytail: the payment's exchange rate is used for the VAT, not the rate of the
	# Advance Invoice or of the final invoice.
	exchange_rate = flt(pe.source_exchange_rate)
	party_amount = flt(sum(row.tax_amount for row in vat_rows), precision)
	lines = [
		get_line(pe, pe.paid_from, party_amount, exchange_rate, party_type=pe.party_type, party=pe.party)
	]
	# The last VAT line takes the remainder, so the entry balances in company currency.
	remainder = flt(party_amount * exchange_rate, precision)
	for row in vat_rows[:-1]:
		amount = flt(row.tax_amount * exchange_rate, precision)
		lines.append(get_line(pe, row.account_head, -amount))
		remainder = flt(remainder - amount, precision)
	lines.append(get_line(pe, vat_rows[-1].account_head, -remainder))
	return lines


def get_clearing_lines(pe, vat_rows: list, precision: int) -> list[dict]:
	"""Booking method "Clearing Account" (DATEV variant 2a): the clearing account
	debited with VAT and net, the VAT account and the advance account of each tax
	account credited. Accounts come from the table in the settings."""
	accounts = {row.tax_account: row for row in frappe.get_cached_doc("Advance Invoice Settings").accounts}
	# ponytail: booked in company currency at the payment's exchange rate; advance and
	# clearing accounts in another currency are not supported.
	exchange_rate = flt(pe.source_exchange_rate)
	clearing = {}
	credits = []
	for row in vat_rows:
		setup = accounts.get(row.account_head)
		if not setup:
			frappe.throw(
				_(
					"Set the advance account and the clearing account for tax account {0} in Advance Invoice Settings to book this payment."
				).format(row.account_head)
			)
		vat = flt(row.tax_amount * exchange_rate, precision)
		net = flt(row.net_amount * exchange_rate, precision)
		clearing[setup.clearing_account] = flt(clearing.get(setup.clearing_account, 0) + vat + net, precision)
		credits.append(get_line(pe, row.account_head, -vat))
		# ERPNext wants the customer on a receivable account, which the advance accounts
		# of its SKR04 are. The net then shows a second time under the customer.
		is_receivable = (
			frappe.get_cached_value("Account", setup.advance_account, "account_type") == "Receivable"
		)
		party = {"party_type": pe.party_type, "party": pe.party} if is_receivable else {}
		credits.append(get_line(pe, setup.advance_account, -net, **party))
	return [*[get_line(pe, account, amount) for account, amount in clearing.items()], *credits]


def get_release_lines(pe, receipt_lines: list, share: float, precision: int) -> list[dict]:
	"""The lines of the receipt the other way round, scaled to ``share`` of the
	payment and each rounded on its own. What rounding leaves goes to the first
	line, the party or clearing account, so every VAT account gets its share. A
	party account in another currency keeps its share instead, and the last line,
	which is in company currency, takes the remainder."""

	def rounded(amount):
		# Like the Journal Entry: the absolute amount, then the side. Legacy rounding
		# is not symmetric.
		return copysign(flt(abs(amount), precision), amount)

	amounts = [
		-rounded((line.debit_in_account_currency - line.credit_in_account_currency) * share)
		for line in receipt_lines
	]
	rates = [flt(line.exchange_rate) for line in receipt_lines]
	imbalance = sum(rounded(amount * rate) for amount, rate in zip(amounts, rates, strict=True))
	remainder_line = 0 if rates[0] == 1 else -1
	amounts[remainder_line] = flt(amounts[remainder_line] - imbalance, precision)
	return [
		get_line(
			pe,
			line.account,
			amount,
			rate,
			**({"party_type": line.party_type, "party": line.party} if line.party else {}),
		)
		for line, amount, rate in zip(receipt_lines, amounts, rates, strict=True)
		if amount
	]


def without_zero_lines(lines: list[dict], precision: int) -> list[dict]:
	"""A few cents in another currency can round to nothing in company currency,
	and the Journal Entry refuses a line without debit and credit."""
	return [
		line
		for line in lines
		if flt(
			(line.get("debit_in_account_currency", 0) + line.get("credit_in_account_currency", 0))
			* line["exchange_rate"],
			precision,
		)
	]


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
