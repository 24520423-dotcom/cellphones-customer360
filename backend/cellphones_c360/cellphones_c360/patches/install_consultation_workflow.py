import json
from pathlib import Path

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


LEAD = "CRM Lead"
HIDDEN_B2B_FIELDS = {"organization", "industry", "job_title", "no_of_employees", "annual_revenue"}
CONSULTATION_FIELDS = (
    "custom_interested_product",
    "custom_consultation_note",
    "custom_marketing_consent",
    "custom_consultation_source",
    "custom_consultation_customer",
    "source",
    "lead_owner",
)
FORM_SCRIPT = "C360 Consultation Lead"


def _update_layout(layout_type):
    filters = {"dt": LEAD, "type": layout_type}
    name = frappe.db.exists("CRM Fields Layout", filters)
    layout = frappe.get_doc("CRM Fields Layout", name) if name else frappe.get_doc({
        "doctype": "CRM Fields Layout", **filters,
    })
    content = json.loads(layout.layout or "[]")
    show_consultation = layout_type in ("Side Panel", "Data Fields")
    removed = HIDDEN_B2B_FIELDS.union(CONSULTATION_FIELDS) if show_consultation else HIDDEN_B2B_FIELDS
    groups = [tab["sections"] for tab in content if "sections" in tab] or [content]
    extra_fields = []
    for sections in groups:
        for section in sections:
            columns = section.get("columns", [])
            for column in columns:
                column["fields"] = [field for field in column.get("fields", []) if field not in removed]
            if columns:
                section["columns"] = [column for column in columns if column["fields"]]
        if show_consultation:
            extra_fields.extend(field for section in sections if section.get("name") == "c360_consultation"
                                for column in section.get("columns", []) for field in column["fields"])
            sections[:] = [section for section in sections if section.get("name") != "c360_consultation"]
        sections[:] = [section for section in sections if section.get("columns")]

    if show_consultation:
        fields = [list(CONSULTATION_FIELDS)]
        if layout_type == "Data Fields":
            fields = [list(CONSULTATION_FIELDS[:3]), list(CONSULTATION_FIELDS[3:])]
        fields[-1].extend(extra_fields)
        groups[0].insert(0, {
            "label": "Consultation Information",
            "name": "c360_consultation",
            "opened": True,
            "columns": [
                {"name": f"c360_consultation_{index}", "fields": column}
                for index, column in enumerate(fields)
            ],
        })

    if (name or content) and json.loads(layout.layout or "[]") != content:
        layout.layout = json.dumps(content, ensure_ascii=False)
        layout.save()


def execute():
    if not frappe.db.exists("CRM Lead Source", "Website"):
        frappe.get_doc({"doctype": "CRM Lead Source", "source_name": "Website"}).insert()

    create_custom_fields({LEAD: [{
        "fieldname": "custom_consultation_customer",
        "label": "Customer 360",
        "fieldtype": "HTML",
        "insert_after": "custom_consultation_source",
        "depends_on": "eval:doc.custom_consultation_source",
    }]})
    source_field = frappe.db.exists("Custom Field", {"dt": LEAD, "fieldname": "custom_consultation_source"})
    if source_field:
        source = frappe.get_doc("Custom Field", source_field)
        if source.hidden or not source.read_only:
            source.update({"hidden": 0, "read_only": 1})
            source.save()

    for layout_type in ("Side Panel", "Data Fields", "Quick Entry"):
        _update_layout(layout_type)
    if frappe.db.exists("CRM Fields Layout", {"dt": LEAD, "type": "Required Fields"}):
        _update_layout("Required Fields")

    script_text = (Path(__file__).parents[1] / "public/js/consultation_lead.js").read_text(encoding="utf-8")
    if frappe.db.exists("CRM Form Script", FORM_SCRIPT):
        script = frappe.get_doc("CRM Form Script", FORM_SCRIPT)
        if script.script != script_text:
            script.script = script_text
            script.save()
    else:
        frappe.get_doc({
            "doctype": "CRM Form Script",
            "dt": LEAD,
            "view": "Form",
            "enabled": 1,
            "script": script_text,
        }).insert(set_name=FORM_SCRIPT)

    frappe.clear_cache(doctype=LEAD)
