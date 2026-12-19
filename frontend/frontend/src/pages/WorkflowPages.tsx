import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Brain, Check, ChevronRight, CircleDot, Eye, Pin, Search, ShieldCheck, Sparkles, X } from "lucide-react";
import { usePromiseKeeper, type Memory, type RecommendationResult } from "../context/PromiseKeeperContext";

function StatusBadge({ status }: { status: string }) {
  return <span className={`status-badge status-badge--${status.replace(/ /g, "-").toLowerCase()}`}>{status}</span>;
}

function PageTitle({ eyebrow, title, description, action }: { eyebrow?: string; title: string; description?: string; action?: React.ReactNode }) {
  return (
    <div className="page-title">
      <div>{eyebrow && <p>{eyebrow}</p>}<h2>{title}</h2>{description && <span>{description}</span>}</div>
      {action}
    </div>
  );
}

const stages = [
  { id: 1, name: "Complaint", short: "COMPLAINT", title: "The loop starts with context", text: "A late order. The agent sees the order, profile, history and related promises on one screen." },
  { id: 2, name: "Promise", short: "PROMISE", title: "Make every promise accountable", text: "A specific promise gets an owner, department and deadline before work begins." },
  { id: 3, name: "Verify", short: "VERIFY", title: "Never assume fulfillment", text: "The commitment is updated only from a verified business-record result." },
  { id: 4, name: "Retain", short: "RETAIN", title: "Preserve the outcome", text: "The issue, actions, department and final outcome become reusable operational memory." },
  { id: 5, name: "Recall", short: "RECALL", title: "Compare what happened before", text: "Similar memories show what worked, what failed, and which cases influenced the recommendation." },
  { id: 6, name: "Reflect", short: "REFLECT", title: "Turn outcomes into lessons", text: "Repeated actions and resolution trends produce recommendations for the next case." },
];

