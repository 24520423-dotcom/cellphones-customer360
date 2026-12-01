import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Button from "../../components/Button";
import { listOpenComplaints } from "../../services/afterSalesService";

const types = ["Warranty", "Return", "Exchange", "Complaint", "Technical Support", "Other"];
const purchaseTypes = ["Warranty", "Return", "Exchange"];
const priorities = ["Low", "Medium", "High", "Urgent"];
const initial = { customer: "", relatedOrder: "", subject: "", description: "", type: "Warranty", priority: "Medium", existingComplaint: "", consultationReference: "" };

export default function AfterSalesForm({ loadCustomers, loadOrders, onSave, onClose, complaintOnly }) {
  const [form, setForm] = useState(() => ({ ...initial, type: complaintOnly ? "Complaint" : initial.type }));
  const [customers, setCustomers] = useState({});
  const [orderResult, setOrderResult] = useState({});
  const [caseResult, setCaseResult] = useState({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const submitLock = useRef(false);
  const { customer } = form;
  const checkingCases = form.type === "Complaint" && customer && caseResult.customer !== customer;
  const caseError = form.type === "Complaint" && caseResult.customer === customer && caseResult.error;
  const needsPurchase = purchaseTypes.includes(form.type);
  const orders = orderResult.customer === customer
    ? orderResult.items?.filter((order) => !needsPurchase || order.status === "Completed")
    : undefined;

  useEffect(() => {
    const controller = new AbortController();
    loadCustomers({ signal: controller.signal }).then(
      (items) => { if (!controller.signal.aborted) setCustomers({ items }); },
      (error) => { if (!controller.signal.aborted) setCustomers({ error: error.message }); },
    );
    return () => controller.abort();
  }, [loadCustomers]);

  useEffect(() => {
    if (!customer) return;
    const controller = new AbortController();
    loadOrders(customer, { signal: controller.signal }).then(
      (items) => { if (!controller.signal.aborted) setOrderResult({ customer, items }); },
      (error) => { if (!controller.signal.aborted) setOrderResult({ customer, error: error.message }); },
    );
    return () => controller.abort();
  }, [customer, loadOrders]);

  useEffect(() => {
    if (!customer || form.type !== "Complaint") return;
    const controller = new AbortController();
    listOpenComplaints(customer, { signal: controller.signal }).then(
      (items) => { if (!controller.signal.aborted) setCaseResult({ customer, items }); },
      (error) => { if (!controller.signal.aborted) setCaseResult({ customer, error: error.message }); },
    );
    return () => controller.abort();
  }, [customer, form.type]);

  function change(key, value) {
    if (key === "customer" || key === "type") setCaseResult({});
    setForm((previous) => ({
      ...previous,
      ...(key === "customer" ? { relatedOrder: "", existingComplaint: "" } : {}),
      ...(key === "type" ? { existingComplaint: "", relatedOrder: "" } : {}),
      [key]: value,
    }));
  }

  async function submit(event) {
    event.preventDefault();
    if (submitLock.current || checkingCases || caseError) return;
    const subject = form.subject.trim();
    const description = form.description.trim();
    if (!customer || !subject || !description) {
      setError("Vui lòng chọn khách hàng và nhập tiêu đề, nội dung.");
      return;
    }
    if (needsPurchase && !form.relatedOrder) {
      setError("Vui lòng chọn đơn hàng đã hoàn tất.");
      return;
    }
    if (form.relatedOrder && !orders?.some(({ id }) => id === form.relatedOrder)) {
      setError("Đơn hàng phải thuộc khách hàng đang chọn.");
      return;
    }

    submitLock.current = true;
    setSaving(true);
    setError("");
    try {
      await onSave({ ...form, subject, description, status: "Open" });
    } catch (error) {
      setError(error.message);
    } finally {
      submitLock.current = false;
      setSaving(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={submit}>
      <fieldset disabled={saving} className="grid gap-4 sm:grid-cols-2">
        <label className="min-w-0 text-sm font-medium">
          Khách hàng
          <select className="crm-input" required disabled={!customers.items} value={customer} onChange={(event) => change("customer", event.target.value)}>
            <option value="">{customers.items ? "Chọn khách hàng" : customers.error ? "Không tải được khách hàng" : "Đang tải khách hàng…"}</option>
            {customers.items?.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          </select>
          {customer && form.type === "Complaint" && <Link className="text-primary hover:underline" to={`/customers/${encodeURIComponent(customer)}`} target="_blank" rel="noopener">Xem Customer 360</Link>}
        </label>
        <label className="min-w-0 text-sm font-medium">
          Đơn hàng liên quan
          <select className="crm-input" required={needsPurchase} disabled={!orders?.length} value={form.relatedOrder} onChange={(event) => change("relatedOrder", event.target.value)}>
            <option value="">{customer && !orders && !orderResult.error ? "Đang tải đơn hàng…" : "Không chọn đơn hàng"}</option>
            {orders?.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium sm:col-span-2">
          Tiêu đề yêu cầu
          <input className="crm-input" required maxLength={140} value={form.subject} onChange={(event) => change("subject", event.target.value)} />
        </label>
        <label className="text-sm font-medium sm:col-span-2">
          Nội dung yêu cầu
          <textarea className="crm-input" required rows={4} value={form.description} onChange={(event) => change("description", event.target.value)} />
        </label>
        {form.type === "Complaint" && (
          <>
            <label className="text-sm font-medium sm:col-span-2">
              Phiếu cùng sự việc đã mở (nếu có)
              <select className="crm-input" value={form.existingComplaint} disabled={Boolean(checkingCases || caseError)} onChange={(event) => change("existingComplaint", event.target.value)}>
                <option value="">{checkingCases ? "Đang kiểm tra phiếu mở…" : "Không có - tạo phiếu mới"}</option>
                {caseResult.customer === customer && caseResult.items?.map((item) => <option key={item.name} value={item.name}>{item.name} - {item.subject}</option>)}
              </select>
              <span className="text-xs text-muted">Chỉ chọn khi chắc chắn đây là cùng một sự việc; hệ thống sẽ bổ sung nội dung vào phiếu cũ.</span>
            </label>
            <label className="text-sm font-medium sm:col-span-2">
              Nội dung tư vấn / cam kết đã tra cứu từ Customer 360
              <textarea className="crm-input" rows={2} value={form.consultationReference} onChange={(event) => change("consultationReference", event.target.value)} />
            </label>
          </>
        )}
        {[["type", "Loại yêu cầu", complaintOnly ? ["Complaint"] : types], ["priority", "Mức ưu tiên", priorities]].map(([key, label, options]) => (
          <label key={key} className="text-sm font-medium">
            {label}
            <select className="crm-input" required value={form[key]} onChange={(event) => change(key, event.target.value)}>
              {options.map((option) => <option key={option}>{option}</option>)}
            </select>
          </label>
        ))}
      </fieldset>
      {(error || caseError || customers.error || (orderResult.customer === customer && orderResult.error)) && (
        <p role="alert" className="text-sm text-primary">{error || caseError || customers.error || orderResult.error}</p>
      )}
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="secondary" disabled={saving} onClick={onClose}>Hủy</Button>
        <Button type="submit" disabled={!customers.items?.length || (needsPurchase && !orders?.length) || Boolean(checkingCases || caseError)} loading={saving}>Lưu yêu cầu</Button>
      </div>
    </form>
  );
}
