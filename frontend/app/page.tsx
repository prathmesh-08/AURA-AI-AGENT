"use client";

import { useEffect, useState, FormEvent } from "react";
import { useRouter } from "next/navigation";
import {
  Activity, ArrowUp, Bot, CalendarDays, Check, CheckCircle2,
  Clock3, LayoutDashboard, Loader2, Mail, MessageSquare,
  MoreHorizontal, Plus, Send, Settings, ShieldCheck, Sparkles,
  Trash2, X, Zap, ListTodo, RefreshCw, CalendarClock, FileText,
} from "lucide-react";
import { createSupabaseBrowserClient } from "@/lib/supabase/client";
import { getApiErrorMessage } from "@/lib/api-error";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

type Message = { role: "user" | "assistant"; content: string };

type CalendarEvent = {
  id: string;
  summary?: string;
  description?: string;
  location?: string;
  start_time?: string;
  end_time?: string;
  start?: { dateTime?: string; date?: string };
  end?: { dateTime?: string; date?: string };
};

type EmailDraft = {
  id: string;
  subject?: string;
  body?: string;
  to_email?: string;
  recipient?: string;
};

type AuraTask = {
  id: string;
  title: string;
  description?: string;
  priority?: string;
  status?: string;
  due_date?: string | null;
  created_at?: string;
};

type ActivityItem = {
  id?: string;
  action?: string;
  activity_type?: string;
  entity_type?: string;
  description?: string;
  details?: unknown;
  created_at?: string;
  timestamp?: string;
};

type ChatResponse = {
  aura_response?: string;
  pending_calendar_event?: CalendarEvent | null;
  pending_draft?: EmailDraft | null;
  detail?: string;
};

type PdfDocument = {
  id: string;
  filename?: string;
  file_size?: number;
  page_count?: number;
  processing_status?: "completed" | "needs_ocr" | "indexing" | "index_failed";
  created_at?: string;
};

type PdfAnswer = {
  answer?: string;
  page_numbers?: number[];
  sources?: Array<{ page_number: number; similarity?: number }>;
  retrieved_count?: number;
  sufficient_context?: boolean;
};

