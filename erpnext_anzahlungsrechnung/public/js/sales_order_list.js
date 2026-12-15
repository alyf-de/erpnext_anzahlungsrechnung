// Copyright (c) 2026, ALYF GmbH and contributors
// License: MIT. See license.txt

// A block: list scripts run in the global scope.
{
	// Extends ERPNext's settings, loaded before this file.
	const settings = frappe.listview_settings["Sales Order"];
	settings.add_fields = [...(settings.add_fields || []), "grand_total"];
	settings.formatters = settings.formatters || {};

	// The column is shown when "Show Advance Invoiced in Sales Order List" is set in
	// Advance Invoice Settings. Markup of a Percent column; the share is computed
	// here, so it stays right when the order total changes.
	settings.formatters.advance_invoiced = function (value, df, doc) {
		const share = Math.min(100, (flt(value) / flt(doc.grand_total)) * 100 || 0);
		const amount = format_currency(value, doc.currency);
		return `<div style="width: 100%;" title="${__("Advance Invoiced")}: ${amount}">
			<div class="progress" style="margin: 0px;">
				<div class="progress-bar progress-bar-success" role="progressbar"
					aria-valuenow="${share}"
					aria-valuemin="0" aria-valuemax="100" style="width: ${Math.round(share)}%;">
				</div>
			</div>
		</div>`;
	};
}
