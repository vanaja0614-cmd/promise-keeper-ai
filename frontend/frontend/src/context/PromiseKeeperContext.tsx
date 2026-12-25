import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "../services/api";
import { subscribeWorkspaceChange } from "../services/workspaceSync";
import { useAuth } from "./AuthContext";

export type CommitmentStatus = "Pending" | "In Progress" | "Fulfilled" | "Failed" | "Insufficient Evidence" | "Overdue";
export type EvidenceStatus = "Verified" | "Insufficient" | "Not Checked" | "verified" | "unverified" | "failed";
export type Customer = { id: string; name: string; initials: string; email: string; phone: string; location: string; segment: string; joined: string; risk: "Low" | "Medium" | "High"; avatarTone: string; registrationDate: string; previousComplaints: number };
export type Ticket = { id: string; customerId: string; orderId: string; category: string; description: string; priority: "Low" | "Medium" | "High"; employee: string; department: string; created: string; status: "Open" | "In Progress" | "Resolved" };
export type ConversationMessage = { id: string; ticketId: string; sender: "customer" | "agent"; text: string; time: string };
export type VerificationRecord = { id: string; commitmentId: string; source: string; result: "Fulfilled" | "Failed" | "Insufficient Evidence"; evidence: string; timestamp: string };
export type Lesson = { id: string; title: string; observation: string; supportingMemoryIds: string[]; pattern: "Successful" | "Failed" | "Mixed"; improvement: string; created: string };
export type Notification = { id: string; title: string; detail: string; time: string; unread: boolean };
export type Order = { id: string; customerId: string; date: string; expectedDelivery: string; total: number; status: "Delivered" | "In Transit" | "Delayed" | "Refunded" | string; paymentStatus: "Paid" | "Pending" | "Refunded" | string; refundStatus: "None" | "Requested" | "Approved" | "Completed" | string; replacementStatus: "None" | "Requested" | "Shipped" | string; items: string[]; tracking: string };
export type Refund = { id: number; publicId: string; orderId: number; customerId: number; amount: number; reason: string; status: string; initiatedAt: string; completedAt?: string | null; transactionReference?: string | null };
export type Commitment = { id: string; customerId: string; orderId: string; ticketId?: string; promise: string; owner: string; department: string; deadline: string; deadlineDate?: number; status: CommitmentStatus | string; evidenceStatus: EvidenceStatus | string; evidence: string; evidenceReference?: string; verifiedAt?: string; createdAt: string; history: string[] };
export type Memory = { id: string; customerId: string; issue: string; category: string; action: string; department: string; resolutionMethod: string; outcome: "Successful" | "Failed" | "Historical" | string; relevance: number; lesson: string; date: string; reason?: string };
export type Activity = { id: string; title: string; detail: string; time: string; tone: "green" | "brown" | "red" | "gold" };
export type AnalyticsOverview = { totalCommitments: number; fulfilled: number; pending: number; failed: number; overdue: number; activeTickets: number; successRate: number; memoryCount: number };
export type RecommendationResult = { suggested_action: string; reason: string; supporting_memories: string[]; successful_memory: string | null; failed_memory: string | null; confidence: number; human_approval_required: boolean; hindsight_context?: string[] };

// Backend snake_case response shapes
type ApiCustomer = { id: string; name: string; initials: string; email: string; phone: string; location: string; segment: string; joined: string; registration_date: string; risk: "Low" | "Medium" | "High"; avatar_tone: string; previous_complaints: number };
type ApiOrder = { id: string; customer_id: string; date: string; expected_delivery: string; total: number; status: string; payment_status: string; refund_status: string; replacement_status: string; items: string[]; tracking: string };
type ApiRefund = { id: number; public_id: string; order_id: number; customer_id: number; amount: number | string; reason: string; status: string; initiated_at: string; completed_at?: string | null; transaction_reference?: string | null };
type ApiTicket = { id: string; customer_id: string; order_id: string; category: string; description: string; priority: string; employee: string; department: string; created: string; status: string };
type ApiMessage = { id: string; ticket_id: string; sender: "customer" | "agent"; text: string; time: string };
type ApiCommitment = { id: string; customer_id: string; order_id: string; ticket_id?: string | null; promise: string; owner: string; department: string; deadline: string; deadline_date?: number | null; status: string; evidence_status: string; evidence: string; evidence_reference?: string | null; verified_at?: string | null; created_at: string; history: string[] };
type ApiMemory = { id: string; customer_id: string; issue: string; category: string; action: string; department: string; resolution_method: string; outcome: string; relevance: number; lesson: string; date: string; reason?: string };
type ApiLesson = { id: string; title: string; observation: string; supporting_memory_ids: string[]; pattern: "Successful" | "Failed" | "Mixed"; improvement: string; created: string };

