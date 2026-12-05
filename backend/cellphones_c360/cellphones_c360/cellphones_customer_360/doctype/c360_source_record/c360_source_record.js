function show_woocommerce_sync_result(result) {
	if (result?.order_sync_status === "Synced") {
		frappe.show_alert({ message: __("WooCommerce order synced."), indicator: "green" });
	} else if (result?.order_sync_status === "Failed") {
		frappe.msgprint({
			title: __("WooCommerce Order Sync Failed"),
			message: result.order_sync_error,
			indicator: "red",
		});
	} else if (result?.order_sync_status === "Awaiting Webhook") {
		frappe.show_alert({ message: __("The WooCommerce order is waiting for a signed webhook."), indicator: "orange" });
	}
}

async function show_woocommerce_sync_status(frm) {
	const source_document = frm.doc.name;
	const { message } = await frappe.call({
		method: "cellphones_c360.api.woocommerce.pending_order_status",
		args: { source_document },
		type: "GET",
	});
	if (!message || frm.doc.name !== source_document) {
		return;
	}
	const indicators = {
		"Awaiting Webhook": [__("WooCommerce Order · Awaiting Webhook"), "orange"],
		"Awaiting Identity": [__("WooCommerce Order · Awaiting Identity"), "orange"],
		Failed: [__("WooCommerce Order · Sync Failed"), "red"],
		Synced: [__("WooCommerce Order · Synced"), "green"],
	};
	frm.dashboard.add_indicator(...indicators[message.order_sync_status]);
	if (message.order_sync_error) {
		frm.dashboard.add_comment(message.order_sync_error, "red");
	}
	if (message.order) {
		frm.add_custom_button(__("View Customer Order"), () => frappe.set_route("Form", "Customer Order", message.order));
	}
	if (message.can_retry) {
		frm.add_custom_button(__("Process Pending Order"), async () => {
			const { message: result } = await frappe.call({
				method: "cellphones_c360.api.woocommerce.retry_pending_order",
				args: { source_document },
				freeze: true,
			});
			show_woocommerce_sync_result(result);
			return frm.reload_doc();
		});
	}
}

frappe.ui.form.on("C360 Source Record", {
	refresh(frm) {
		if (frm.is_new()) {
			return;
		}
		if (frm.doc.source_channel === "Website" && /^woocommerce:[1-9][0-9]{0,18}$/.test(frm.doc.source_record_id)) {
			show_woocommerce_sync_status(frm);
		}
		if (!frm.perm[0]?.write) {
			return;
		}
		const wordpressConsultation = frm.doc.source_channel === "Website"
			&& /^wp:[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(frm.doc.source_record_id)
			&& frm.doc.custom_interested_product;
		if (frm.doc.processing_status === "Linked" && wordpressConsultation) {
			frm.add_custom_button(__("Process Consultation Lead"), async () => {
				const { message } = await frappe.call({
					method: "cellphones_c360.api.consultation.retry_linked",
					args: { source_document: frm.doc.name },
					freeze: true,
				});
				if (message?.consultation_lead) {
					window.location.assign("/crm/leads/" + encodeURIComponent(message.consultation_lead));
				} else {
					frappe.show_alert({ message: __("Consultation Lead processed."), indicator: "green" });
				}
			});
		}
		if (frm.doc.processing_status !== "Needs Review") {
			return;
		}

		frm.add_custom_button(__("Resolve Identity"), () => {
			frappe.prompt(
				[
					{
						fieldname: "customer",
						fieldtype: "Link",
						label: __("Verified Customer"),
						options: "C360 Customer",
						reqd: 1,
						get_query: () => ({ filters: { merged_into: ["is", "not set"] } }),
					},
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
				],
				({ customer, reason }) => frappe.call({
					method: "cellphones_c360.api.intake.resolve_record",
					args: { source_document: frm.doc.name, customer, reason },
					freeze: true,
				}).then(({ message }) => {
					if (message?.consultation_lead_status) {
						frappe.show_alert({ message: __("Consultation Lead processed."), indicator: "green" });
					}
					show_woocommerce_sync_result(message);
					return frm.reload_doc();
				}),
				__("Resolve Identity"),
				__("Link Customer")
			);
		});
	},
});