async function apiRequest(path: string, options: RequestInit = {}) {
  const supabase = createSupabaseBrowserClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session?.access_token) {
    window.location.replace("/login");
    throw new Error("Your session has expired. Please sign in again.");
  }

  const controller = new AbortController();
  const timeoutId = window.setTimeout(
    () => controller.abort(),
    30000,
  );

  let response: Response;
  try {
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${session.access_token}`);
    if (!(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }

    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("The request timed out. Please try again.");
    }
    throw new Error("Unable to connect to AURA. Check your network connection.");
  } finally {
    window.clearTimeout(timeoutId);
  }

  const data = await response.json().catch(() => ({})) as {
    detail?: string;
    message?: string;
    error?: { message?: string };
  };

  if (!response.ok) {
    if (response.status === 401) {
      await supabase.auth.signOut();
      window.location.replace("/login");
    }
    throw new Error(getApiErrorMessage(data, "Request failed."));
  }

  return data;
}

function getList<T>(data: unknown, keys: string[]): T[] {
  if (Array.isArray(data)) return data as T[];
  for (const key of keys) {
    if (
      typeof data === "object" &&
      data !== null &&
      key in data &&
      Array.isArray((data as Record<string, unknown>)[key])
    ) {
      return (data as Record<string, unknown[]>)[key] as T[];
    }
  }
  return [];
}

function formatDate(value?: string | null) {
  if (!value) return "No date set";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString([], {
        dateStyle: "medium",
        timeStyle: "short",
      });
}

function eventStart(event: CalendarEvent) {
  return event.start_time || event.start?.dateTime || event.start?.date;
}

function eventEnd(event: CalendarEvent) {
  return event.end_time || event.end?.dateTime || event.end?.date;
}

export default function Home() {
  const router = useRouter();
  const [conversationId, setConversationId] = useState("aura-web-session");
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Hello! I'm AURA, your AI personal assistant. I can help you manage tasks, prepare emails, and work with your Google Calendar. What would you like to do today?",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeNav, setActiveNav] = useState("Chat");
  const [pendingEvent, setPendingEvent] = useState<CalendarEvent | null>(null);
  const [pendingDraft, setPendingDraft] = useState<EmailDraft | null>(null);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [notice, setNotice] = useState("");

  const [tasks, setTasks] = useState<AuraTask[]>([]);
  const [calendarEvents, setCalendarEvents] = useState<CalendarEvent[]>([]);
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [dataLoading, setDataLoading] = useState(false);
  const [taskTitle, setTaskTitle] = useState("");
  const [taskDescription, setTaskDescription] = useState("");
  const [taskPriority, setTaskPriority] = useState("medium");
  const [taskDueDate, setTaskDueDate] = useState("");
  const [documents, setDocuments] = useState<PdfDocument[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [documentQuestion, setDocumentQuestion] = useState("");
  const [documentAnswer, setDocumentAnswer] = useState<PdfAnswer | null>(null);

  useEffect(() => {
    const saved = localStorage.getItem("aura-conversation-id");
    if (saved) {
      setConversationId(saved);
    } else {
      const id = `aura-${crypto.randomUUID()}`;
      localStorage.setItem("aura-conversation-id", id);
      setConversationId(id);
    }
  }, []);

  useEffect(() => {
    try {
      const supabase = createSupabaseBrowserClient();
      const {
        data: { subscription },
      } = supabase.auth.onAuthStateChange((event, session) => {
        if (
          event === "SIGNED_OUT" ||
          (event === "TOKEN_REFRESHED" && !session)
        ) {
          router.replace("/login");
        }
      });

      supabase.auth.getSession().then(({ data: sessionData }) => {
        if (!sessionData.session) {
          router.replace("/login");
        }
      });

      return () => subscription.unsubscribe();
    } catch {
      router.replace(
        "/login?error=auth_not_configured"
      );
      return;
    }
  }, [router]);

  async function logout() {
    try {
      const supabase = createSupabaseBrowserClient();
      await supabase.auth.signOut();
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  async function loadTasks() {
    const data = await apiRequest(
      `/tasks?conversation_key=${encodeURIComponent(conversationId)}`
    );
    setTasks(
      getList<AuraTask>(data, ["tasks", "data", "items"])
    );
  }

  async function loadCalendar() {
    const data = await apiRequest("/calendar/events?max_results=20");
    setCalendarEvents(
      getList<CalendarEvent>(data, ["events", "items", "data"])
    );
  }

  async function loadActivity() {
    const data = await apiRequest(
      `/activity?conversation_key=${encodeURIComponent(conversationId)}&limit=50`
    );
    setActivities(
      getList<ActivityItem>(
        data,
        ["activity", "activities", "logs", "items", "data"]
      )
    );
  }

  async function loadDocuments() {
    const data = await apiRequest("/documents");
    const documentList = getList<PdfDocument>(data, ["documents", "data", "items"]);
    setDocuments(documentList);
  }

  async function refreshCurrentPage() {
    if (!conversationId) return;
    setDataLoading(true);
    setNotice("");

    try {
      if (activeNav === "Tasks") await loadTasks();
      if (activeNav === "Calendar") await loadCalendar();
      if (activeNav === "Activity") await loadActivity();
      if (activeNav === "Documents") await loadDocuments();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to load data.");
    } finally {
      setDataLoading(false);
    }
  }

  useEffect(() => {
    if (
      conversationId &&
      ["Tasks", "Calendar", "Activity", "Documents"].includes(activeNav)
    ) {
      refreshCurrentPage();
    }
    // Data is refreshed when the user opens one of these workspace sections.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeNav, conversationId]);

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = input.trim();
    if (!message || loading) return;

    setMessages((previous) => [...previous, { role: "user", content: message }]);
    setLoading(true);
    setNotice("");

    try {
      const data: ChatResponse = await apiRequest("/chat", {
        method: "POST",
        body: JSON.stringify({
          conversation_id: conversationId,
          message,
        }),
      });

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.aura_response || "Your request has been processed.",
        },
      ]);

      if (data.pending_calendar_event) {
        setPendingEvent(data.pending_calendar_event);
      } else {
        setPendingEvent(null);
      }
      if (data.pending_draft) {
        setPendingDraft(data.pending_draft);
      } else {
        setPendingDraft(null);
      }
      setInput("");
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content:
            error instanceof Error
              ? `AURA couldn't complete that request: ${error.message}`
              : "AURA couldn't complete that request.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function processApproval(type: "calendar" | "email", id: string) {
    const key = `${type}-${id}`;
    if (actionLoading) return;
    setActionLoading(key);
    setNotice("");

    try {
      const endpoint =
        type === "calendar"
          ? `/calendar/events/${id}/approve`
          : `/gmail/drafts/${id}/approve`;
      await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify({ conversation_key: conversationId }),
      });

      if (type === "calendar") {
        setPendingEvent(null);
        setNotice("Calendar event created successfully.");
      } else {
        setPendingDraft(null);
        setNotice("Email draft saved successfully.");
      }
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "The action failed.");
    } finally {
      setActionLoading(null);
    }
  }

  async function rejectApproval(type: "calendar" | "email", id: string) {
    const key = `${type}-${id}`;
    if (actionLoading) return;
    setActionLoading(key);
    setNotice("");

    try {
      const endpoint =
        type === "calendar"
          ? `/calendar/events/${id}/reject`
          : `/gmail/drafts/${id}/reject`;
      await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify({ conversation_key: conversationId }),
      });

      if (type === "calendar") setPendingEvent(null);
      else setPendingDraft(null);

      setNotice("Request rejected successfully.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "The action failed.");
    } finally {
      setActionLoading(null);
    }
  }

  async function createTask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!taskTitle.trim() || actionLoading === "create-task") return;

    setActionLoading("create-task");
    setNotice("");

    try {
      await apiRequest("/tasks", {
        method: "POST",
        body: JSON.stringify({
          conversation_key: conversationId,
          title: taskTitle.trim(),
          description: taskDescription.trim(),
          priority: taskPriority,
          due_date: taskDueDate || null,
        }),
      });

      setTaskTitle("");
      setTaskDescription("");
      setTaskPriority("medium");
      setTaskDueDate("");
      await loadTasks();
      setNotice("Task created successfully.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not create task.");
    } finally {
      setActionLoading(null);
    }
  }

  async function completeTask(taskId: string) {
    setActionLoading(`complete-${taskId}`);
    setNotice("");

    try {
      await apiRequest(
        `/tasks/${taskId}/complete?conversation_key=${encodeURIComponent(conversationId)}`,
        { method: "POST" }
      );
      await loadTasks();
      setNotice("Task marked as completed.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not complete task.");
    } finally {
      setActionLoading(null);
    }
  }

  async function deleteTask(taskId: string) {
    if (!window.confirm("Are you sure you want to delete this task?")) return;

    setActionLoading(`delete-${taskId}`);
    setNotice("");

    try {
      await apiRequest(
        `/tasks/${taskId}?conversation_key=${encodeURIComponent(conversationId)}`,
        { method: "DELETE" }
      );
      await loadTasks();
      setNotice("Task deleted successfully.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not delete task.");
    } finally {
      setActionLoading(null);
    }
  }

  async function uploadDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (actionLoading === "upload-document") return;

    const form = event.currentTarget;
    const input = form.elements.namedItem("pdf-file") as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;

    setActionLoading("upload-document");
    setNotice("");

    try {
      const formData = new FormData();
      formData.append("file", file);
      await apiRequest("/documents/upload", {
        method: "POST",
        body: formData,
      });
      form.reset();
      await loadDocuments();
      setNotice("PDF uploaded and processed.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not upload PDF.");
    } finally {
      setActionLoading(null);
    }
  }

  async function askDocumentQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = documentQuestion.trim();
    if (!selectedDocumentId || !question || actionLoading === "ask-document") return;

    setActionLoading("ask-document");
    setNotice("");
    setDocumentAnswer(null);

    try {
      const data = await apiRequest(
        `/documents/${selectedDocumentId}/question`,
        {
          method: "POST",
          body: JSON.stringify({ question }),
        }
      ) as PdfAnswer;
      setDocumentAnswer(data);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not answer the PDF question.");
    } finally {
      setActionLoading(null);
    }
  }

  async function deleteDocument(documentId: string) {
    if (actionLoading) return;
    if (!window.confirm("Delete this PDF from AURA?")) return;

    setActionLoading(`delete-document-${documentId}`);
    setNotice("");

    try {
      await apiRequest(`/documents/${documentId}`, { method: "DELETE" });
      if (selectedDocumentId === documentId) {
        setSelectedDocumentId("");
        setDocumentAnswer(null);
      }
      await loadDocuments();
      setNotice("Document deleted.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not delete document.");
    } finally {
      setActionLoading(null);
    }
  }

  function newChat() {
    const id = `aura-${crypto.randomUUID()}`;
    localStorage.setItem("aura-conversation-id", id);
    setConversationId(id);
    setMessages([
      {
        role: "assistant",
        content: "New conversation started. What can I help you accomplish?",
      },
    ]);
    setPendingEvent(null);
    setPendingDraft(null);
    setNotice("");
    setActiveNav("Chat");
  }

  const navItems = [
    { name: "Overview", icon: LayoutDashboard },
    { name: "Chat", icon: MessageSquare },
    { name: "Tasks", icon: ListTodo },
    { name: "Calendar", icon: CalendarDays },
    { name: "Documents", icon: FileText },
    { name: "Email", icon: Mail },
    { name: "Activity", icon: Activity },
  ];

  const isChat = activeNav === "Chat" || activeNav === "Overview";
  const pendingCount = Number(!!pendingEvent) + Number(!!pendingDraft);

  function renderDocumentsPage() {
    return (
      <div className="data-page">
        <div className="page-heading-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> DOCUMENT UNDERSTANDING</div>
            <h1>PDF documents</h1>
            <p>Upload a PDF, select it, and ask grounded questions.</p>
          </div>
          <button className="refresh-button" onClick={refreshCurrentPage} disabled={dataLoading}>
            <RefreshCw size={15} className={dataLoading ? "spin" : ""} /> Refresh
          </button>
        </div>

        <form className="task-create-card" onSubmit={uploadDocument}>
          <div className="section-title"><FileText size={17} /> Upload a PDF</div>
          <input
            className="data-input"
            type="file"
            name="pdf-file"
            accept="application/pdf,.pdf"
          />
          <button
            className="primary-button"
            type="submit"
            disabled={actionLoading === "upload-document"}
          >
            {actionLoading === "upload-document" ? <Loader2 size={15} className="spin" /> : <FileText size={15} />}
            Upload PDF
          </button>
        </form>

        <div className="data-section-heading">
          <h2>Your documents</h2>
          <span>{documents.length} items</span>
        </div>

        {dataLoading ? (
          <div className="data-empty"><Loader2 className="spin" size={22} /> Loading documents...</div>
        ) : documents.length === 0 ? (
          <div className="data-empty">
            <FileText size={28} />
            <strong>No PDF documents yet</strong>
            <span>Upload a PDF to begin document Q&A.</span>
          </div>
        ) : (
          <div className="document-list">
            {documents.map((document) => (
              <div
                role="button"
                tabIndex={0}
                className={`document-card ${selectedDocumentId === document.id ? "selected" : ""}`}
                key={document.id}
                onClick={() => {
                  setSelectedDocumentId(document.id);
                  setDocumentAnswer(null);
                  setDocumentQuestion("");
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    setSelectedDocumentId(document.id);
                    setDocumentAnswer(null);
                    setDocumentQuestion("");
                  }
                }}
              >
                <FileText size={18} />
                <div>
                  <h3>{document.filename || "Untitled PDF"}</h3>
                  <p>
                    {document.page_count || 0} pages ·{" "}
                    {document.processing_status === "needs_ocr"
                      ? "Scanned text unavailable"
                      : document.processing_status === "indexing"
                        ? "Semantic indexing in progress"
                        : document.processing_status === "index_failed"
                          ? "Semantic indexing failed"
                          : "Indexed and ready"}
                  </p>
                </div>
                <button
                  type="button"
                  className="small-action delete-action"
                  aria-label="Delete document"
                  onClick={(event) => {
                    event.stopPropagation();
                    void deleteDocument(document.id);
                  }}
                >
                  {actionLoading === `delete-document-${document.id}` ? (
                    <Loader2 size={15} className="spin" />
                  ) : (
                    <Trash2 size={15} />
                  )}
                </button>
              </div>
            ))}
          </div>
        )}

        {selectedDocumentId && (
          <form className="task-create-card document-question" onSubmit={askDocumentQuestion}>
            <div className="section-title"><Bot size={17} /> Ask about this PDF</div>
            <textarea
              className="data-input data-textarea"
              value={documentQuestion}
              onChange={(event) => setDocumentQuestion(event.target.value)}
              placeholder="Ask about a fact, summary, definition, or important point..."
              rows={3}
            />
            <button
              className="primary-button"
              type="submit"
              disabled={!documentQuestion.trim() || actionLoading === "ask-document"}
            >
              {actionLoading === "ask-document" ? <Loader2 size={15} className="spin" /> : <Send size={15} />}
              Ask AURA
            </button>
            {documentAnswer && (
              <div className="document-answer">
                <strong>Answer</strong>
                <p>{documentAnswer.answer}</p>
                {documentAnswer.page_numbers && documentAnswer.page_numbers.length > 0 ? (
                  <span>
                    Pages: {documentAnswer.page_numbers.join(", ")}
                  </span>
                ) : (
                  <span>No specific page reference could be identified.</span>
                )}
                {documentAnswer.sources && documentAnswer.sources.length > 0 && (
                  <span>
                    Retrieved sources: {documentAnswer.sources
                      .map((source) => `Page ${source.page_number}`)
                      .join(", ")}
                  </span>
                )}
                {typeof documentAnswer.retrieved_count === "number" && (
                  <span>{documentAnswer.retrieved_count} relevant chunk(s) retrieved</span>
                )}
              </div>
            )}
          </form>
        )}
      </div>
    );
  }

  function renderTaskPage() {
    return (
      <div className="data-page">
        <div className="page-heading-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> WORK MANAGEMENT</div>
            <h1>My Tasks</h1>
            <p>Organize your work and track what needs to get done.</p>
          </div>
          <button className="refresh-button" onClick={refreshCurrentPage} disabled={dataLoading}>
            <RefreshCw size={15} className={dataLoading ? "spin" : ""} /> Refresh
          </button>
        </div>

        <form className="task-create-card" onSubmit={createTask}>
          <div className="section-title"><Plus size={17} /> Create a new task</div>
          <input
            className="data-input"
            value={taskTitle}
            onChange={(e) => setTaskTitle(e.target.value)}
            placeholder="Task title"
            required
          />
          <textarea
            className="data-input data-textarea"
            value={taskDescription}
            onChange={(e) => setTaskDescription(e.target.value)}
            placeholder="Description (optional)"
            rows={2}
          />
          <div className="task-form-row">
            <select
              className="data-input"
              value={taskPriority}
              onChange={(e) => setTaskPriority(e.target.value)}
            >
              <option value="low">Low priority</option>
              <option value="medium">Medium priority</option>
              <option value="high">High priority</option>
            </select>
            <input
              className="data-input"
              type="date"
              value={taskDueDate}
              onChange={(e) => setTaskDueDate(e.target.value)}
              aria-label="Due date"
            />
            <button className="primary-button" type="submit" disabled={!taskTitle.trim() || actionLoading === "create-task"}>
              {actionLoading === "create-task" ? <Loader2 size={15} className="spin" /> : <Plus size={15} />}
              Add task
            </button>
          </div>
        </form>

        <div className="task-summary">
          <div><strong>{tasks.length}</strong><span>Total tasks</span></div>
          <div><strong>{tasks.filter((t) => t.status === "completed").length}</strong><span>Completed</span></div>
          <div><strong>{tasks.filter((t) => t.status !== "completed").length}</strong><span>Pending</span></div>
        </div>

        <div className="data-section-heading">
          <h2>Your task list</h2>
          <span>{tasks.length} items</span>
        </div>

        {dataLoading ? (
          <div className="data-empty"><Loader2 className="spin" size={22} /> Loading tasks...</div>
        ) : tasks.length === 0 ? (
          <div className="data-empty">
            <ListTodo size={28} />
            <strong>No tasks yet</strong>
            <span>Create a task above or ask AURA in Chat.</span>
          </div>
        ) : (
          <div className="task-list">
            {tasks.map((task) => (
              <div className="task-card" key={task.id}>
                <div className="task-main">
                  <div className={`task-status-icon ${task.status === "completed" ? "completed" : ""}`}>
                    {task.status === "completed" ? <Check size={16} /> : <Clock3 size={16} />}
                  </div>
                  <div className="task-content">
                    <h3 className={task.status === "completed" ? "task-done" : ""}>{task.title}</h3>
                    {task.description && <p>{task.description}</p>}
                    <div className="task-meta">
                      <span className={`priority-tag priority-${(task.priority || "medium").toLowerCase()}`}>
                        {(task.priority || "medium").toUpperCase()}
                      </span>
                      <span className="status-tag">{task.status || "pending"}</span>
                      {task.due_date && <span><CalendarClock size={12} /> {formatDate(task.due_date)}</span>}
                    </div>
                  </div>
                </div>
                <div className="task-actions">
                  {task.status !== "completed" && (
                    <button
                      className="small-action complete-action"
                      title="Mark complete"
                      disabled={!!actionLoading}
                      onClick={() => completeTask(task.id)}
                    >
                      {actionLoading === `complete-${task.id}` ? <Loader2 size={15} className="spin" /> : <Check size={15} />}
                    </button>
                  )}
                  <button
                    className="small-action delete-action"
                    title="Delete task"
                    disabled={!!actionLoading}
                    onClick={() => deleteTask(task.id)}
                  >
                    {actionLoading === `delete-${task.id}` ? <Loader2 size={15} className="spin" /> : <Trash2 size={15} />}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  function renderCalendarPage() {
    return (
      <div className="data-page">
        <div className="page-heading-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> YOUR SCHEDULE</div>
            <h1>Google Calendar</h1>
            <p>Your upcoming events, gathered in one place.</p>
          </div>
          <button className="refresh-button" onClick={refreshCurrentPage} disabled={dataLoading}>
            <RefreshCw size={15} className={dataLoading ? "spin" : ""} /> Refresh
          </button>
        </div>

        {dataLoading ? (
          <div className="data-empty"><Loader2 className="spin" size={22} /> Loading calendar...</div>
        ) : calendarEvents.length === 0 ? (
          <div className="data-empty">
            <CalendarDays size={28} />
            <strong>No upcoming events found</strong>
            <span>Your Google Calendar events will appear here.</span>
          </div>
        ) : (
          <div className="calendar-list">
            {calendarEvents.map((event, index) => (
              <div className="calendar-card" key={event.id || index}>
                <div className="calendar-date-icon"><CalendarDays size={19} /></div>
                <div className="calendar-card-content">
                  <h3>{event.summary || "Untitled event"}</h3>
                  <div className="calendar-time">
                    <Clock3 size={13} />
                    {formatDate(eventStart(event))}
                    {eventEnd(event) && ` – ${formatDate(eventEnd(event))}`}
                  </div>
                  {event.location && <p>{event.location}</p>}
                  {event.description && <p>{event.description}</p>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  function renderActivityPage() {
    return (
      <div className="data-page">
        <div className="page-heading-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> WORKSPACE HISTORY</div>
            <h1>Activity history</h1>
            <p>Review the actions AURA has performed in this conversation.</p>
          </div>
          <button className="refresh-button" onClick={refreshCurrentPage} disabled={dataLoading}>
            <RefreshCw size={15} className={dataLoading ? "spin" : ""} /> Refresh
          </button>
        </div>

        {dataLoading ? (
          <div className="data-empty"><Loader2 className="spin" size={22} /> Loading activity...</div>
        ) : activities.length === 0 ? (
          <div className="data-empty">
            <Activity size={28} />
            <strong>No activity recorded yet</strong>
            <span>Task and workflow activity will appear here.</span>
          </div>
        ) : (
          <div className="activity-list">
            {activities.map((item, index) => {
              const description =
                item.description ||
                item.action ||
                item.activity_type ||
                "Workspace activity";
              const date = item.created_at || item.timestamp;
                const detailText =
                  typeof item.details === "string"
                    ? item.details
                    : item.details
                      ? JSON.stringify(item.details)
                      : "";
              return (
                <div className="activity-card" key={item.id || index}>
                  <div className="activity-icon"><CheckCircle2 size={17} /></div>
                  <div className="activity-content">
                    <strong>{String(description).replaceAll("_", " ")}</strong>
                    {item.entity_type && <span>{item.entity_type}</span>}
                    {detailText && <p>{detailText}</p>}
                    {date && <small>{formatDate(date)}</small>}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  return (
    <main className="aura-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Sparkles size={22} /></div>
          <div>
            <div className="brand-name">AURA<span>.</span></div>
            <div className="brand-caption">PERSONAL AI WORKSPACE</div>
          </div>
        </div>

        <button className="new-chat-button" onClick={newChat}>
          <Plus size={17} /> <span>New conversation</span>
          <span className="shortcut">Ctrl K</span>
        </button>

        <div className="nav-label">WORKSPACE</div>
        <nav className="navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.name}
                className={`nav-item ${activeNav === item.name ? "active" : ""}`}
                onClick={() => {
                  setActiveNav(item.name);
                  setNotice("");
                }}
              >
                <Icon size={18} strokeWidth={1.8} />
                <span>{item.name}</span>
                {item.name === "Chat" && <span className="nav-dot" />}
              </button>
            );
          })}
        </nav>

        <div className="nav-label history-label">RECENT CONVERSATIONS</div>
        <div className="history-item active-history"><MessageSquare size={15} /><span>Current conversation</span></div>
        <div className="history-item"><MessageSquare size={15} /><span>Plan my day</span></div>
        <div className="history-item"><MessageSquare size={15} /><span>Project assistance</span></div>

        <div className="sidebar-bottom">
          <div className="upgrade-card">
            <div className="upgrade-icon"><Zap size={17} /></div>
            <div><strong>Your workspace</strong><p>Built to help you do more.</p></div>
          </div>
          <button className="profile-row" onClick={logout}>
            <div className="avatar">P</div>
            <div className="profile-info"><strong>My Workspace</strong><span>Personal account</span></div>
            <MoreHorizontal size={19} />
          </button>
        </div>
      </aside>

      <section className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span><span className="breadcrumb-slash">/</span><strong>{activeNav}</strong>
          </div>
          <div className="topbar-right">
            <div className="connection-status"><span className="status-dot" /> AI workspace</div>
            <button className="icon-button" title="Settings" onClick={() => setActiveNav("Settings")}><Settings size={18} /></button>
            <div className="top-avatar">P</div>
          </div>
        </header>

        <div className="workspace-content">
          {isChat ? (
            <div className="chat-column">
              <div className="chat-heading">
                <div>
                  <div className="eyebrow"><span className="eyebrow-line" /> YOUR INTELLIGENT WORKSPACE</div>
                  <h1>{activeNav === "Overview" ? "Welcome to AURA." : "How can I help you?"}</h1>
                  <p>Your AI assistant for thinking, planning and getting things done.</p>
                </div>
                <div className="model-pill"><span className="model-spark"><Sparkles size={14} /></span>AURA AI</div>
              </div>

              <div className="conversation">
                {messages.map((message, index) => (
                  <div className={`message-row ${message.role}`} key={index}>
                    {message.role === "assistant" ? (
                      <div className="message-avatar"><Sparkles size={17} /></div>
                    ) : (
                      <div className="user-message-avatar">P</div>
                    )}
                    <div className="message-content">
                      <div className="message-author">
                        {message.role === "assistant" ? "AURA" : "You"}
                        {message.role === "assistant" && <span className="ai-tag">AI</span>}
                      </div>
                      <div className="message-text">{message.content}</div>
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="message-row assistant">
                    <div className="message-avatar"><Sparkles size={17} /></div>
                    <div className="message-content">
                      <div className="message-author">AURA <span className="ai-tag">AI</span></div>
                      <div className="typing-indicator"><span /><span /><span /><small>Thinking...</small></div>
                    </div>
                  </div>
                )}
              </div>

              <div className="composer-area">
                <div className="suggestion-row">
                  <button onClick={() => setInput("What is on my calendar?")}><CalendarDays size={14} /> Check my calendar</button>
                  <button onClick={() => setInput("Show my pending tasks.")}><ListTodo size={14} /> Show my tasks</button>
                  <button onClick={() => setInput("Help me draft an email.")}><Mail size={14} /> Draft an email</button>
                </div>
                <form className="composer" onSubmit={sendMessage}>
                  <textarea
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" && !event.shiftKey) {
                        event.preventDefault();
                        event.currentTarget.form?.requestSubmit();
                      }
                    }}
                    placeholder="Message AURA... Ask anything or give it a task."
                    rows={2}
                  />
                  <div className="composer-footer">
                    <div className="composer-tools"><span className="secure-label"><ShieldCheck size={14} /> Private workspace</span></div>
                    <button className="send-button" type="submit" disabled={!input.trim() || loading}>
                      {loading ? <Loader2 size={17} className="spin" /> : <Send size={17} />}
                    </button>
                  </div>
                </form>
                <div className="composer-disclaimer">AURA can make mistakes. Review important actions before approving them.</div>
              </div>
            </div>
          ) : activeNav === "Tasks" ? (
            renderTaskPage()
          ) : activeNav === "Calendar" ? (
            renderCalendarPage()
          ) : activeNav === "Documents" ? (
            renderDocumentsPage()
          ) : activeNav === "Activity" ? (
            renderActivityPage()
          ) : (
            <div className="placeholder-page">
              <div className="placeholder-icon"><Sparkles size={24} /></div>
              <div className="eyebrow">AURA WORKSPACE</div>
              <h1>{activeNav}</h1>
              <p>Your existing AI chat and approval workflows are available in Chat.</p>
              <button className="primary-button" onClick={() => setActiveNav("Chat")}>Go to AI chat <ArrowUp size={16} /></button>
            </div>
          )}
        </div>
      </section>

      <aside className="right-panel">
        <div className="right-panel-header">
          <div><div className="panel-eyebrow">YOUR WORKSPACE</div><h2>Activity center</h2></div>
          <button className="icon-button"><MoreHorizontal size={19} /></button>
        </div>

        <div className="system-card">
          <div className="system-card-top">
            <div className="system-icon"><Bot size={20} /></div>
            <span className="system-live"><span /> ACTIVE</span>
          </div>
          <h3>AURA is ready</h3>
          <p>Your assistant is ready to help with your tasks and workflows.</p>
          <div className="system-divider" />
          <div className="system-meta"><span>AI engine</span><strong>Gemini</strong></div>
          <div className="system-meta"><span>Workspace</span><strong>Personal</strong></div>
        </div>

        <div className="panel-section-heading">
          <div><span className="section-icon"><Clock3 size={15} /></span> Pending approvals</div>
          <span className="count-badge">{pendingCount}</span>
        </div>

        {pendingEvent && (
          <div className="approval-card">
            <div className="approval-top">
              <span className="approval-type calendar-type"><CalendarDays size={14} /> CALENDAR</span>
              <span className="pending-label">PENDING</span>
            </div>
            <h3>{pendingEvent.summary || "Calendar event"}</h3>
            <p>{pendingEvent.description || "Calendar event preview awaiting your approval."}</p>
            {eventStart(pendingEvent) && <div className="approval-detail"><Clock3 size={14} />{formatDate(eventStart(pendingEvent))}</div>}
            {pendingEvent.location && <div className="approval-detail">{pendingEvent.location}</div>}
            <div className="approval-actions">
              <button disabled={!!actionLoading} onClick={() => rejectApproval("calendar", pendingEvent.id)} className="reject-button"><X size={14} /> Reject</button>
              <button disabled={!!actionLoading} onClick={() => processApproval("calendar", pendingEvent.id)} className="approve-button">
                {actionLoading === `calendar-${pendingEvent.id}` ? <Loader2 size={14} className="spin" /> : <Check size={14} />} Approve
              </button>
            </div>
          </div>
        )}

        {pendingDraft && (
          <div className="approval-card">
            <div className="approval-top">
              <span className="approval-type email-type"><Mail size={14} /> EMAIL DRAFT</span>
              <span className="pending-label">PENDING</span>
            </div>
            <h3>{pendingDraft.subject || "Email draft"}</h3>
            <p>To: {pendingDraft.to_email || pendingDraft.recipient || "Recipient"}</p>
            <div className="approval-preview">{pendingDraft.body || "Email preview awaiting your approval."}</div>
            <div className="approval-actions">
              <button disabled={!!actionLoading} onClick={() => rejectApproval("email", pendingDraft.id)} className="reject-button"><X size={14} /> Reject</button>
              <button disabled={!!actionLoading} onClick={() => processApproval("email", pendingDraft.id)} className="approve-button">
                {actionLoading === `email-${pendingDraft.id}` ? <Loader2 size={14} className="spin" /> : <Check size={14} />} Approve
              </button>
            </div>
          </div>
        )}

        {!pendingEvent && !pendingDraft && (
          <div className="empty-approvals">
            <div className="empty-icon"><CheckCircle2 size={21} /></div>
            <strong>All caught up</strong>
            <p>New approval requests will appear here for your review.</p>
          </div>
        )}

        {notice && <div className="notice-message"><CheckCircle2 size={15} /> {notice}</div>}

        <div className="panel-section-heading integrations-heading">
          <div><span className="section-icon"><Zap size={15} /></span> Connected services</div>
        </div>
        <div className="integration-row">
          <div className="integration-icon google-icon"><CalendarDays size={17} /></div>
          <div className="integration-info"><strong>Google Calendar</strong><span>Calendar workflow</span></div>
          <span className="integration-indicator" />
        </div>
        <div className="integration-row">
          <div className="integration-icon mail-icon"><Mail size={17} /></div>
          <div className="integration-info"><strong>Gmail</strong><span>Email workflow</span></div>
          <span className="integration-indicator" />
        </div>
        <div className="integration-row">
          <div className="integration-icon tasks-icon"><ListTodo size={17} /></div>
          <div className="integration-info"><strong>AURA Tasks</strong><span>Task management</span></div>
          <span className="integration-indicator" />
        </div>

        <div className="privacy-note">
          <ShieldCheck size={16} />
          <div><strong>You stay in control</strong><p>Sensitive actions require your approval.</p></div>
        </div>
      </aside>
    </main>
  );
}