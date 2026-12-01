"""One-time, repeatable Custom Field setup. Explicitly invoked by bench.

This intentionally DOES NOT activate a Frappe Workflow for all Ticket types.
"""

import frappe
from cellphones_c360.api.complaints import MANAGER_ROLE, STAFF_ROLE
from frappe.permissions import add_permission, update_permission_property
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

DOCTYPE = "Customer Support Ticket"


def install():
    fields = [
        {"fieldname": "custom_complaint_step", "label": "BPMN Complaint Step", "fieldtype": "Select",
         "options": "Received\nAwaiting Info\nAssessing\nManager Review\nReady to Notify\nOffer Sent\nClosed",
         "default": "", "read_only": 1, "insert_after": "resolved_date"},
        {"fieldname": "custom_consultation_reference", "label": "Lịch sử tư vấn / cam kết", "fieldtype": "Small Text",
         "insert_after": "custom_complaint_step"},
        {"fieldname": "custom_customer_feedback", "label": "Phản hồi khách hàng", "fieldtype": "Small Text",
         "read_only": 1, "insert_after": "custom_consultation_reference"},
        {"fieldname": "custom_manager_note", "label": "Ý kiến quản lý", "fieldtype": "Small Text",
         "read_only": 1, "insert_after": "custom_customer_feedback"},
        {"fieldname": "custom_complaint_escalated", "label": "Đã chuyển quản lý", "fieldtype": "Check",
         "default": "0", "read_only": 1, "insert_after": "custom_manager_note"},
    ]
    for field in fields:
        field["depends_on"] = "eval:doc.ticket_type == 'Complaint'"
    create_custom_fields({DOCTYPE: fields}, update=True)
    for role in (STAFF_ROLE, MANAGER_ROLE):
        if not frappe.db.exists("Role", role):
            frappe.get_doc({"doctype": "Role", "role_name": role}).insert()
        for doctype in (DOCTYPE, "C360 Customer", "Customer Order"):
            if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
                add_permission(doctype, role, 0)
            update_permission_property(doctype, role, 0, "read", 1)
    frappe.clear_cache(doctype=DOCTYPE)
    frappe.db.commit()
    return {"ok": True, "doctype": DOCTYPE, "fields": [f["fieldname"] for f in fields]}


def check():
    meta = frappe.get_meta(DOCTYPE)
    names = ["custom_complaint_step", "custom_consultation_reference", "custom_customer_feedback",
             "custom_manager_note", "custom_complaint_escalated"]
    return {"installed": all(meta.has_field(name) for name in names),
            "fields": {name: bool(meta.has_field(name)) for name in names}}
