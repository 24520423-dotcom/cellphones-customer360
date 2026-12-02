frappe.ui.form.on("C360 Source Record", {
	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) {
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
					return frm.reload_doc();
				}),
				__("Resolve Identity"),
				__("Link Customer")
			);
		});
	},
});
