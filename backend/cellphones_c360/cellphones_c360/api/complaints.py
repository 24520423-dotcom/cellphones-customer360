"""Complaint BPMN implementation for Customer Support Ticket (Frappe v15).

No global Frappe Workflow is installed; other after-sales ticket types are unaffected.
The BPMN file is documentation, not a Camunda execution engine.
"""

from html import escape

import frappe
from frappe.utils import now_datetime

from cellphones_c360.cellphones_customer_360.doctype.c360_customer.c360_customer import lock_customer_identity_writes

STAFF_ROLE = "Complaint Agent"
MANAGER_ROLE = "Complaint Manager"

DOCTYPE = "Customer Support Ticket"
STEPS = {
    "Received": "Open",
    "Awaiting Info": "Pending",
    "Assessing": "In Progress",
    "Manager Review": "In Progress",
    "Ready to Notify": "In Progress",
    "Offer Sent": "Pending",
    "Closed": "Closed",
}
ACTIONS = {
    "Received": ("request_info", "classify"),
    "Awaiting Info": ("receive_info",),
    "Assessing": ("request_info", "escalate", "propose"),
    "Manager Review": ("manager_decide",),
    "Ready to Notify": ("notify",),
    "Offer Sent": ("accept", "reject"),
    "Closed": (),
}
ACTION_LABELS = {
    "request_info": "Yêu cầu bổ sung",
    "receive_info": "Đã nhận bổ sung",
    "classify": "Phân loại và giao xử lý",
    "escalate": "Chuyển quản lý",
    "propose": "Ghi nhận xác minh và đề xuất phương án",
    "notify": "Ghi nhận đã thông báo cho khách",
    "manager_decide": "Quản lý quyết định",
    "accept": "Khách đồng ý - đóng phiếu",
    "reject": "Khách không đồng ý - xem xét lại",
}


def _get_doc(ticket, for_update=False):
    if for_update:
        lock_customer_identity_writes()
    doc = frappe.get_doc(DOCTYPE, ticket, for_update=for_update)
    doc.check_permission("read")
    if for_update and not _can_process(doc):
        frappe.throw("Bạn không có quyền xử lý khiếu nại.", frappe.PermissionError)
    if doc.ticket_type != "Complaint":
        frappe.throw("Chỉ áp dụng quy trình này cho Ticket loại Complaint.")
    return doc


def _ensure_fields():
    if not frappe.get_meta(DOCTYPE).has_field("custom_complaint_step"):
        frappe.throw("Chưa cài trường BPMN. Chạy bench execute cellphones_c360.complaint_setup.install trước.")


def _step(doc):
    if doc.ticket_status in ("Closed", "Resolved"):
        return "Closed"
    return doc.get("custom_complaint_step") or "Received"


def _is_manager(user=None):
    user = user or frappe.session.user
    return user == "Administrator" or bool({"System Manager", MANAGER_ROLE} & set(frappe.get_roles(user)))


def has_complaint_role(user=None):
    return bool({STAFF_ROLE, MANAGER_ROLE} & set(frappe.get_roles(user)))


def _can_process(doc):
    return has_complaint_role() or doc.has_permission("write")


def _complaints_only(user):
    # Dedicated complaint users get only complaint tickets. Native sales and
    # department users keep the scope applied by the native permission hooks.
    native_roles = {"System Manager", "Sales Manager", "C360 Customer Service", "C360 Operations", "C360 Marketing"}
    return user != "Administrator" and has_complaint_role(user) and not native_roles.intersection(frappe.get_roles(user))



def ticket_query(user=None):
    if _complaints_only(user or frappe.session.user):
        return "`tabCustomer Support Ticket`.`ticket_type` = 'Complaint'"


def ticket_permission(doc, user=None):
    if doc.ticket_type != "Complaint" and _complaints_only(user or frappe.session.user):
        return False


def _actions(doc):
    if not _can_process(doc):
        return []
    actions = list(ACTIONS[_step(doc)])
    if not _is_manager():
        actions = [a for a in actions if a != "manager_decide"]
    return [{"value": a, "label": ACTION_LABELS[a]} for a in actions]