export function WorkflowPage({ initialStage = 0 }: { initialStage?: number } = {}) {
  const { customers, commitments, memories, retainCommitment, verifyCommitment } = usePromiseKeeper();
  const [active, setActive] = useState(initialStage);
  const [pins, setPins] = useState<string[]>([]);
  const [popover, setPopover] = useState<string | null>(null);
  const [verifyMode, setVerifyMode] = useState<"Fulfilled" | "Failed" | "Insufficient Evidence">("Failed");
  const [miniOpen, setMiniOpen] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");

  const stage = stages[active];
  const customer = customers[0];
  const commitment = customer ? (commitments.find((item) => item.customerId === customer.id) ?? commitments[0]) : commitments[0];
  const pinInsight = (title: string) => setPins((current) => (current.includes(title) ? current : [...current, title]));
  const close = () => setPopover(null);

  if (!customer || !commitment) {
    return <div className="empty-screen"><h2>Workflow ready</h2><p>Create a customer and commitment to walk through the verification loop.</p></div>;
  }

  return (
    <div className="workflow-screen">
      <div className="workflow-header">
        <div><span className="eyebrow">PROMISE ACCOUNTABILITY LOOP</span><h2>{stage.title}</h2><p>{stage.text}</p></div>
        <button className="pin-counter" onClick={() => setMiniOpen(true)}><Pin size={15} /> Pinned <span>{pins.length}</span></button>
      </div>
      {feedback && <div className="notice" style={{ marginBottom: "0.75rem" }}><ShieldCheck size={15} />{feedback}</div>}
      {error && <p className="login-error">{error}</p>}
      <div className="workflow-progress">{stages.map((item, index) => <button key={item.id} onClick={() => { setActive(index); close(); }} className={index === active ? "active" : ""}><span>{item.id}</span><strong>{item.name}</strong></button>)}</div>
      <div className="workflow-canvas">
        <div className="workflow-path" aria-hidden="true">{stages.slice(0, 5).map((item, index) => <i key={item.id} style={{ left: `${12 + index * 15.3}%`, width: "15.3%" }}><span /></i>)}</div>
        {stages.map((item, index) => (
          <article key={item.id} onClick={() => setActive(index)} className={`workflow-card workflow-card--${index + 1} ${active === index ? "active" : ""}`}>
            <div className="workflow-card-head"><span>{item.id}</span><strong>{item.short}</strong><ChevronRight size={14} /></div>
            {index === 0 && <><div className="complaint-copy"><small>{customer.name} · Delivery</small><p>Order <b>{commitment.orderId}</b> requires verified resolution follow-up.</p></div><div className="workflow-facts"><span><small>Customer</small><b>{customer.id}</b></span><span><small>Order</small><b>{commitment.orderId}</b></span></div></>}
            {index === 1 && <><div className="complaint-copy"><small>Active promise</small><p>{commitment.promise}</p></div><div className="workflow-facts"><span><small>Department</small><b>{commitment.department}</b></span><span><small>Owner</small><b>{commitment.owner}</b></span></div><StatusBadge status={commitment.status} /></>}
            {index === 2 && (
              <>
                <div className="verify-record"><span>Agent result</span><StatusBadge status={commitment.status} /></div>
                <div className="verify-record"><span>Evidence</span>{commitment.status === "Pending" ? <b>Not checked</b> : <StatusBadge status={commitment.status} />}</div>
                <div className="verify-controls">
                  <button onClick={(e) => { e.stopPropagation(); setVerifyMode("Fulfilled"); }} className={verifyMode === "Fulfilled" ? "active" : ""}>Fulfilled</button>
                  <button onClick={(e) => { e.stopPropagation(); setVerifyMode("Failed"); }} className={verifyMode === "Failed" ? "active" : ""}>Failed</button>
                  <button onClick={(e) => { e.stopPropagation(); setVerifyMode("Insufficient Evidence"); }} className={verifyMode === "Insufficient Evidence" ? "active" : ""}>Insufficient</button>
                </div>
                <button
                  className="workflow-action"
                  onClick={(e) => {
                    e.stopPropagation();
                    setError("");
                    setFeedback("");
                    void verifyCommitment(commitment.id, verifyMode)
                      .then(() => setFeedback(`Verified ${commitment.id} as ${verifyMode}.`))
                      .catch((err) => setError(err instanceof Error ? err.message : "Verification failed."));
                  }}
                >
                  <ShieldCheck size={14} /> Run verification check
                </button>
              </>
            )}
            {index === 3 && (
              <>
                <div className="workflow-facts"><span><small>Issue</small><b>Delivery delay</b></span><span><small>Department</small><b>{commitment.department}</b></span><span><small>Outcome</small><StatusBadge status={commitment.status} /></span></div>
                <button
                  className="workflow-action"
                  onClick={(e) => {
                    e.stopPropagation();
                    setError("");
                    setFeedback("");
                    void retainCommitment(commitment.id)
                      .then(() => setFeedback(`Retained verified outcome for ${commitment.id}.`))
                      .catch((err) => setError(err instanceof Error ? err.message : "Retention requires verified Fulfilled or Failed status."));
                  }}
                >
                  <Brain size={14} /> Retain this case
                </button>
              </>
            )}
            {index === 4 && <>{memories.slice(0, 2).map((memory) => <div className="memory-match" key={memory.id}><div><b>{memory.action}</b><span>{memory.id}</span></div><strong>{memory.relevance}%</strong><i><span style={{ width: `${memory.relevance}%` }} /></i></div>)}<div className="recommendation-strip">Recalled cases highlight which actions resolved issues vs. repeated promises.</div></>}
            {index === 5 && <><div className="lesson-card"><span className="lesson-symbol"><Sparkles size={15} /></span><div><b>Replacement beats repeat promise</b><p>Cross-warehouse resolution outperformed repeat carrier ETAs.</p></div></div><div className="lesson-card warning"><span className="lesson-symbol"><AlertIcon /></span><div><b>Carrier repeat warning</b><p>Avoid repeating unverified next-day promises.</p></div></div></>}
            {index !== 2 && <button className="insight-dot" onClick={(e) => { e.stopPropagation(); setPopover(popover === `${index}` ? null : `${index}`); }} aria-label={`Open ${item.name} insight`}><CircleDot size={16} /></button>}
            {popover === `${index}` && <div className="stage-popover" onClick={(e) => e.stopPropagation()}><button className="popover-close" onClick={close}><X size={14} /></button><span>{item.short} INSIGHT</span><h4>{item.title}</h4><p>{stage.text}</p><button className="primary-button" onClick={() => pinInsight(item.name)}><Pin size={14} />{pins.includes(item.name) ? "Pinned" : "Pin insight"}</button></div>}
          </article>
        ))}
      </div>
      <div className="workflow-nav"><button onClick={() => setActive(Math.max(0, active - 1))} disabled={active === 0}><ArrowLeft size={16} /> Previous</button><div><b>{active + 1}</b><span>/ 6</span></div><button onClick={() => setActive(Math.min(5, active + 1))} disabled={active === 5}>Next <ArrowRight size={16} /></button></div>
      {miniOpen && <div className="modal-backdrop" onClick={() => setMiniOpen(false)}><aside className="mini-panel" onClick={(e) => e.stopPropagation()}><div className="modal-heading"><div><span>PINBOARD</span><h3>Pinned insights</h3></div><button className="icon-button" onClick={() => setMiniOpen(false)}><X size={18} /></button></div>{pins.length ? pins.map((pin) => <div className="pinned-row" key={pin}><Pin size={14} /><b>{pin}</b></div>) : <p className="empty-copy">No insights pinned yet.</p>}<button className="secondary-button" onClick={() => setPins([])}>Clear all</button></aside></div>}
    </div>
  );
}

