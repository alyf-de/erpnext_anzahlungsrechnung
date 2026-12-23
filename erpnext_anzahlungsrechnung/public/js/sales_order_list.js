// Copyright (c) 2026, ALYF GmbH and contributors
// License: MIT. See license.txt

// A block: list scripts run in the global scope.
// "Show Advance Invoiced in Sales Order List" in Advance Invoice Settings; off: ERPNext's list.
if (frappe.boot.show_advance_in_sales_order_list) {
	// Extends ERPNext's settings, loaded before this file.
	const settings = frappe.listview_settings["Sales Order"];
	settings.add_fields = [...(settings.add_fields || []), "advance_invoiced", "grand_total"];
	settings.formatters = settings.formatters || {};

	// Frappe's markup of a Percent column with ERPNext's bar of "% Amount Billed", followed
	// by a lighter one for how far the share invoiced in advance reaches beyond it.
	settings.formatters.per_billed = function (value, df, doc) {
		const billed = flt(value);
		const advance_share = (flt(doc.advance_invoiced) / flt(doc.grand_total)) * 100 || 0;
		const beyond = Math.max(0, Math.min(advance_share, 100) - billed);
		const amount = format_currency(doc.advance_invoiced, doc.currency);
		return `<div style="width: 100%;"
			title="${__(df.label)}: ${flt(billed, 2)} % · ${__("Advance Invoiced")}: ${amount}">
			<div class="progress" style="margin: 0px;">
				<div class="progress-bar progress-bar-success" role="progressbar"
					aria-valuenow="${billed}"
					aria-valuemin="0" aria-valuemax="100" style="width: ${Math.round(billed)}%;">
				</div>
				<div class="progress-bar" role="progressbar"
					aria-valuenow="${beyond}" aria-valuemin="0" aria-valuemax="100"
					style="width: ${Math.round(beyond)}%; background-color: var(--green-300);">
				</div>
			</div>
		</div>`;
	};
}
