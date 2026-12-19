import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, ArrowRight, Check, ChevronRight, Filter, PackageCheck, Search, ShieldCheck, Sparkles, Trash2, X } from "lucide-react";
import { usePromiseKeeper, type Commitment } from "../context/PromiseKeeperContext";

function defaultDeadlineInput(daysAhead = 7, hour = 18) {
  const date = new Date();
  date.setDate(date.getDate() + daysAhead);
  date.setHours(hour, 0, 0, 0);
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function StatusBadge({ status }: { status: string }) {
  return <span className={`status-badge status-badge--${status.replace(/ /g, "-").toLowerCase()}`}>{status}</span>;
}

function PageTitle({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description?: string; action?: React.ReactNode }) {
  return (
    <div className="page-title">
      <div>
        {eyebrow && <p>{eyebrow}</p>}
        <h2>{title}</h2>
        {description && <span>{description}</span>}
      </div>
      {action}
    </div>
  );
}

export function DashboardPage() {
  const { commitments, memories, activities, customers, tickets, analyticsOverview } = usePromiseKeeper();
  const [filter, setFilter] = useState("All");
  const visibleCommitments = commitments.filter((item) => filter === "All" || item.department === filter);
  const fulfilled = filter === "All" && analyticsOverview ? analyticsOverview.fulfilled : visibleCommitments.filter((item) => item.status === "Fulfilled").length;
  const pending = filter === "All" && analyticsOverview ? analyticsOverview.pending : visibleCommitments.filter((item) => item.status === "Pending").length;
  const overdue = filter === "All" && analyticsOverview ? analyticsOverview.overdue : visibleCommitments.filter((item) => item.status === "Overdue").length;
  const failed = filter === "All" && analyticsOverview ? analyticsOverview.failed : visibleCommitments.filter((item) => item.status === "Failed").length;
  const totalCount = filter === "All" && analyticsOverview ? analyticsOverview.totalCommitments : visibleCommitments.length;
  const successRate = filter === "All" && analyticsOverview ? analyticsOverview.successRate : (visibleCommitments.length ? Math.round((fulfilled / visibleCommitments.length) * 100) : 0);
  const activeTickets = filter === "All" && analyticsOverview ? analyticsOverview.activeTickets : tickets.filter((ticket) => ticket.status !== "Resolved").length;
  const totalComplaints = tickets.length;
  const verifiedCommitments = visibleCommitments.filter((item) => item.evidenceStatus.toLowerCase() === "verified").length;
  const verificationRate = visibleCommitments.length ? Math.round((verifiedCommitments / visibleCommitments.length) * 100) : 0;
  const statusCounts = ["Fulfilled", "Pending", "In Progress", "Failed", "Overdue", "Insufficient Evidence"].map((status) => ({
    status,
    count: visibleCommitments.filter((item) => item.status === status).length,
  }));
  const departments = ["Logistics", "Customer Care", "Billing"].map((department) => {
    const items = commitments.filter((item) => item.department === department);
    const passed = items.filter((item) => item.status === "Fulfilled").length;
    return { department, rate: items.length ? Math.round((passed / items.length) * 100) : 0, count: items.length };
  });

  return (
    <div className="screen-stack">
      <PageTitle
        eyebrow="Operations Overview"
        title="PromiseKeeper Workspace"
        description="Live commitment accountability, customer support, and operational memory metrics."
        action={
          <div className="dashboard-filter">
            <select value={filter} onChange={(event) => setFilter(event.target.value)}>
              <option>All</option>
              <option>Logistics</option>
              <option>Customer Care</option>
              <option>Billing</option>
            </select>
          </div>
        }
      />
      <section className="kpi-grid">
        <article className="kpi-card"><span>Total complaints</span><strong>{totalComplaints}</strong><small><b>{activeTickets} active</b> tickets</small></article>
        <article className="kpi-card"><span>Active commitments</span><strong>{totalCount}</strong><small><b>{pending} pending</b> · {overdue} overdue</small></article>
        <article className="kpi-card"><span>Commitment success</span><strong>{successRate}%</strong><small><b>{fulfilled} fulfilled</b> of {totalCount}</small></article>
        <article className="kpi-card"><span>Verification coverage</span><strong>{verificationRate}%</strong><small><b>{verifiedCommitments} verified</b> commitments</small></article>
        <article className="kpi-card"><span>Failed commitments</span><strong>{failed}</strong><small><b>{activeTickets} active</b> tickets</small></article>
        <article className="kpi-card"><span>Operational memories</span><strong>{analyticsOverview ? analyticsOverview.memoryCount : memories.length}</strong><small><b>{memories.filter((memory) => memory.outcome === "Successful").length} successful</b> patterns</small></article>
      </section>
      <section className="dashboard-grid">
        <article className="surface-panel performance-panel">
          <div className="panel-heading"><div><span>COMMITMENT STATUS DISTRIBUTION</span><h3>Current outcome mix</h3></div><span>Connected records</span></div>
          <div className="status-distribution">
            {statusCounts.map((item) => (
              <div key={item.status}>
                <div><span>{item.status}</span><strong>{item.count}</strong></div>
                <div className="progress-track"><i style={{ width: `${visibleCommitments.length ? (item.count / visibleCommitments.length) * 100 : 0}%`, background: item.status === "Failed" || item.status === "Overdue" ? "#B3402F" : "#8A5A2B" }} /></div>
              </div>
            ))}
          </div>
        </article>
        <article className="surface-panel">
          <div className="panel-heading"><div><span>RECENT ACTIVITY</span><h3>Workspace updates</h3></div></div>
          <div className="activity-list">
            {activities.length ? activities.slice(0, 6).map((item) => (
              <div className="activity-row" key={item.id}>
                <span className={`activity-icon activity-icon--${item.tone}`}>{item.tone === "red" ? <AlertTriangle /> : item.tone === "green" ? <Check /> : <Sparkles />}</span>
                <div><strong>{item.title}</strong><p>{item.detail}</p></div>
                <time>{item.time}</time>
              </div>
            )) : <p className="empty-copy">No workspace activities recorded yet.</p>}
          </div>
        </article>
      </section>
      <section className="dashboard-bottom">
        <article className="surface-panel">
          <div className="panel-heading"><div><span>ATTENTION</span><h3>Overdue and at-risk commitments</h3></div><span className="count-chip">{overdue + pending}</span></div>
          <div className="attention-list">
            {visibleCommitments.filter((item) => item.status === "Overdue" || item.status === "Pending").slice(0, 5).map((item) => (
              <div className="attention-row" key={item.id}>
                <div className="avatar avatar--brown">{customers.find((customer) => customer.id === item.customerId)?.initials || "PK"}</div>
                <div><strong>{customers.find((customer) => customer.id === item.customerId)?.name || item.customerId}</strong><p>{item.orderId} · {item.department}</p></div>
                <StatusBadge status={item.status} />
              </div>
            ))}
          </div>
        </article>
        <article className="surface-panel">
          <div className="panel-heading"><div><span>DEPARTMENT PERFORMANCE</span><h3>Verified fulfillment rate</h3></div></div>
          <div className="department-list">
            {departments.map((item) => (
              <div className="department-row" key={item.department}>
                <div><span>{item.department}</span><strong>{item.rate}% · {item.count} cases</strong></div>
                <div className="progress-track"><i style={{ width: `${item.rate}%`, background: item.department === "Billing" ? "#C6A15B" : "#5A3418" }} /></div>
              </div>
            ))}
          </div>
        </article>
      </section>
    </div>
  );
}

export function SupportPage() {
  const {
    customers, orders, tickets, messages, memories,
    selectedCustomerId, setSelectedCustomerId,
    createCommitment, addActivity, addMessage, addTicket,
    loadTicketMessages, draftAISupportReply,
  } = usePromiseKeeper();

  const [query, setQuery] = useState("");
  const [reply, setReply] = useState("");
  const [modal, setModal] = useState(false);
  const [ticketModal, setTicketModal] = useState(false);
  const [ticketDescription, setTicketDescription] = useState("");
  const [ticketCategory, setTicketCategory] = useState("Delivery Delay");
  const [draft, setDraft] = useState("Offer a replacement from another warehouse");
  const [owner, setOwner] = useState("Dev Patel");
  const [department, setDepartment] = useState("Logistics");
  const [deadline, setDeadline] = useState(() => defaultDeadlineInput(7, 18));
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState("");
  const [aiSuggestion, setAiSuggestion] = useState("");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const customer = customers.find((item) => item.id === selectedCustomerId) ?? customers[0];
  const ticket = customer ? (tickets.find((item) => item.customerId === customer.id) ?? tickets[0]) : undefined;
  const order = customer ? (orders.find((item) => item.id === ticket?.orderId) ?? orders.find((item) => item.customerId === customer.id) ?? orders[0]) : undefined;
  const conversation = ticket ? messages.filter((item) => item.ticketId === ticket.id) : [];
  const relatedMemories = ticket ? memories.filter((memory) => memory.category === ticket.category).slice(0, 2) : [];
  const filtered = customers.filter((item) => item.name.toLowerCase().includes(query.toLowerCase()));

  useEffect(() => {
    if (ticket?.id) {
      void loadTicketMessages(ticket.id).catch(() => {});
    }
  }, [ticket?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!customer) {
    return (
      <div className="empty-screen">
        <h2>No customers found</h2>
        <p>Create or seed customer records to use the support workspace.</p>
      </div>
    );
  }

  const saveCommitment = async (event: FormEvent) => {
    event.preventDefault();
    setFormError("");
    if (draft.trim().length < 3) {
      setFormError("Promise description must be at least 3 characters.");
      return;
    }
    if (!order) {
      setFormError("No linked order found for this customer.");
      return;
    }
    setSubmitting(true);
    try {
      await createCommitment({
        customerId: customer.id,
        orderId: order.id,
        ticketId: ticket?.id,
        promise: draft.trim(),
        owner,
        department,
        deadline: new Date(deadline).toLocaleString("en-US", { month: "short", day: "2-digit", year: "numeric", hour: "numeric", minute: "2-digit" }),
      });
      setModal(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save commitment.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSendReply = async () => {
    if (!ticket || !reply.trim()) return;
    setFormError("");
    setSubmitting(true);
    try {
      await addMessage(ticket.id, reply.trim());
      setReply("");
      await addActivity({ title: "Support reply added", detail: `${ticket.id} · ${customer.name}`, time: "Just now", tone: "brown" });
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not send message.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDraftAI = async () => {
    const promptMsg = reply.trim() || [...conversation].reverse().find((m) => m.sender === "customer")?.text || ticket?.description || "Please check my latest order and promise status.";
    setAiError("");
    setAiLoading(true);
    try {
      const responseText = await draftAISupportReply(customer.id, promptMsg);
      setAiSuggestion(responseText);
      setReply(responseText);
    } catch (err) {
      setAiError(err instanceof Error ? err.message : "AI support service unavailable.");
    } finally {
      setAiLoading(false);
    }
  };

  return (
    <div className="support-layout">
      <aside className="customer-rail">
        <div className="rail-search"><Search size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search customers" /></div>
        <div className="rail-heading"><span>Customers</span><button className="text-button" onClick={() => { setFormError(""); setTicketModal(true); }}>New ticket</button></div>
        <div className="customer-list">
          {filtered.map((item) => (
            <button key={item.id} className={`customer-row ${item.id === customer.id ? "active" : ""}`} onClick={() => { setAiError(""); setAiSuggestion(""); setSelectedCustomerId(item.id); }}>
              <span className={`avatar avatar--${item.avatarTone}`}>{item.initials}</span>
              <div><strong>{item.name}</strong><p>{item.id} · {item.segment}</p></div>
              <ChevronRight size={15} />
            </button>
          ))}
        </div>
      </aside>
      <main className="conversation">
        <header>
          <div><span className="conversation-status"><i /> {ticket ? `${ticket.status} · ${ticket.id}` : "No active ticket"}</span><h2>{customer.name}</h2></div>
          <button className="secondary-button" disabled={aiLoading} onClick={() => void handleDraftAI()}>
            <Sparkles size={15} /> {aiLoading ? "Drafting…" : "Draft AI reply"}
          </button>
        </header>
        <div className="conversation-body">
          {conversation.length ? conversation.map((message) => (
            <div key={message.id} className={`message message--${message.sender}`}>
              <span className={`avatar avatar--${message.sender === "customer" ? customer.avatarTone : "brown"}`}>{message.sender === "customer" ? customer.initials : "MP"}</span>
              <div><strong>{message.sender === "customer" ? customer.name : "PromiseKeeper Assistant"}</strong><p>{message.text}</p><time>{message.time}</time></div>
            </div>
          )) : <div className="empty-copy">No messages are recorded for this ticket yet.</div>}
        </div>
        {aiError && <p className="login-error" style={{ padding: "0 1rem" }}>{aiError}</p>}
        {formError && <p className="login-error" style={{ padding: "0 1rem" }}>{formError}</p>}
        <div className="composer">
          <input aria-label="Message" value={reply} onChange={(event) => setReply(event.target.value)} placeholder="Write a reply…" />
          <button disabled={!ticket || !reply.trim() || submitting} onClick={() => void handleSendReply()}><ArrowRight size={18} /></button>
        </div>
      </main>
      <aside className="support-detail">
        <section>
          <span className="detail-label">CUSTOMER</span>
          <div className="profile-mini"><span className={`avatar avatar--${customer.avatarTone}`}>{customer.initials}</span><div><strong>{customer.name}</strong><p>{customer.email}</p></div></div>
          <dl><div><dt>Customer ID</dt><dd>{customer.id}</dd></div><div><dt>Segment</dt><dd>{customer.segment}</dd></div><div><dt>Risk</dt><dd><StatusBadge status={customer.risk} /></dd></div></dl>
        </section>
        <section>
          <span className="detail-label">RELATED ORDER</span>
          {order ? (
            <div className="order-mini"><PackageCheck size={18} /><div><strong>{order.id}</strong><p>{order.items.join(" · ")}</p><small>${order.total}.00 · {order.status}</small></div></div>
          ) : <p className="empty-copy">No orders linked to this customer.</p>}
        </section>
        <section className="recommendation">
          <div className="recommendation-title"><Sparkles size={16} /><strong>AI recommendation</strong></div>
          <p>{aiSuggestion ? aiSuggestion : relatedMemories[0] ? <><b>{relatedMemories[0].relevance}% relevant:</b> {relatedMemories[0].lesson}</> : "Use Draft AI reply or review recalled memories before creating a promise."}</p>
          <button onClick={() => { setFormError(""); setModal(true); }} className="primary-button">Create commitment <ArrowRight size={15} /></button>
        </section>
      </aside>
      {ticketModal && (
        <div className="modal-backdrop" onClick={() => setTicketModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-heading"><div><span>NEW SUPPORT TICKET</span><h3>Create complaint</h3></div><button className="icon-button" onClick={() => setTicketModal(false)}><X size={18} /></button></div>
            <form
              className="form-grid"
              onSubmit={(event) => {
                event.preventDefault();
                setFormError("");
                if (ticketDescription.trim().length < 3) {
                  setFormError("Complaint description must be at least 3 characters.");
                  return;
                }
                setSubmitting(true);
                void (async () => {
                  try {
                    const created = await addTicket({
                      customerId: customer.id,
                      orderId: order?.id || "",
                      category: ticketCategory,
                      description: ticketDescription.trim(),
                      priority: "Medium",
                      employee: "Maya Lopez",
                      department: ticketCategory === "Refund" ? "Billing" : "Customer Care",
                      created: "Just now",
                      status: "Open",
                    });
                    await addMessage(created.id, ticketDescription.trim());
                    setTicketModal(false);
                    setTicketDescription("");
                  } catch (err) {
                    setFormError(err instanceof Error ? err.message : "Unable to create ticket.");
                  } finally {
                    setSubmitting(false);
                  }
                })();
              }}
            >
              <label>Complaint category<select value={ticketCategory} onChange={(e) => setTicketCategory(e.target.value)}><option>Delivery Delay</option><option>Refund</option><option>Replacement</option><option>Tracking</option><option>Product Support</option></select></label>
              <label>Description<textarea value={ticketDescription} onChange={(e) => setTicketDescription(e.target.value)} placeholder="Describe the customer complaint (min 3 characters)" required minLength={3} /></label>
              {formError && <p className="login-error">{formError}</p>}
              <button type="submit" disabled={submitting} className="primary-button">{submitting ? "Creating…" : "Create ticket"}</button>
            </form>
          </div>
        </div>
      )}
      {modal && (
        <div className="modal-backdrop" onClick={() => setModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-heading"><div><span>NEW COMMITMENT</span><h3>Create a promise</h3></div><button className="icon-button" onClick={() => setModal(false)}><X size={18} /></button></div>
            <form className="form-grid" onSubmit={(e) => void saveCommitment(e)}>
              <label>Promise<textarea value={draft} onChange={(e) => setDraft(e.target.value)} required minLength={3} /></label>
              <div className="form-two">
                <label>Owner<select value={owner} onChange={(e) => setOwner(e.target.value)}><option>Dev Patel</option><option>Maya Lopez</option><option>Jordan Lee</option></select></label>
                <label>Department<select value={department} onChange={(e) => setDepartment(e.target.value)}><option>Logistics</option><option>Customer Care</option><option>Billing</option></select></label>
              </div>
              <label>Deadline<input value={deadline} onChange={(e) => setDeadline(e.target.value)} type="datetime-local" required /></label>
              {formError && <p className="login-error">{formError}</p>}
              <div className="notice"><ShieldCheck size={16} /> Saving creates a Pending commitment requiring evidence verification.</div>
              <button className="primary-button" disabled={submitting} type="submit">{submitting ? "Saving…" : "Save as Pending"}</button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export function CustomerProfilesPage() {
  const { customers, orders, commitments, memories, selectedCustomerId, setSelectedCustomerId, tickets } = usePromiseKeeper();
  const navigate = useNavigate();
  const [selected, setSelected] = useState(selectedCustomerId);
  const [query, setQuery] = useState("");
  const customer = customers.find((c) => c.id === selected) ?? customers[0];
  const filtered = customers.filter((c) => `${c.name} ${c.id}`.toLowerCase().includes(query.toLowerCase()));

  if (!customer) {
    return <div className="empty-screen"><h2>No customer profiles available</h2><p>Create or seed customers to inspect profiles.</p></div>;
  }

  const customerOrders = orders.filter((o) => o.customerId === customer.id);
  const customerCommitments = commitments.filter((c) => c.customerId === customer.id);
  const customerMemories = memories.filter((m) => m.customerId === customer.id);
  const customerTickets = tickets.filter((t) => t.customerId === customer.id);

  return (
    <div className="screen-stack">
      <PageTitle eyebrow="Customer Profiles" title="Customer history" description="One connected view of orders, complaints, commitments, and memories." />
      <div className="profile-layout">
        <aside className="profile-selector">
          <label>Search customer</label>
          <div className="rail-search"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Name or ID" /></div>
          {filtered.map((c) => (
            <button key={c.id} onClick={() => { setSelected(c.id); setSelectedCustomerId(c.id); }} className={c.id === customer.id ? "active" : ""}>
              <span className={`avatar avatar--${c.avatarTone}`}>{c.initials}</span>
              <div><strong>{c.name}</strong><small>{c.id}</small></div>
            </button>
          ))}
        </aside>
        <section className="profile-main">
          <article className="profile-hero">
            <span className={`avatar avatar--${customer.avatarTone} avatar--large`}>{customer.initials}</span>
            <div><StatusBadge status={customer.segment} /><h3>{customer.name}</h3><p>{customer.email} · {customer.phone}</p></div>
            <button className="soft-button" onClick={() => navigate("/support")}>View support</button>
          </article>
          <div className="profile-facts">
            <div><span>Customer since</span><strong>{customer.registrationDate || "N/A"}</strong></div>
            <div><span>Location</span><strong>{customer.location}</strong></div>
            <div><span>Risk</span><strong>{customer.risk}</strong></div>
            <div><span>Lifetime orders</span><strong>{customerOrders.length}</strong></div>
          </div>
          <article className="surface-panel">
            <div className="panel-heading"><div><span>ORDERS</span><h3>{customerOrders.length} related orders</h3></div></div>
            <div className="compact-table">
              {customerOrders.length ? customerOrders.map((o) => <div key={o.id}><strong>{o.id}</strong><span>{o.items.join(", ")}</span><StatusBadge status={o.status} /><b>${o.total}</b></div>) : <p className="empty-copy">No orders recorded.</p>}
            </div>
          </article>
          <div className="profile-columns">
            <article className="surface-panel">
              <div className="panel-heading"><span>COMPLAINTS & COMMITMENTS</span></div>
              {customerTickets.map((t) => <div className="history-row" key={t.id}><div><strong>{t.id} · {t.category}</strong><p>{t.description}</p></div><StatusBadge status={t.status} /></div>)}
              {customerCommitments.map((c) => <div className="history-row" key={c.id}><div><strong>{c.id}</strong><p>{c.promise}</p></div><StatusBadge status={c.status} /></div>)}
              {!customerTickets.length && !customerCommitments.length && <p className="empty-copy">No complaints or commitments recorded.</p>}
            </article>
            <article className="surface-panel">
              <div className="panel-heading"><span>MEMORY HISTORY</span></div>
              {customerMemories.length ? customerMemories.map((m) => <div className="history-row" key={m.id}><div><strong>{m.issue}</strong><p>{m.lesson}</p></div><b>{m.relevance}%</b></div>) : <p className="empty-copy">No retained memories for this customer.</p>}
            </article>
          </div>
        </section>
      </div>
    </div>
  );
}

export function OrdersPage() {
  const { orders, customers, updateOrder, createRefundRequest } = usePromiseKeeper();
  const [selectedId, setSelectedId] = useState(orders[0]?.id || "");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [refundReason, setRefundReason] = useState("Customer requested refund due to delivery delay.");
  const [confirmAction, setConfirmAction] = useState<"Refund" | "Replacement" | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const selected = orders.find((o) => o.id === selectedId) ?? orders[0];

  if (!selected) {
    return <div className="empty-screen"><h2>No orders available</h2><p>No order records exist in the workspace.</p></div>;
  }

  const customer = customers.find((c) => c.id === selected.customerId);
  const visibleOrders = orders.filter(
    (order) =>
      (statusFilter === "All" || order.status === statusFilter) &&
      (order.id.toLowerCase().includes(query.toLowerCase()) ||
        customers.find((c) => c.id === order.customerId)?.name.toLowerCase().includes(query.toLowerCase())),
  );

  const handleConfirm = async () => {
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      if (confirmAction === "Refund") {
        if (refundReason.trim().length < 3) {
          setError("Refund reason must be at least 3 characters.");
          setSubmitting(false);
          return;
        }
        await createRefundRequest(selected.customerId, selected.id, Math.max(selected.total, 1), refundReason.trim());
        setNotice(`Refund request recorded in backend for ${selected.id}.`);
      } else if (confirmAction === "Replacement") {
        await updateOrder(selected.id, { replacementStatus: "Requested" });
        setNotice(`Replacement request recorded for ${selected.id}.`);
      }
      setConfirmAction(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to process order update.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="screen-stack">
      <PageTitle eyebrow="Orders & Refunds" title="Orders" description="Order records, refund requests, and fulfillment status." action={<button className="soft-button"><Filter size={15} /> Filter</button>} />
      <div className="orders-layout">
        <article className="surface-panel order-table">
          <div className="table-toolbar">
            <div className="rail-search"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search orders or customers" /></div>
            <select className="inline-select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option>All</option><option>Delayed</option><option>In Transit</option><option>Delivered</option><option>Refunded</option><option>processing</option><option>shipped</option>
            </select>
            <span>{visibleOrders.length} records</span>
          </div>
          <div className="data-table">
            <div className="table-row table-head"><span>Order</span><span>Customer</span><span>Date</span><span>Total</span><span>Status</span></div>
            {visibleOrders.map((order) => (
              <button key={order.id} className={`table-row ${selected.id === order.id ? "active" : ""}`} onClick={() => setSelectedId(order.id)}>
                <strong>{order.id}</strong><span>{customers.find((c) => c.id === order.customerId)?.name || order.customerId}</span><span>{order.date}</span><strong>${order.total}</strong><StatusBadge status={order.status} />
              </button>
            ))}
          </div>
        </article>
        <aside className="order-detail">
          <span className="detail-label">ORDER DETAIL</span><h3>{selected.id}</h3><p>{selected.items.join(", ")}</p>
          <div className="detail-amount"><span>Total</span><strong>${selected.total.toFixed(2)}</strong></div>
          <dl>
            <div><dt>Customer</dt><dd>{customer?.name || selected.customerId}</dd></div>
            <div><dt>Placed</dt><dd>{selected.date}</dd></div>
            <div><dt>Expected</dt><dd>{selected.expectedDelivery || "TBD"}</dd></div>
            <div><dt>Payment</dt><dd>{selected.paymentStatus}</dd></div>
            <div><dt>Refund</dt><dd>{selected.refundStatus}</dd></div>
            <div><dt>Replacement</dt><dd>{selected.replacementStatus}</dd></div>
            <div><dt>Tracking</dt><dd>{selected.tracking || "Unavailable"}</dd></div>
          </dl>
          <div className="delivery-timeline">
            <strong>Delivery timeline</strong>
            <div><i className="done" /><span><b>Order confirmed</b><small>{selected.date}</small></span></div>
            <div><i className="done" /><span><b>Carrier handoff</b><small>{selected.expectedDelivery || "Scheduled"}</small></span></div>
            <div><i className="current" /><span><b>{selected.status}</b><small>Authoritative DB state</small></span></div>
          </div>
          <button className="primary-button" onClick={() => { setError(""); setConfirmAction("Refund"); }}>Request refund</button>
          <button className="secondary-button" onClick={() => { setError(""); setConfirmAction("Replacement"); }}>Request replacement</button>
          {notice && <div className="notice"><ShieldCheck size={15} />{notice}</div>}
          {error && <p className="login-error">{error}</p>}
        </aside>
      </div>
      {confirmAction && (
        <div className="modal-backdrop" onClick={() => setConfirmAction(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-heading"><div><span>CONFIRM ACTION</span><h3>{confirmAction} request</h3></div></div>
            <p className="detail-promise">Record a {confirmAction.toLowerCase()} request for order {selected.id} in the backend database.</p>
            {confirmAction === "Refund" && (
              <label style={{ display: "grid", gap: "0.4rem", marginBottom: "1rem" }}>
                Refund reason
                <textarea value={refundReason} onChange={(e) => setRefundReason(e.target.value)} minLength={3} required />
              </label>
            )}
            {error && <p className="login-error">{error}</p>}
            <div className="form-two">
              <button className="secondary-button" onClick={() => setConfirmAction(null)}>Cancel</button>
              <button className="primary-button" disabled={submitting} onClick={() => void handleConfirm()}>
                {submitting ? "Saving…" : "Confirm"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function CommitmentsPage() {
  const { commitments, customers, orders, createCommitment, updateCommitment, deleteCommitment, verifyCommitment, verifyCommitmentEvidence } = usePromiseKeeper();
  const [selectedId, setSelectedId] = useState<string>(commitments[0]?.id || "");
  const [modal, setModal] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [draft, setDraft] = useState("");
  const [owner, setOwner] = useState("Dev Patel");
  const [department, setDepartment] = useState("Customer Care");
  const [deadline, setDeadline] = useState(() => defaultDeadlineInput(8, 12));
  const [customerId, setCustomerId] = useState(customers[0]?.id || "C-1042");
  const [orderId, setOrderId] = useState(orders[0]?.id || "ORD-88213");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [evidenceSource, setEvidenceSource] = useState("Carrier verification record");
  const [actionError, setActionError] = useState("");
  const [actionNotice, setActionNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const selected: Commitment | undefined = commitments.find((c) => c.id === selectedId) ?? commitments[0];
  useEffect(() => {
    if (!selected && commitments[0]) setSelectedId(commitments[0].id);
  }, [commitments, selected]);

  const visibleCommitments = commitments
    .filter(
      (c) =>
        (statusFilter === "All" || c.status === statusFilter) &&
        (c.id.toLowerCase().includes(query.toLowerCase()) ||
          c.promise.toLowerCase().includes(query.toLowerCase()) ||
          (customers.find((x) => x.id === c.customerId)?.name.toLowerCase().includes(query.toLowerCase()) ?? false)),
    )
    .sort((a, b) => (a.deadlineDate ?? Number.MAX_SAFE_INTEGER) - (b.deadlineDate ?? Number.MAX_SAFE_INTEGER));

  const create = async (event: FormEvent) => {
    event.preventDefault();
    setActionError("");
    if (draft.trim().length < 3) {
      setActionError("Promise description must be at least 3 characters.");
      return;
    }
    setSubmitting(true);
    try {
      const item = await createCommitment({
        customerId,
        orderId,
        promise: draft.trim(),
        owner,
        department,
        deadline: new Date(deadline).toLocaleString("en-US", { month: "short", day: "2-digit", year: "numeric", hour: "numeric", minute: "2-digit" }),
      });
      setSelectedId(item.id);
      setDraft("");
      setModal(false);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not create commitment.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="screen-stack">
      <PageTitle
        eyebrow="Commitment Management"
        title="Commitments"
        description="Every promise has an owner, deadline, and verifiable outcome."
        action={<button className="primary-button" onClick={() => { setActionError(""); setModal(true); }}><Sparkles size={16} /> New commitment</button>}
      />
      {actionNotice && <div className="notice"><ShieldCheck size={15} />{actionNotice}</div>}
      {actionError && <p className="login-error">{actionError}</p>}
      <div className="commitments-layout">
        <article className="surface-panel commitments-table">
          <div className="table-toolbar">
            <div className="rail-search"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search commitments" /></div>
            <select className="inline-select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option>All</option><option>Pending</option><option>In Progress</option><option>Fulfilled</option><option>Failed</option><option>Overdue</option><option>Insufficient Evidence</option>
            </select>
          </div>
          <div className="data-table commitment-grid">
            <div className="table-row table-head"><span>Commitment</span><span>Customer</span><span>Owner</span><span>Deadline</span><span>Status</span></div>
            {visibleCommitments.map((c) => (
              <button key={c.id} className={`table-row ${selected?.id === c.id ? "active" : ""}`} onClick={() => { setActionError(""); setActionNotice(""); setSelectedId(c.id); }}>
                <strong>{c.id}</strong><span>{customers.find((x) => x.id === c.customerId)?.name || c.customerId}</span><span>{c.owner}</span><span>{c.deadline}</span><StatusBadge status={c.status} />
              </button>
            ))}
          </div>
        </article>
        {selected ? (
          <aside className="commitment-detail">
            <span className="detail-label">COMMITMENT DETAIL</span>
            <div className="detail-title">
              <h3>{selected.id}</h3>
              <div className="detail-actions">
                <button className="text-button" onClick={() => { setEditMode(!editMode); setDraft(selected.promise); setOwner(selected.owner); setDepartment(selected.department); }}>{editMode ? "Close" : "Edit"}</button>
                <StatusBadge status={selected.status} />
              </div>
            </div>
            {editMode && selected.status !== "Fulfilled" && selected.status !== "Failed" && (
              <div className="form-grid edit-commitment">
                <label>Promise<textarea value={draft} onChange={(e) => setDraft(e.target.value)} /></label>
                <div className="form-two">
                  <label>Owner<select value={owner} onChange={(e) => setOwner(e.target.value)}><option>Dev Patel</option><option>Maya Lopez</option><option>Jordan Lee</option></select></label>
                  <label>Department<select value={department} onChange={(e) => setDepartment(e.target.value)}><option>Customer Care</option><option>Logistics</option><option>Billing</option></select></label>
                </div>
                <label>Deadline<input type="datetime-local" value={deadline} onChange={(e) => setDeadline(e.target.value)} /></label>
                <button
                  className="secondary-button"
                  disabled={submitting}
                  onClick={() => void (async () => {
                    setActionError("");
                    setSubmitting(true);
                    try {
                      await updateCommitment(selected.id, { promise: draft.trim(), owner, department, deadline: new Date(deadline).toLocaleString("en-US", { month: "short", day: "2-digit", year: "numeric", hour: "numeric", minute: "2-digit" }) });
                      setEditMode(false);
                      setActionNotice(`Updated ${selected.id}.`);
                    } catch (err) {
                      setActionError(err instanceof Error ? err.message : "Update failed.");
                    } finally {
                      setSubmitting(false);
                    }
                  })()}
                >
                  Save changes
                </button>
              </div>
            )}
            <p className="detail-promise">{selected.promise}</p>
            <dl>
              <div><dt>Customer</dt><dd>{customers.find((c) => c.id === selected.customerId)?.name || selected.customerId}</dd></div>
              <div><dt>Department</dt><dd>{selected.department}</dd></div>
              <div><dt>Owner</dt><dd>{selected.owner}</dd></div>
              <div><dt>Deadline</dt><dd>{selected.deadline}</dd></div>
            </dl>
            <section className="evidence-section"><span className="detail-label">VERIFICATION EVIDENCE</span><p>{selected.evidence || "Not verified yet."}</p>{selected.verifiedAt && <small>Checked {selected.verifiedAt}</small>}</section>
            {selected.status === "Pending" && (
              <div className="verify-actions">
                <label className="evidence-source-label">
                  Evidence source
                  <select value={evidenceSource} onChange={(e) => setEvidenceSource(e.target.value)}>
                    <option>Carrier verification record</option><option>Billing ledger record</option><option>Support delivery record</option><option>Incomplete evidence source</option>
                  </select>
                </label>
                <button disabled={submitting} onClick={() => void verifyCommitment(selected.id, "Fulfilled", `Verified via ${evidenceSource}: completed by deadline.`).then(() => setActionNotice(`${selected.id} marked Fulfilled.`)).catch((e) => setActionError(e.message))} className="secondary-button"><Check size={15} /> Fulfilled</button>
                <button disabled={submitting} onClick={() => void verifyCommitment(selected.id, "Failed", `Verified via ${evidenceSource}: not completed by deadline.`).then(() => setActionNotice(`${selected.id} marked Failed.`)).catch((e) => setActionError(e.message))} className="secondary-button danger"><X size={15} /> Failed</button>
                <button disabled={submitting} onClick={() => void verifyCommitment(selected.id, "Insufficient Evidence", `${evidenceSource} is incomplete.`).then(() => setActionNotice(`${selected.id} marked Insufficient Evidence.`)).catch((e) => setActionError(e.message))} className="secondary-button">Insufficient evidence</button>
                <button disabled={submitting} onClick={() => void verifyCommitmentEvidence(selected.id).then(() => setActionNotice(`Automated evidence check ran for ${selected.id}.`)).catch((e) => setActionError(e.message))} className="soft-button"><ShieldCheck size={15} /> Auto-verify refund/due date</button>
              </div>
            )}
            {selected.status !== "Fulfilled" && selected.status !== "Failed" && (
              <button
                className="secondary-button danger"
                style={{ marginTop: "0.75rem" }}
                disabled={submitting}
                onClick={() => void (async () => {
                  setActionError("");
                  try {
                    await deleteCommitment(selected.id);
                    setActionNotice(`Deleted ${selected.id}.`);
                  } catch (err) {
                    setActionError(err instanceof Error ? err.message : "Delete failed.");
                  }
                })()}
              >
                <Trash2 size={14} /> Delete commitment
              </button>
            )}
          </aside>
        ) : <aside className="commitment-detail"><p className="empty-copy">Select a commitment to view details.</p></aside>}
      </div>
      {modal && (
        <div className="modal-backdrop" onClick={() => setModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-heading"><div><span>NEW COMMITMENT</span><h3>Create a promise</h3></div><button className="icon-button" onClick={() => setModal(false)}><X size={18} /></button></div>
            <form className="form-grid" onSubmit={(e) => void create(e)}>
              <label>Promise<textarea value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Describe a specific, time-bound promise" required minLength={3} /></label>
              <div className="form-two">
                <label>Customer<select value={customerId} onChange={(e) => { const next = e.target.value; setCustomerId(next); const first = orders.find((o) => o.customerId === next); if (first) setOrderId(first.id); }}>{customers.map((c) => <option value={c.id} key={c.id}>{c.name} · {c.id}</option>)}</select></label>
                <label>Related order<select value={orderId} onChange={(e) => setOrderId(e.target.value)}>{orders.filter((o) => o.customerId === customerId).map((o) => <option value={o.id} key={o.id}>{o.id}</option>)}</select></label>
              </div>
              <div className="form-two">
                <label>Owner<select value={owner} onChange={(e) => setOwner(e.target.value)}><option>Dev Patel</option><option>Maya Lopez</option><option>Jordan Lee</option></select></label>
                <label>Department<select value={department} onChange={(e) => setDepartment(e.target.value)}><option>Customer Care</option><option>Logistics</option><option>Billing</option></select></label>
              </div>
              <label>Deadline<input type="datetime-local" value={deadline} onChange={(e) => setDeadline(e.target.value)} required /></label>
              {actionError && <p className="login-error">{actionError}</p>}
              <div className="notice"><ShieldCheck size={15} /> Commitment saves as Pending until verified.</div>
              <button type="submit" disabled={submitting} className="primary-button">{submitting ? "Saving…" : "Save as Pending"}</button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export function NotFoundPage() {
  return <div className="empty-screen"><h2>Page not found</h2><p>The requested PromiseKeeper view does not exist.</p></div>;
}
