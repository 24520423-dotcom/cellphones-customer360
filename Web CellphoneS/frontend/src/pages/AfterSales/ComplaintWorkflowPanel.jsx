import { useEffect, useState } from "react";
import Button from "../../components/Button";
import { applyComplaintAction, getComplaintCase } from "../../services/afterSalesService";

const STAGE_LABELS = {
  "Received": "Mới tiếp nhận",
  "Awaiting Info": "Chờ khách bổ sung",
  "Assessing": "Phân loại / xác minh",
  "Manager Review": "Chờ quản lý quyết định",
  "Ready to Notify": "Chờ thông báo phương án",
  "Offer Sent": "Đã thông báo phương án - chờ khách",
  "Closed": "Đã ghi nhận và đóng phiếu",
};
const NOTE_REQUIRED = new Set(["request_info", "receive_info", "escalate", "propose", "manager_decide", "notify", "reject"]);
const OFFER_REQUIRED = new Set(["propose", "manager_decide"]);
const commentText = (value) => new DOMParser().parseFromString(value || "", "text/html").body.textContent;

export default function ComplaintWorkflowPanel({ ticketId, onChanged }) {
  const [state, setState] = useState(null);
  const [error, setError] = useState("");
  const [action, setAction] = useState("");
  const [note, setNote] = useState("");
  const [resolution, setResolution] = useState("");
  const [assignee, setAssignee] = useState("");
  const [priority, setPriority] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    getComplaintCase(ticketId, { signal: controller.signal }).then(
      (data) => { if (!controller.signal.aborted) { setState(data); setPriority(data.priority || "Medium"); } },
      (e) => { if (!controller.signal.aborted) setError(e.message); },
    );
    return () => controller.abort();
  }, [ticketId]);

  async function submit(e) {
    e.preventDefault();
    if (!action || busy) return;
    if (NOTE_REQUIRED.has(action) && !note.trim()) { setError("Hãy nhập ghi chú bắt buộc."); return; }
    if (OFFER_REQUIRED.has(action) && !resolution.trim()) { setError("Hãy nhập phương án xử lý."); return; }
    setBusy(true);
    setError("");
    try {
      const data = await applyComplaintAction(ticketId, action, {
        note, resolution, assigned_to: assignee || null, priority: action === "classify" ? priority : null,
      });
      setState(data);
      setAction(""); setNote(""); setResolution(""); setAssignee("");
      await onChanged?.();
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  return (
    <section className="rounded-lg border p-4 space-y-4" aria-label="Quy trình BPMN khiếu nại">
      <h2 className="text-lg font-semibold">Quy trình khiếu nại trải nghiệm phục vụ (BPMN)</h2>
      {!state && !error && <p className="text-sm text-muted">Đang tải trạng thái quy trình…</p>}
      {state && (
        <>
          <p className="text-sm"><strong>Bước hiện tại:</strong> {STAGE_LABELS[state.step] || state.step}</p>
          <p className="text-sm"><strong>Phụ trách:</strong> {state.assigned_to || "Chưa phân công"}</p>
          {state.resolution && <p className="text-sm whitespace-pre-wrap"><strong>Phương án:</strong> {state.resolution}</p>}
          {state.actions.length > 0 && (
            <form className="space-y-3" onSubmit={submit}>
              <label className="block text-sm font-medium">Hành động
                <select className="crm-input" value={action} required onChange={(e) => setAction(e.target.value)}>
                  <option value="">Chọn bước xử lý…</option>
                  {state.actions.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
                </select>
              </label>
              {action === "classify" && (
                <label className="block text-sm font-medium">Mức độ
                  <select className="crm-input" value={priority} onChange={(e) => setPriority(e.target.value)}>
                    {["Low", "Medium", "High", "Urgent"].map((p) => <option key={p} value={p}>{p}</option>)}
                  </select>
                </label>
              )}
              {["classify", "escalate"].includes(action) && (
                <label className="block text-sm font-medium">{action === "escalate" ? "Email quản lý nhận phiếu" : "Email người xử lý (mặc định là bạn)"}
                  <input className="crm-input" type="email" required={action === "escalate"} value={assignee} onChange={(e) => setAssignee(e.target.value)} placeholder="user@example.com" />
                </label>
              )}
              {OFFER_REQUIRED.has(action) && (
                <label className="block text-sm font-medium">Phương án đề xuất
                  <textarea className="crm-input" required rows={3} value={resolution} onChange={(e) => setResolution(e.target.value)} />
                </label>
              )}
              {action && (
                <label className="block text-sm font-medium">Ghi chú {NOTE_REQUIRED.has(action) ? "(bắt buộc)" : "(không bắt buộc)"}
                  <textarea className="crm-input" rows={3} required={NOTE_REQUIRED.has(action)} value={note} onChange={(e) => setNote(e.target.value)} />
                </label>
              )}
              <Button type="submit" disabled={!action || busy} loading={busy}>Xác nhận xử lý</Button>
            </form>
          )}
          <div className="space-y-2">
            <h3 className="font-semibold text-sm">Lịch sử xử lý BPMN</h3>
            {state.history.length === 0 && <p className="text-sm text-muted">Chưa có nhật ký.</p>}
            <ul className="space-y-2 text-sm">
              {state.history.map((h) => (
                <li key={h.name} className="whitespace-pre-wrap rounded bg-gray-50 p-2">
                  <span className="text-muted">{h.creation} · {h.owner}: </span>{commentText(h.content)}
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
      {error && <p role="alert" className="text-sm text-primary">{error}</p>}
    </section>
  );
}