const mapCustomer = (c: ApiCustomer): Customer => ({
  id: c.id, name: c.name, initials: c.initials, email: c.email, phone: c.phone || "",
  location: c.location || "Unknown", segment: c.segment || "Regular", joined: c.joined || "",
  registrationDate: c.registration_date || "", risk: c.risk || "Low", avatarTone: c.avatar_tone || "brown",
  previousComplaints: c.previous_complaints ?? 0,
});

const mapOrder = (o: ApiOrder): Order => ({
  id: o.id, customerId: o.customer_id, date: o.date, expectedDelivery: o.expected_delivery,
  total: Number(o.total), status: o.status, paymentStatus: o.payment_status,
  refundStatus: o.refund_status, replacementStatus: o.replacement_status,
  items: Array.isArray(o.items) ? o.items : [], tracking: o.tracking || "",
});

const mapRefund = (r: ApiRefund): Refund => ({
  id: r.id, publicId: r.public_id, orderId: r.order_id, customerId: r.customer_id,
  amount: Number(r.amount), reason: r.reason, status: r.status,
  initiatedAt: r.initiated_at, completedAt: r.completed_at, transactionReference: r.transaction_reference,
});

const normalizeTicketPriority = (p: string): "Low" | "Medium" | "High" => {
  const low = p.toLowerCase();
  if (low === "high") return "High";
  if (low === "low") return "Low";
  return "Medium";
};

const normalizeTicketStatus = (s: string): "Open" | "In Progress" | "Resolved" => {
  const low = s.toLowerCase();
  if (low === "resolved" || low === "closed") return "Resolved";
  if (low === "in progress") return "In Progress";
  return "Open";
};

const mapTicket = (t: ApiTicket): Ticket => ({
  id: t.id, customerId: t.customer_id, orderId: t.order_id || "", category: t.category,
  description: t.description, priority: normalizeTicketPriority(t.priority),
  employee: t.employee, department: t.department, created: t.created, status: normalizeTicketStatus(t.status),
});

const mapMessage = (m: ApiMessage): ConversationMessage => ({
  id: m.id, ticketId: m.ticket_id, sender: m.sender, text: m.text, time: m.time,
});

const mapCommitment = (c: ApiCommitment): Commitment => ({
  id: c.id, customerId: c.customer_id, orderId: c.order_id, ticketId: c.ticket_id ?? undefined,
  promise: c.promise, owner: c.owner, department: c.department, deadline: c.deadline,
  deadlineDate: c.deadline_date ?? undefined, status: c.status, evidenceStatus: c.evidence_status,
  evidence: c.evidence, evidenceReference: c.evidence_reference ?? undefined,
  verifiedAt: c.verified_at ?? undefined, createdAt: c.created_at,
  history: Array.isArray(c.history) ? c.history : [],
});

export const mapMemoryFromApi = (m: ApiMemory): Memory => ({
  id: m.id, customerId: m.customer_id, issue: m.issue, category: m.category,
  action: m.action, department: m.department, resolutionMethod: m.resolution_method,
  outcome: m.outcome, relevance: m.relevance, lesson: m.lesson, date: m.date, reason: m.reason,
});

const mapLesson = (l: ApiLesson): Lesson => ({
  id: l.id, title: l.title, observation: l.observation,
  supportingMemoryIds: Array.isArray(l.supporting_memory_ids) ? l.supporting_memory_ids : [],
  pattern: l.pattern, improvement: l.improvement, created: l.created,
});