def _required_text(value, field, limit=2000):
    result = (value or "").strip()
    if not result:
        frappe.throw(f"Vui lòng nhập {field}.")
    if len(result) > limit:
        frappe.throw(f"{field} tối đa {limit} ký tự.")
    return result


def _optional_text(value, field, limit=2000):
    result = (value or "").strip()
    if len(result) > limit:
        frappe.throw(f"{field} tối đa {limit} ký tự.")
    return result


def _validate_user(user):
    if not frappe.db.exists("User", {"name": user, "enabled": 1}):
        frappe.throw("Người được giao phải là User đang hoạt động.")
    return user


def _comment(doc, label, content):
    # All caller-supplied content is HTML-escaped for Frappe's Comment HTML field.
    doc.add_comment("Comment", text="<b>[BPMN khiếu nại] " + escape(label) + "</b>: " + escape(content))


@frappe.whitelist(methods=["GET"])
def list_open_cases(customer):
    """Manually select a SAME-INCIDENT complaint: no unreliable fuzzy auto merge."""
    if not frappe.has_permission("C360 Customer", "read", customer):
        frappe.throw("Không có quyền xem Customer.", frappe.PermissionError)
    return frappe.get_list(DOCTYPE, filters={
        "customer": customer,
        "ticket_type": "Complaint",
        "ticket_status": ["not in", ["Closed", "Resolved"]],
    }, fields=["name", "subject", "ticket_status", "modified"], order_by="modified desc", limit_page_length=100)


@frappe.whitelist(methods=["POST"])
def open_case(customer, subject, description, priority="Medium", related_order=None,
              existing_ticket=None, consultation_reference=None):
    """New incident => new Ticket; same incident => add a Comment to open Ticket."""
    _ensure_fields()
    description = _required_text(description, "nội dung phản ánh", 10000)
    subject = _required_text(subject, "tiêu đề", 140)
    consultation = _optional_text(consultation_reference, "lịch sử tư vấn")
    if not frappe.has_permission("C360 Customer", "read", customer):
        frappe.throw("Không có quyền xem Customer.", frappe.PermissionError)
    if existing_ticket:
        doc = _get_doc(existing_ticket, for_update=True)
        if doc.customer != customer:
            frappe.throw("Phiếu cũ phải thuộc đúng khách hàng.")
        if _step(doc) == "Closed":
            frappe.throw("Phiếu đã đóng; hãy tạo phiếu mới.")
        detail = f"{subject} — {description}"
        if consultation:
            detail += f"\nTư vấn / cam kết: {consultation}"
        _comment(doc, "Bổ sung phản ánh cùng sự việc", detail)
        return {"id": doc.name, "mode": "appended"}

    if priority not in ("Low", "Medium", "High", "Urgent"):
        frappe.throw("Mức độ khiếu nại không hợp lệ.")
    doc = frappe.get_doc({
        "doctype": DOCTYPE,
        "customer": customer,
        "subject": subject,
        "description": description,
        "priority": priority,
        "ticket_type": "Complaint",
        "ticket_status": "Open",
        "created_date": now_datetime(),
        "related_order": related_order or None,
        "custom_complaint_step": "Received",
        "custom_consultation_reference": consultation,
    })
    if related_order and not frappe.has_permission("Customer Order", "read", related_order):
        frappe.throw("Không có quyền xem đơn hàng.", frappe.PermissionError)
    doc.insert(ignore_permissions=has_complaint_role())
    _comment(doc, "Tiếp nhận phản ánh", subject)
    return {"id": doc.name, "mode": "created"}