function AlertIcon() {
  return <Eye size={15} />;
}

export function MemoryCenterPage() {
  const navigate = useNavigate();
  const { memories, retainCommitment, recallMemories, reflectCustomerMemory, commitments, customers, selectedCustomerId, addLesson } = usePromiseKeeper();
  const [tab, setTab] = useState<"Retain" | "Recall" | "Reflect">("Recall");
  const [recallCategory, setRecallCategory] = useState("Delivery Delay");
  const [recallQuery, setRecallQuery] = useState("");
  const [recalledList, setRecalledList] = useState<Memory[]>(memories);
  const [selected, setSelected] = useState(memories[0]?.id);
  const [reflectionText, setReflectionText] = useState("");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    setRecalledList(memories);
  }, [memories]);

  const memory = recalledList.find((item) => item.id === selected) ?? recalledList[0];

  const runRecall = async () => {
    setError("");
    setLoading(true);
    try {
      const results = await recallMemories(recallCategory, undefined, selectedCustomerId, recallQuery.trim() || undefined);
      setRecalledList(results);
      if (results[0]) setSelected(results[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to recall memories.");
    } finally {
      setLoading(false);
    }
  };

  const runReflect = async () => {
    const cid = selectedCustomerId || customers[0]?.id;
    if (!cid) return;
    setError("");
    setLoading(true);
    try {
      const res = await reflectCustomerMemory(cid, "Summarize recurring customer complaints, promise outcomes, and recommended next actions.");
      setReflectionText(res.reflection);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Hindsight reflection is unavailable.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="screen-stack">
      <div className="memory-heading">
        <div><span>Hindsight Memory Center</span><h2>Operational memory</h2></div>
        <div className="segmented">{(["Retain", "Recall", "Reflect"] as const).map((item) => <button key={item} className={tab === item ? "active" : ""} onClick={() => { setError(""); setNotice(""); setTab(item); }}>{item}</button>)}</div>
      </div>
      {notice && <div className="notice"><ShieldCheck size={15} />{notice}</div>}
      {error && <p className="login-error">{error}</p>}

      {tab === "Retain" && (
        <section className="memory-grid">
          <article className="surface-panel">
            <div className="panel-heading"><div><span>CASES READY TO RETAIN</span><h3>Verified outcomes</h3></div></div>
            {commitments.map((c) => {
              const alreadyRetained = memories.some((m) => m.id === `MEM-${c.id}`);
              const eligible = (c.status === "Fulfilled" || c.status === "Failed") && c.evidenceStatus.toLowerCase() === "verified" && !alreadyRetained;
              return (
                <div className="retain-row" key={c.id}>
                  <div><b>{c.id}</b><p>{c.promise}</p></div>
                  <StatusBadge status={c.status} />
                  <button
                    className="soft-button"
                    disabled={!eligible || loading}
                    onClick={() => void retainCommitment(c.id).then(() => setNotice(`Retained ${c.id} into memory.`)).catch((err) => setError(err instanceof Error ? err.message : "Retain failed."))}
                  >
                    <Brain size={14} /> {alreadyRetained ? "Retained" : "Retain"}
                  </button>
                </div>
              );
            })}
          </article>
          <article className="surface-panel memory-summary">
            <Sparkles size={18} /><span>RETENTION POLICY</span>
            <h3>Retain verified outcomes, not unverified claims.</h3>
            <p>Each retained record stores the issue, action, department, verified outcome, and generated lesson in SQLite and Hindsight Cloud when configured.</p>
          </article>
        </section>
      )}

      {tab === "Recall" && (
        <section className="recall-layout">
          <aside className="memory-list">
            <span className="detail-label">RECALL FILTER</span>
            <div style={{ display: "grid", gap: "0.5rem", marginBottom: "0.75rem" }}>
              <select className="inline-select" value={recallCategory} onChange={(e) => setRecallCategory(e.target.value)}>
                <option>Delivery Delay</option><option>Refund</option><option>Replacement</option><option>Tracking</option><option>Damage</option>
              </select>
              <div className="rail-search"><Search size={14} /><input value={recallQuery} onChange={(e) => setRecallQuery(e.target.value)} placeholder="Optional semantic query" /></div>
              <button className="soft-button" disabled={loading} onClick={() => void runRecall()}>{loading ? "Recalling…" : "Recall memories"}</button>
            </div>
            <span className="detail-label">SIMILAR CASES ({recalledList.length})</span>
            {recalledList.length ? recalledList.map((m) => (
              <button key={m.id} onClick={() => setSelected(m.id)} className={m.id === memory?.id ? "active" : ""}>
                <div><b>{m.issue}</b><p>{m.id} · {m.date}</p></div><strong>{m.relevance}%</strong>
              </button>
            )) : <p className="empty-copy">No matching memories found for {recallCategory}.</p>}
          </aside>
          {memory ? (
            <article className="surface-panel memory-detail">
              <div className="memory-detail-head"><div><span>CASE {memory.id}</span><h3>{memory.issue}</h3></div><StatusBadge status={memory.outcome} /></div>
              <div className="workflow-facts"><span><small>Action</small><b>{memory.action}</b></span><span><small>Department</small><b>{memory.department}</b></span><span><small>Outcome</small><b>{memory.outcome}</b></span><span><small>Relevance</small><b>{memory.relevance}%</b></span></div>
              <div className="lesson-panel"><Sparkles size={17} /><div><span>GENERATED LESSON</span><p>{memory.lesson}</p>{memory.reason && <small>{memory.reason}</small>}</div></div>
            </article>
          ) : <article className="surface-panel memory-detail"><p className="empty-copy">Select a memory to inspect details.</p></article>}
        </section>
      )}

      {tab === "Reflect" && (
        <section className="reflection-grid">
          <article className="surface-panel">
            <div className="panel-heading"><span>RECURRING LESSONS</span></div>
            {memories.length ? memories.slice(0, 6).map((m) => (
              <div className="lesson-row" key={m.id}><span className={m.outcome === "Successful" ? "success" : "failure"}>{m.outcome}</span><div><b>{m.action}</b><p>{m.lesson}</p></div></div>
            )) : <p className="empty-copy">No retained memories available to reflect on.</p>}
          </article>
          <article className="surface-panel reflection-output">
            <div className="reflection-icon"><Sparkles size={20} /></div>
            <span>REFLECTION OUTPUT</span>
            <h3>Turn verified outcomes into operational lessons.</h3>
            <p>{reflectionText || "Run Hindsight reflection for the selected customer or create a reusable operational lesson from retained outcomes."}</p>
            <div className="reflection-actions">
              <button className="secondary-button" disabled={loading} onClick={() => void runReflect()}>{loading ? "Reflecting…" : "Run Hindsight reflect"}</button>
              <button
                className="primary-button"
                disabled={loading}
                onClick={() => void addLesson({
                  title: "Prefer evidence-backed replacement",
                  observation: (reflectionText || "Successful replacement memories used verified delivery evidence before promising a timeline.").slice(0, 2000),
                  supportingMemoryIds: memories.slice(0, 2).map((m) => m.id),
                  pattern: "Mixed",
                  improvement: "Verify warehouse stock and carrier scan before issuing a replacement promise.",
                }).then((les) => setNotice(`Lesson ${les.id} created.`)).catch((err) => setError(err instanceof Error ? err.message : "Failed to create lesson."))}
              >
                Create lesson
              </button>
              <button className="secondary-button" onClick={() => navigate("/resolution-intelligence")}>Open recommendation <ArrowRight size={15} /></button>
            </div>
          </article>
        </section>
      )}
    </div>
  );
}

export function ResolutionIntelligencePage() {
  const { customers, orders, tickets, memories, lessons, selectedCustomerId, fetchRecommendation, approveRecommendation, addActivity } = usePromiseKeeper();
  const navigate = useNavigate();

  const activeCustomer = customers.find((c) => c.id === selectedCustomerId) ?? customers[0];
  const activeTicket = activeCustomer ? (tickets.find((t) => t.customerId === activeCustomer.id) ?? tickets[0]) : undefined;
  const activeOrder = activeCustomer ? (orders.find((o) => o.id === activeTicket?.orderId) ?? orders.find((o) => o.customerId === activeCustomer.id) ?? orders[0]) : undefined;

  const [recommendation, setRecommendation] = useState<RecommendationResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [sensitive, setSensitive] = useState(false);
  const [approved, setApproved] = useState(false);
  const [created, setCreated] = useState(false);
  const [rejected, setRejected] = useState(false);
  const [escalated, setEscalated] = useState(false);
  const [error, setError] = useState("");

  const loadRecommendation = async () => {
    if (!activeCustomer) return;
    setLoading(true);
    setError("");
    try {
      const rec = await fetchRecommendation(
        activeCustomer.id,
        activeTicket?.category || "Delivery Delay",
        activeTicket?.description || "Customer reported an active order delay.",
      );
      setRecommendation(rec);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load recommendation.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadRecommendation();
  }, [activeCustomer?.id, activeTicket?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const successful = [...memories].filter((m) => m.outcome === "Successful").sort((a, b) => b.relevance - a.relevance)[0];
  const failed = [...memories].filter((m) => m.outcome === "Failed").sort((a, b) => b.relevance - a.relevance)[0];
  const latestLesson = lessons[0];

  if (!activeCustomer || !activeOrder) {
    return <div className="empty-screen"><h2>No active complaint context</h2><p>Select or create a customer and order to generate recommendations.</p></div>;
  }

  return (
    <div className="screen-stack">
      <PageTitle eyebrow="Resolution Intelligence" title="Complaint analysis" description="Recommendation grounded in backend memories and verified records." />
      <section className="intelligence-layout">
        <aside className="complaint-summary">
          <span className="detail-label">ACTIVE COMPLAINT</span>
          <h3>{activeTicket?.category || "Order Review"}</h3>
          <p>{activeCustomer.name} · {activeOrder.id}</p>
          <dl>
            <div><dt>Issue</dt><dd>{activeTicket?.description || "Pending review"}</dd></div>
            <div><dt>Customer segment</dt><dd>{activeCustomer.segment}</dd></div>
            <div><dt>Risk</dt><dd><span className="risk-inline">{activeCustomer.risk}</span></dd></div>
          </dl>
        </aside>
        <main className="intelligence-main">
          <article className="surface-panel">
            <div className="panel-heading"><div><span>RETRIEVED MEMORIES</span><h3>Most relevant past resolutions</h3></div><span className="count-chip">{memories.length}</span></div>
            <div className="resolution-comparisons">
              {[...memories].sort((a, b) => b.relevance - a.relevance).slice(0, 3).map((m) => (
                <div className="resolution-row" key={m.id}><div><StatusBadge status={m.outcome} /><strong>{m.action}</strong><p>{m.lesson}</p></div><b>{m.relevance}%</b></div>
              ))}
            </div>
          </article>
          <article className="recommendation-panel">
            <div><Sparkles size={18} /><span>RECOMMENDED ACTION</span></div>
            <h3>{loading ? "Generating recommendation…" : (recommendation?.suggested_action || "Escalate for evidence review before making a new promise.")}</h3>
            <p>{recommendation?.reason || latestLesson?.improvement || "Grounded in recalled memory outcomes."}</p>
            <div className="supporting-evidence">
              <strong>Supporting memories</strong>
              <span>{recommendation?.successful_memory || successful?.id || "None"} · {successful?.relevance || 0}% successful</span>
              <span>{recommendation?.failed_memory || failed?.id || "None"} · {failed?.relevance || 0}% failed pattern</span>
            </div>
            <button type="button" role="switch" aria-checked={sensitive} className={`approval-check approval-check--button ${sensitive ? "is-approved" : ""}`} onClick={() => { setSensitive((current) => !current); setRejected(false); setEscalated(false); }}>
              <span className="approval-toggle"><i /></span><b>{sensitive ? "Human approval granted" : "Require human approval"}</b>
            </button>
            {error && <p className="login-error">{error}</p>}
            <div className="recommendation-actions">
              <button
                className="primary-button"
                disabled={!sensitive || approved || loading || !recommendation}
                onClick={() => void (async () => {
                  if (!recommendation) return;
                  setError("");
                  setLoading(true);
                  try {
                    const res = await approveRecommendation({
                      approved: true,
                      suggested_action: recommendation.suggested_action,
                      customerId: activeCustomer.id,
                      orderId: activeOrder.id,
                      owner: "Dev Patel",
                      department: activeTicket?.department || "Logistics",
                      deadline: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString(),
                    });
                    if (res.approved) {
                      setApproved(true);
                      setCreated(true);
                      setEscalated(false);
                    }
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Failed to approve recommendation.");
                  } finally {
                    setLoading(false);
                  }
                })()}
              >
                {approved ? "Approved" : "Approve and create commitment"}<Check size={15} />
              </button>
              <button className="secondary-button" disabled={loading} onClick={() => { setApproved(false); setRejected(false); void loadRecommendation(); }}>Refresh recommendation</button>
              <button className="secondary-button" onClick={() => { setApproved(false); setRejected(false); setEscalated(true); void addActivity({ title: "Recommendation escalated", detail: `Human escalation requested for ${activeOrder.id}`, time: "Just now", tone: "red" }); }}>Escalate for review</button>
              <button
                className="secondary-button"
                disabled={loading || !recommendation}
                onClick={() => void (async () => {
                  if (!recommendation) return;
                  await approveRecommendation({ approved: false, suggested_action: recommendation.suggested_action });
                  setRejected(true);
                  setApproved(false);
                  setEscalated(false);
                })()}
              >
                Reject recommendation
              </button>
              <button className="secondary-button" onClick={() => navigate("/support")}>Open support workspace</button>
            </div>
            {created && <div className="notice"><ShieldCheck size={15} /> A new Pending commitment was created from the approved recommendation.</div>}
            {rejected && <div className="notice"><X size={15} /> Recommendation rejected. No commitment was created.</div>}
            {escalated && <div className="notice"><ShieldCheck size={15} /> Recommendation escalated for human review.</div>}
          </article>
        </main>
      </section>
    </div>
  );
}

export function OperationalInsightsPage() {
  const { commitments, memories, analyticsOverview } = usePromiseKeeper();
  const failedCount = analyticsOverview ? analyticsOverview.failed : commitments.filter((c) => c.status === "Failed").length;
  const successRate = analyticsOverview ? analyticsOverview.successRate : (commitments.length ? Math.round((commitments.filter((c) => c.status === "Fulfilled").length / commitments.length) * 100) : 0);

  const departments = ["Logistics", "Billing", "Customer Care"].map((dept) => {
    const deptCommitments = commitments.filter((c) => c.department === dept);
    const deptFailed = deptCommitments.filter((c) => c.status === "Failed" || c.status === "Overdue").length;
    const totalFailed = Math.max(commitments.filter((c) => c.status === "Failed" || c.status === "Overdue").length, 1);
    const pct = deptCommitments.length ? Math.round((deptFailed / totalFailed) * 100) : 0;
    return { dept, pct, count: deptFailed };
  });

  const failedMemories = memories.filter((m) => m.outcome === "Failed");
  const successfulMemories = memories.filter((m) => m.outcome === "Successful");
  const recurring = [
    ...failedMemories.slice(0, 2).map((m) => ({ title: m.issue, count: `${m.relevance}%`, detail: m.lesson, tone: "red" })),
    ...successfulMemories.slice(0, 1).map((m) => ({ title: m.resolutionMethod, count: `${m.relevance}%`, detail: m.lesson, tone: "green" })),
  ];

  return (
    <div className="screen-stack">
      <PageTitle eyebrow="Operational Insights" title="Where commitments break" description="Patterns computed from connected commitment and memory records." />
      <section className="insight-kpis">
        <article><span>Recurring patterns</span><strong>{recurring.length}</strong><p>Derived from operational memories</p></article>
        <article><span>Failed commitments</span><strong>{failedCount}</strong><p>Across active departments</p></article>
        <article><span>Resolution success trend</span><strong>{successRate}%</strong><p>Calculated from backend commitment records</p></article>
      </section>
      <section className="insights-grid">
        <article className="surface-panel">
          <div className="panel-heading"><div><span>RECURRING PROBLEMS</span><h3>Investigation queue</h3></div></div>
          {recurring.length ? recurring.map((item) => <div className="problem-row" key={item.title}><span className={`problem-marker problem-marker--${item.tone}`} /><div><strong>{item.title}</strong><p>{item.detail}</p></div><b>{item.count}</b></div>) : <p className="empty-copy">No recurring patterns recorded yet.</p>}
        </article>
        <article className="surface-panel">
          <div className="panel-heading"><div><span>SUCCESS TREND</span><h3>Resolution success</h3></div><span>Live mix</span></div>
          <div className="line-chart"><svg viewBox="0 0 500 220" preserveAspectRatio="none"><path d="M0 180 C55 160,70 150,115 155 C160 160,185 115,230 125 C280 135,300 88,345 96 C390 104,425 55,500 48" fill="none" stroke="#5A3418" strokeWidth="5" /><path d="M0 180 C55 160,70 150,115 155 C160 160,185 115,230 125 C280 135,300 88,345 96 C390 104,425 55,500 48 L500 220 L0 220 Z" fill="rgba(90,52,24,.08)" /></svg></div>
        </article>
        <article className="surface-panel">
          <div className="panel-heading"><div><span>DEPARTMENT PATTERNS</span><h3>Failure concentration</h3></div></div>
          <div className="department-list">
            {departments.map((d) => (
              <div className="department-row" key={d.dept}>
                <div><span>{d.dept}</span><strong>{d.pct}% ({d.count})</strong></div>
                <div className="progress-track"><i style={{ width: `${d.pct}%`, background: d.dept === "Billing" ? "#C6A15B" : d.dept === "Customer Care" ? "#7D956F" : "#A56F43" }} /></div>
              </div>
            ))}
          </div>
        </article>
      </section>
    </div>
  );
}