type AppState = {
  customers: Customer[];
  orders: Order[];
  refunds: Refund[];
  tickets: Ticket[];
  messages: ConversationMessage[];
  commitments: Commitment[];
  memories: Memory[];
  lessons: Lesson[];
  verifications: VerificationRecord[];
  activities: Activity[];
  notifications: Notification[];
  analyticsOverview: AnalyticsOverview | null;
  selectedCustomerId: string;
  setSelectedCustomerId: (id: string) => void;
  isWorkspaceLoading: boolean;
  workspaceError: string | null;
  refreshWorkspace: (silent?: boolean) => Promise<void>;
  loadTicketMessages: (ticketId: string) => Promise<void>;
  draftAISupportReply: (customerId: string, message: string) => Promise<string>;
  recallMemories: (category: string, department?: string, customerId?: string, queryText?: string) => Promise<Memory[]>;
  reflectCustomerMemory: (customerId: string, query: string) => Promise<{ reflection: string; verified_promises: unknown[] }>;
  fetchRecommendation: (customerId: string, category: string, issue: string) => Promise<RecommendationResult>;
  approveRecommendation: (input: { approved: boolean; suggested_action: string; customerId?: string; orderId?: string; owner?: string; department?: string; deadline?: string }) => Promise<{ approved: boolean; commitment: Commitment | null }>;
  createCommitment: (input: Omit<Commitment, "id" | "status" | "evidenceStatus" | "evidence" | "createdAt" | "history">) => Promise<Commitment>;
  updateCommitment: (id: string, updates: Partial<Pick<Commitment, "promise" | "owner" | "department" | "deadline">>) => Promise<void>;
  deleteCommitment: (id: string) => Promise<void>;
  verifyCommitment: (id: string, result: "Fulfilled" | "Failed" | "Insufficient Evidence", evidence?: string) => Promise<void>;
  verifyCommitmentEvidence: (id: string) => Promise<void>;
  retainCommitment: (commitmentId: string) => Promise<void>;
  addLesson: (lesson: Omit<Lesson, "id" | "created">) => Promise<Lesson>;
  addActivity: (activity: Omit<Activity, "id">) => Promise<void>;
  addMessage: (ticketId: string, text: string) => Promise<void>;
  addTicket: (ticket: Omit<Ticket, "id">) => Promise<Ticket>;
  createRefundRequest: (customerId: string, orderId: string, amount: number, reason: string) => Promise<void>;
  updateOrder: (id: string, updates: Partial<Pick<Order, "refundStatus" | "replacementStatus" | "status">>) => Promise<void>;
  resetDemo: () => void;
};

const initialCustomers: Customer[] = [
  { id:"C-1042",name:"Priya Sharma",initials:"PS",email:"priya.sharma@example.com",phone:"+1 (415) 555-0142",location:"San Francisco, CA",segment:"Premium",joined:"Mar 2024",registrationDate:"March 12, 2024",risk:"Medium",avatarTone:"terracotta",previousComplaints:3 },
  { id:"C-1038",name:"Marcus Chen",initials:"MC",email:"marcus.chen@example.com",phone:"+1 (650) 555-0188",location:"Palo Alto, CA",segment:"Regular",joined:"Aug 2023",registrationDate:"August 8, 2023",risk:"Low",avatarTone:"gold",previousComplaints:1 },
];
const initialOrders: Order[] = [
  {id:"ORD-88213",customerId:"C-1042",date:"May 18, 2026",expectedDelivery:"May 20, 2026",total:248,status:"Delayed",paymentStatus:"Paid",refundStatus:"None",replacementStatus:"Requested",items:["Wireless headphones","Travel case"],tracking:"UPS 1Z82 4A26 9912"},
];
const initialCommitments: Commitment[] = [
  {id:"COM-241",customerId:"C-1042",orderId:"ORD-88213",ticketId:"TKT-5001",promise:"Deliver the laptop and confirm arrival by 6:00 PM",owner:"Dev Patel",department:"Logistics",deadline:"May 21, 2026 · 6:00 PM",deadlineDate:1789876800000,status:"Pending",evidenceStatus:"Not Checked",evidence:"No synthetic business record checked yet.",evidenceReference:"Carrier record pending",createdAt:"May 20, 2026 · 10:42 AM",history:["Created as Pending by Maya Patel"]},
];
const initialMemories: Memory[] = [
  {id:"MEM-0871",customerId:"C-1029",issue:"Late delivery on same carrier",category:"Delivery Delay",action:"Next-day delivery promise",department:"Logistics",resolutionMethod:"Repeat carrier promise",outcome:"Failed",relevance:92,lesson:"Avoid repeating a next-day promise when the carrier has an open delay pattern.",date:"Apr 28, 2026"},
  {id:"MEM-0764",customerId:"C-1042",issue:"Delayed premium-order shipment",category:"Delivery Delay",action:"Replacement from another warehouse",department:"Logistics",resolutionMethod:"Cross-warehouse replacement",outcome:"Successful",relevance:81,lesson:"A cross-warehouse replacement resolved the complaint faster than another carrier promise.",date:"Mar 14, 2026"},
];
const initialTickets: Ticket[] = [
  {id:"TKT-5001",customerId:"C-1042",orderId:"ORD-88213",category:"Delivery Delay",description:"Laptop delivery missed the promised Monday date.",priority:"High",employee:"Maya Lopez",department:"Logistics",created:"May 20, 2026 · 10:18 AM",status:"Open"},
];
const initialMessages: ConversationMessage[] = [
  {id:"MSG-1",ticketId:"TKT-5001",sender:"customer",text:"My laptop was supposed to arrive on Monday. It is now delayed, and I need a clear answer today.",time:"10:32 AM"},
  {id:"MSG-2",ticketId:"TKT-5001",sender:"agent",text:"I have linked this conversation to ORD-88213.",time:"10:33 AM"},
];
const initialLessons: Lesson[] = [
  {id:"LES-001",title:"Do not repeat an active carrier promise",observation:"Next-day promises repeated on a delayed carrier route failed across comparable synthetic cases.",supportingMemoryIds:["MEM-0871","MEM-0764"],pattern:"Failed",improvement:"Offer a replacement from an alternate warehouse when delay evidence is confirmed.",created:"May 20, 2026"},
];
const initialVerifications: VerificationRecord[] = [];
const initialNotifications: Notification[] = [
  {id:"NOT-1",title:"Commitment approaching deadline",detail:"COM-241 is due May 21 at 6:00 PM.",time:"12 min ago",unread:true},
];
const initialActivities: Activity[] = [
  { id: "ACT-1", title: "New commitment created", detail: "COM-241 · Delivery promise for Priya Sharma", time: "12 min ago", tone: "brown" },
];