@frappe.whitelist(methods=["GET"])
def get_case(ticket):
    _ensure_fields()
    doc = _get_doc(ticket)
    history = frappe.get_all("Comment", filters={
        "reference_doctype": DOCTYPE,
        "reference_name": doc.name,
        "comment_type": "Comment",
        "content": ["like", "<b>[BPMN khiếu nại] %"],
    }, fields=["name", "content", "creation", "owner"], order_by="creation desc", limit_page_length=30)
    return {
        "ticket": doc.name,
        "customer": doc.customer,
        "step": _step(doc),
        "ticket_status": doc.ticket_status,
        "priority": doc.priority,
        "assigned_to": doc.assigned_to,
        "consultation_reference": doc.get("custom_consultation_reference"),
        "customer_feedback": doc.get("custom_customer_feedback"),
        "manager_note": doc.get("custom_manager_note"),
        "resolution": doc.resolution,
        "escalated": bool(doc.get("custom_complaint_escalated")),
        "actions": _actions(doc),
        "history": history,
    }


@frappe.whitelist(methods=["POST"])
def apply_action(ticket, action, note=None, resolution=None, assigned_to=None, priority=None):
    """Transactional state machine; route manager action through role permission."""
    _ensure_fields()
    doc = _get_doc(ticket, for_update=True)
    step = _step(doc)
    if action not in ACTIONS[step]:
        frappe.throw(f"Không thể thực hiện '{action}' khi phiếu ở bước '{step}'.")
    if action == "manager_decide" and not _is_manager():
        frappe.throw("Chỉ Quản lý mới được quyết định phương án.", frappe.PermissionError)
    note = _optional_text(note, "ghi chú")
    resolution = _optional_text(resolution, "phương án")
    if priority and priority not in ("Low", "Medium", "High", "Urgent"):
        frappe.throw("Mức độ không hợp lệ.")
    if assigned_to:
        assigned_to = _validate_user(assigned_to)
    if action == "request_info":
        _required_text(note, "nội dung yêu cầu bổ sung")
        next_step = "Awaiting Info"
    elif action == "receive_info":
        _required_text(note, "thông tin khách bổ sung")
        next_step = "Assessing" if doc.assigned_to else "Received"
    elif action == "classify":
        next_step = "Assessing"
        doc.priority = priority or doc.priority
        doc.assigned_to = assigned_to or doc.assigned_to or frappe.session.user
    elif action == "escalate":
        _required_text(note, "lý do chuyển quản lý")
        next_step = "Manager Review"
        doc.custom_complaint_escalated = 1
        if not assigned_to or not _is_manager(assigned_to):
            frappe.throw("Hãy chọn người nhận có vai trò quản lý.")
        doc.assigned_to = assigned_to
    elif action in ("propose", "manager_decide"):
        _required_text(resolution, "phương án xử lý")
        _required_text(note, "kết quả xác minh hoặc xem xét lại")
        next_step = "Ready to Notify"
        doc.resolution = resolution
        if action == "manager_decide":
            doc.custom_manager_note = note
    elif action == "notify":
        _required_text(note, "nội dung thông báo cho khách")
        next_step = "Offer Sent"
    elif action == "reject":
        _required_text(note, "lý do khách không đồng ý")
        doc.custom_customer_feedback = note
        next_step = "Manager Review" if doc.get("custom_complaint_escalated") else "Assessing"
    elif action == "accept":
        next_step = "Closed"
        _required_text(doc.resolution, "phương án xử lý trước khi đóng phiếu")
        doc.custom_customer_feedback = note or "Khách hàng đồng ý phương án."
        doc.resolved_date = now_datetime()
    else:
        frappe.throw("Hành động không hợp lệ.")

    doc.custom_complaint_step = next_step
    doc.ticket_status = STEPS[next_step]
    doc.flags.complaint_transition = True
    doc.save(ignore_permissions=has_complaint_role())
    detail = f"{note}\nPhương án: {resolution}" if action in ("propose", "manager_decide") else note
    if action == "classify":
        detail = f"Ưu tiên: {doc.priority} · Người xử lý: {doc.assigned_to}. {note}"
    if action == "escalate":
        detail = f"{note}\nNgười nhận: {doc.assigned_to}"
    _comment(doc, ACTION_LABELS[action], detail or "Đã xác nhận")
    return get_case(doc.name)