const STORAGE_KEY = "promisekeeper-demo-state-v1";
function createUniqueId(prefix: string) {
  const unique = typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID().slice(0, 8) : Math.random().toString(36).slice(2, 10);
  return `${prefix}-${Date.now()}-${unique}`;
}
function loadStoredSection<T>(section: "commitments" | "memories" | "activities" | "messages" | "tickets" | "lessons" | "verifications" | "notifications", fallback: T[]) {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (!stored) return fallback;
    const parsed = JSON.parse(stored);
    return Array.isArray(parsed[section]) ? parsed[section] : fallback;
  } catch {
    return fallback;
  }
}

const PromiseKeeperContext = createContext<AppState | null>(null);

export function PromiseKeeperProvider({ children }: { children: ReactNode }) {
  const { token, backendMode } = useAuth();
  const [customers, setCustomers] = useState<Customer[]>(() => (backendMode ? [] : initialCustomers));
  const [orders, setOrders] = useState<Order[]>(() => (backendMode ? [] : initialOrders));
  const [refunds, setRefunds] = useState<Refund[]>([]);
  const [commitments, setCommitments] = useState<Commitment[]>(() => (backendMode ? [] : loadStoredSection("commitments", initialCommitments)));
  const [memories, setMemories] = useState<Memory[]>(() => (backendMode ? [] : loadStoredSection("memories", initialMemories)));
  const [activities, setActivities] = useState<Activity[]>(() => (backendMode ? [] : loadStoredSection("activities", initialActivities)));
  const [messages, setMessages] = useState<ConversationMessage[]>(() => (backendMode ? [] : loadStoredSection("messages", initialMessages)));
  const [tickets, setTickets] = useState<Ticket[]>(() => (backendMode ? [] : loadStoredSection("tickets", initialTickets)));
  const [lessons, setLessons] = useState<Lesson[]>(() => (backendMode ? [] : loadStoredSection("lessons", initialLessons)));
  const [verifications, setVerifications] = useState<VerificationRecord[]>(() => (backendMode ? [] : loadStoredSection("verifications", initialVerifications)));
  const [notifications, setNotifications] = useState<Notification[]>(() => (backendMode ? [] : loadStoredSection("notifications", initialNotifications)));
  const [analyticsOverview, setAnalyticsOverview] = useState<AnalyticsOverview | null>(null);
  const [selectedCustomerId, setSelectedCustomerId] = useState("C-1042");
  const [isWorkspaceLoading, setIsWorkspaceLoading] = useState<boolean>(backendMode);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const refreshingRef = useRef(false);

  const refreshWorkspace = useCallback(async (silent = false) => {
    if (!backendMode || !token || refreshingRef.current) return;
    refreshingRef.current = true;
    if (!silent) setIsWorkspaceLoading(true);
    setWorkspaceError(null);
    try {
      const [
        backendCustomers,
        backendOrders,
        backendRefunds,
        backendTickets,
        backendCommitments,
        backendMemories,
        backendLessons,
        backendActivities,
        backendNotifications,
        overview,
      ] = await Promise.all([
        api.get<ApiCustomer[]>("/api/v1/customers"),
        api.get<ApiOrder[]>("/api/v1/orders"),
        api.get<ApiRefund[]>("/api/v1/refunds"),
        api.get<ApiTicket[]>("/api/v1/tickets"),
        api.get<ApiCommitment[]>("/api/v1/commitments"),
        api.get<ApiMemory[]>("/api/v1/memories"),
        api.get<ApiLesson[]>("/api/v1/lessons"),
        api.get<Activity[]>("/api/v1/activities"),
        api.get<Notification[]>("/api/v1/notifications"),
        api.get<AnalyticsOverview>("/api/v1/analytics/overview"),
      ]);

      const mappedCustomers = backendCustomers.map(mapCustomer);
      const mappedTickets = backendTickets.map(mapTicket);
      setCustomers(mappedCustomers);
      setOrders(backendOrders.map(mapOrder));
      setRefunds(backendRefunds.map(mapRefund));
      setTickets(mappedTickets);
      setCommitments(backendCommitments.map(mapCommitment));
      setMemories(backendMemories.map(mapMemoryFromApi));
      setLessons(backendLessons.map(mapLesson));
      setActivities(backendActivities);
      setNotifications(backendNotifications);
      setAnalyticsOverview(overview);

      if (mappedCustomers.length && !mappedCustomers.some((c) => c.id === selectedCustomerId)) {
        setSelectedCustomerId(mappedCustomers[0].id);
      }

      if (mappedTickets.length) {
        const msgBatches = await Promise.all(
          mappedTickets.slice(0, 10).map((t) =>
            api.get<ApiMessage[]>(`/api/v1/tickets/${encodeURIComponent(t.id)}/messages`).catch(() => []),
          ),
        );
        setMessages(msgBatches.flat().map(mapMessage));
      } else {
        setMessages([]);
      }
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Failed to load workspace data from backend.");
    } finally {
      refreshingRef.current = false;
      setIsWorkspaceLoading(false);
    }
  }, [backendMode, token, selectedCustomerId]);

  useEffect(() => {
    if (!backendMode) {
      setIsWorkspaceLoading(false);
      return;
    }
    if (!token) {
      setCustomers([]); setOrders([]); setRefunds([]); setTickets([]); setMessages([]);
      setCommitments([]); setMemories([]); setLessons([]); setActivities([]); setNotifications([]);
      setAnalyticsOverview(null);
      setIsWorkspaceLoading(false);
      return;
    }
    void refreshWorkspace();
  }, [backendMode, token]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!backendMode || !token) return;
    let active = true;
    const sync = () => {
      if (active && !document.hidden) void refreshWorkspace(true);
    };
    const onVisibility = () => {
      if (!document.hidden) sync();
    };
    const unsubscribe = subscribeWorkspaceChange(sync);
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("focus", onVisibility);
    const interval = window.setInterval(sync, 10000);
    return () => {
      active = false;
      unsubscribe();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("focus", onVisibility);
      window.clearInterval(interval);
    };
  }, [backendMode, token, refreshWorkspace]);

  useEffect(() => {
    if (!backendMode) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ orders, commitments, memories, activities, messages, tickets, lessons, verifications, notifications }));
    }
  }, [backendMode, orders, commitments, memories, activities, messages, tickets, lessons, verifications, notifications]);

  const refreshOpsSummary = useCallback(async () => {
    if (!backendMode) return;
    const [nextActivities, nextNotifications, nextOverview] = await Promise.all([
      api.get<Activity[]>("/api/v1/activities"),
      api.get<Notification[]>("/api/v1/notifications"),
      api.get<AnalyticsOverview>("/api/v1/analytics/overview"),
    ]);
    setActivities(nextActivities);
    setNotifications(nextNotifications);
    setAnalyticsOverview(nextOverview);
  }, [backendMode]);

  const loadTicketMessages: AppState["loadTicketMessages"] = async (ticketId) => {
    if (!backendMode) return;
    const fetched = await api.get<ApiMessage[]>(`/api/v1/tickets/${encodeURIComponent(ticketId)}/messages`);
    const mapped = fetched.map(mapMessage);
    setMessages((current) => {
      const mappedIds = new Set(mapped.map((m) => m.id));
      const optimisticOrNewer = current.filter((m) => m.ticketId === ticketId && !mappedIds.has(m.id));
      return [...current.filter((m) => m.ticketId !== ticketId), ...mapped, ...optimisticOrNewer];
    });
  };

  const draftAISupportReply: AppState["draftAISupportReply"] = async (customerId, message) => {
    if (!backendMode) {
      return `Synthetic draft reply for ${customerId}: We have checked your order details and recorded your inquiry.`;
    }
    const res = await api.post<{ ai_response: string }>("/api/v1/ai/support", {
      customer_id: customerId,
      message,
    });
    await refreshOpsSummary();
    return res.ai_response;
  };

  const recallMemories: AppState["recallMemories"] = async (category, department, customerId, queryText) => {
    if (!backendMode) {
      return memories.filter((m) => !category || m.category === category);
    }
    const params = new URLSearchParams({ category });
    if (department) params.set("department", department);
    if (customerId) params.set("customer_id", customerId);
    if (queryText) params.set("query", queryText);
    const items = await api.get<ApiMemory[]>(`/api/v1/memories/recall?${params.toString()}`);
    return items.map(mapMemoryFromApi);
  };

  const reflectCustomerMemory: AppState["reflectCustomerMemory"] = async (customerId, query) => {
    if (!backendMode) {
      return {
        reflection: "Demo reflection: Cross-warehouse replacement resolved similar delivery delays faster than repeat promises.",
        verified_promises: [],
      };
    }
    const params = new URLSearchParams({ customer_id: customerId, query });
    return api.get<{ reflection: string; verified_promises: unknown[] }>(`/memory/reflect?${params.toString()}`);
  };

  const fetchRecommendation: AppState["fetchRecommendation"] = async (customerId, category, issue) => {
    if (!backendMode) {
      return {
        suggested_action: "Offer a cross-warehouse replacement only after delivery evidence is confirmed.",
        reason: "Demo mode recommendation.",
        supporting_memories: memories.slice(0, 2).map((m) => m.id),
        successful_memory: memories.find((m) => m.outcome === "Successful")?.id ?? null,
        failed_memory: memories.find((m) => m.outcome === "Failed")?.id ?? null,
        confidence: 88,
        human_approval_required: true,
      };
    }
    return api.post<RecommendationResult>("/api/v1/recommendations", {
      customer_id: customerId,
      category,
      issue,
    });
  };

  const approveRecommendation: AppState["approveRecommendation"] = async (input) => {
    if (!backendMode) {
      if (!input.approved) return { approved: false, commitment: null };
      const c = await createCommitment({
        customerId: input.customerId || "C-1042",
        orderId: input.orderId || "ORD-88213",
        promise: input.suggested_action,
        owner: input.owner || "Dev Patel",
        department: input.department || "Logistics",
        deadline: input.deadline || "May 22, 2026 · 12:00 PM",
      });
      return { approved: true, commitment: c };
    }
    const res = await api.post<{ approved: boolean; commitment: ApiCommitment | null }>(
      "/api/v1/recommendations/approve",
      {
        approved: input.approved,
        suggested_action: input.suggested_action,
        customer_id: input.customerId,
        order_id: input.orderId,
        owner: input.owner,
        department: input.department,
        deadline: input.deadline,
      },
    );
    const mapped = res.commitment ? mapCommitment(res.commitment) : null;
    if (mapped) {
      setCommitments((current) => [mapped, ...current.filter((item) => item.id !== mapped.id)]);
    }
    await refreshOpsSummary();
    return { approved: res.approved, commitment: mapped };
  };

  const createCommitment: AppState["createCommitment"] = async (input) => {
    if (backendMode) {
      const created = await api.post<ApiCommitment>("/api/v1/commitments", {
        customer_id: input.customerId,
        order_id: input.orderId,
        ticket_id: input.ticketId,
        promise: input.promise,
        owner: input.owner,
        department: input.department,
        deadline: input.deadline,
        deadline_date: input.deadlineDate,
      });
      const commitment = mapCommitment(created);
      setCommitments((current) => [commitment, ...current.filter((item) => item.id !== commitment.id)]);
      await refreshOpsSummary();
      return commitment;
    }
    const commitment: Commitment = { ...input, id: `COM-${242 + commitments.length}`, status: "Pending", evidenceStatus: "Not Checked", evidence: "No synthetic business record checked yet.", evidenceReference: "Pending synthetic review", createdAt: "Just now", history: ["Created as Pending"] };
    setCommitments((current) => [commitment, ...current]);
    return commitment;
  };

  const updateCommitment: AppState["updateCommitment"] = async (id, updates) => {
    if (backendMode) {
      const updated = await api.patch<ApiCommitment>(`/api/v1/commitments/${encodeURIComponent(id)}`, updates);
      const commitment = mapCommitment(updated);
      setCommitments((current) => current.map((item) => (item.id === id ? commitment : item)));
      await refreshOpsSummary();
      return;
    }
    setCommitments((current) => current.map((item) => (item.id === id ? { ...item, ...updates, history: [...item.history, "Details updated · Just now"] } : item)));
  };

  const deleteCommitment: AppState["deleteCommitment"] = async (id) => {
    if (backendMode) {
      await api.delete(`/api/v1/commitments/${encodeURIComponent(id)}`);
      setCommitments((current) => current.filter((item) => item.id !== id));
      await refreshOpsSummary();
      return;
    }
    setCommitments((current) => current.filter((item) => item.id !== id));
  };

  const verifyCommitment: AppState["verifyCommitment"] = async (id, result, evidence) => {
    if (backendMode) {
      const source = result === "Insufficient Evidence" ? "Incomplete synthetic record" : "Carrier or billing verification record";
      const updated = await api.post<ApiCommitment>(`/api/v1/commitments/${encodeURIComponent(id)}/verify`, {
        result,
        source,
        evidence: evidence || "Evidence result recorded via PromiseKeeper workspace.",
      });
      const commitment = mapCommitment(updated);
      setCommitments((current) => current.map((item) => (item.id === id ? commitment : item)));
      await refreshOpsSummary();
      return;
    }
    setCommitments((current) => current.map((item) => (item.id === id ? { ...item, status: result, evidenceStatus: result === "Insufficient Evidence" ? "Insufficient" : "Verified", evidence: evidence || item.evidence } : item)));
  };

  const verifyCommitmentEvidence: AppState["verifyCommitmentEvidence"] = async (id) => {
    if (!backendMode) return;
    const updated = await api.post<ApiCommitment>(`/api/v1/commitments/${encodeURIComponent(id)}/verify-evidence`, {});
    const commitment = mapCommitment(updated);
    setCommitments((current) => current.map((item) => (item.id === id ? commitment : item)));
    await refreshOpsSummary();
  };

  const retainCommitment: AppState["retainCommitment"] = async (commitmentId) => {
    if (backendMode) {
      const created = await api.post<ApiMemory>(`/api/v1/memories/retain/${encodeURIComponent(commitmentId)}`, {});
      const memory = mapMemoryFromApi(created);
      setMemories((current) => [memory, ...current.filter((item) => item.id !== memory.id)]);
      await refreshOpsSummary();
      return;
    }
    const commitment = commitments.find((item) => item.id === commitmentId);
    if (!commitment) return;
    const memory: Memory = { id: `MEM-${commitmentId}`, customerId: commitment.customerId, issue: commitment.promise, category: commitment.department === "Billing" ? "Refund" : "Delivery Delay", action: commitment.promise, department: commitment.department, resolutionMethod: "Verified action", outcome: commitment.status === "Fulfilled" ? "Successful" : "Failed", relevance: 84, lesson: "Retained case outcome.", date: "Just now" };
    setMemories((current) => [memory, ...current]);
  };

  const addLesson: AppState["addLesson"] = async (input) => {
    if (backendMode) {
      const created = await api.post<ApiLesson>("/api/v1/lessons", {
        title: input.title,
        observation: input.observation,
        supporting_memory_ids: input.supportingMemoryIds,
        pattern: input.pattern,
        improvement: input.improvement,
      });
      const lesson = mapLesson(created);
      setLessons((current) => [lesson, ...current]);
      await refreshOpsSummary();
      return lesson;
    }
    const lesson: Lesson = { ...input, id: `LES-${String(lessons.length + 1).padStart(3, "0")}`, created: "Just now" };
    setLessons((current) => [lesson, ...current]);
    return lesson;
  };

  const addActivity: AppState["addActivity"] = async (activity) => {
    setActivities((current) => [{ ...activity, id: createUniqueId("ACT") }, ...current]);
  };

  const addMessage: AppState["addMessage"] = async (ticketId, text) => {
    if (backendMode) {
      const created = await api.post<ApiMessage>(`/api/v1/tickets/${encodeURIComponent(ticketId)}/messages`, { text, sender: "agent" });
      const msg = mapMessage(created);
      setMessages((current) => [...current, msg]);
      return;
    }
    setMessages((current) => [...current, { id: createUniqueId("MSG"), ticketId, sender: "agent", text, time: "Just now" }]);
  };

  const addTicket: AppState["addTicket"] = async (input) => {
    if (backendMode) {
      const created = await api.post<ApiTicket>("/api/v1/tickets", {
        customer_id: input.customerId,
        order_id: input.orderId || undefined,
        category: input.category,
        description: input.description,
        priority: input.priority,
        employee: input.employee,
        department: input.department,
      });
      const ticket = mapTicket(created);
      setTickets((current) => [ticket, ...current]);
      setSelectedCustomerId(ticket.customerId);
      await refreshOpsSummary();
      return ticket;
    }
    const ticket: Ticket = { ...input, id: `TKT-${5013 + tickets.length}` };
    setTickets((current) => [ticket, ...current]);
    setSelectedCustomerId(ticket.customerId);
    return ticket;
  };

  const createRefundRequest: AppState["createRefundRequest"] = async (customerId, orderId, amount, reason) => {
    if (backendMode) {
      const created = await api.post<ApiRefund>("/api/v1/refunds", {
        customer_id: customerId,
        order_id: orderId,
        amount,
        reason,
      });
      setRefunds((current) => [mapRefund(created), ...current]);
      const updatedOrder = await api.get<ApiOrder>(`/api/v1/orders/${encodeURIComponent(orderId)}`);
      setOrders((current) => current.map((o) => (o.id === orderId ? mapOrder(updatedOrder) : o)));
      await refreshOpsSummary();
      return;
    }
    setOrders((current) => current.map((o) => (o.id === orderId ? { ...o, refundStatus: "Requested" } : o)));
  };

  const updateOrder: AppState["updateOrder"] = async (id, updates) => {
    if (backendMode) {
      const updated = await api.patch<ApiOrder>(`/api/v1/orders/${encodeURIComponent(id)}`, {
        refund_status: updates.refundStatus,
        replacement_status: updates.replacementStatus,
        status: updates.status,
      });
      const mapped = mapOrder(updated);
      setOrders((current) => current.map((item) => (item.id === id ? mapped : item)));
      await refreshOpsSummary();
      return;
    }
    setOrders((current) => current.map((order) => (order.id === id ? { ...order, ...updates } : order)));
  };

  const resetDemo = () => {
    localStorage.removeItem(STORAGE_KEY);
    setCustomers(initialCustomers);
    setOrders(initialOrders);
    setCommitments(initialCommitments);
    setMemories(initialMemories);
    setActivities(initialActivities);
    setMessages(initialMessages);
    setLessons(initialLessons);
    setVerifications(initialVerifications);
    setNotifications(initialNotifications);
    setTickets(initialTickets);
    setSelectedCustomerId("C-1042");
  };

  const value = useMemo(
    () => ({
      customers, orders, refunds, tickets, messages, commitments, memories, lessons,
      verifications, activities, notifications, analyticsOverview, selectedCustomerId,
      setSelectedCustomerId, isWorkspaceLoading, workspaceError, refreshWorkspace,
      loadTicketMessages, draftAISupportReply, recallMemories, reflectCustomerMemory,
      fetchRecommendation, approveRecommendation, createCommitment, updateCommitment,
      deleteCommitment, verifyCommitment, verifyCommitmentEvidence, retainCommitment,
      addLesson, addActivity, addMessage, addTicket, createRefundRequest, updateOrder, resetDemo,
    }),
    [customers, orders, refunds, tickets, messages, commitments, memories, lessons, verifications, activities, notifications, analyticsOverview, selectedCustomerId, isWorkspaceLoading, workspaceError, refreshWorkspace, refreshOpsSummary],
  );

  return <PromiseKeeperContext.Provider value={value}>{children}</PromiseKeeperContext.Provider>;
}

export function usePromiseKeeper() {
  const context = useContext(PromiseKeeperContext);
  if (!context) throw new Error("usePromiseKeeper must be used within PromiseKeeperProvider");
  return context;
}
