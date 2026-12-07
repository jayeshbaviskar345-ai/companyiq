"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowUp,
  Bot,
  Check,
  ChevronDown,
  Clock3,
  Database,
  FileQuestion,
  LoaderCircle,
  MessageSquarePlus,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  TriangleAlert,
  UserRound,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  companyIqFetch,
  formatVerifiedValue,
  suggestQuestions,
  type ChatMessage,
  type ChatTurnResponse,
  type ConversationHistoryResponse,
  type ConversationListResponse,
  type ConversationSummary,
  type DatasetListResponse,
  type DatasetMetadata,
  type GroundedText,
  type SupportingMetric,
} from "@/lib/ai-analyst";

export function AIAnalystPage() {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [datasetsLoading, setDatasetsLoading] = useState(true);
  const [datasetError, setDatasetError] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [conversationsLoading, setConversationsLoading] = useState(false);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [failedQuestion, setFailedQuestion] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [datasetMenuOpen, setDatasetMenuOpen] = useState(false);
  const transcriptEndRef = useRef<HTMLDivElement>(null);
  const selectedDataset = datasets.find((item) => item.dataset_id === datasetId) ?? null;
  const suggestions = useMemo(
    () => selectedDataset ? suggestQuestions(selectedDataset) : [],
    [selectedDataset],
  );

  useEffect(() => {
    const controller = new AbortController();
    setDatasetsLoading(true);
    companyIqFetch<DatasetListResponse>("datasets", { signal: controller.signal })
      .then((result) => {
        setDatasets(result.items);
        setDatasetId((current) => current && result.items.some((item) => item.dataset_id === current)
          ? current
          : result.items[0]?.dataset_id ?? "");
        setDatasetError(null);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setDatasetError(cause instanceof Error ? cause.message : "Datasets could not be loaded.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setDatasetsLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    setConversationId(null);
    setMessages([]);
    setError(null);
    setFailedQuestion(null);
    setDeleteError(null);
    setConversations([]);
    if (!datasetId) return;

    const controller = new AbortController();
    setConversationsLoading(true);
    companyIqFetch<ConversationListResponse>(`datasets/${datasetId}/conversations`, { signal: controller.signal })
      .then((result) => {
        if (controller.signal.aborted) return;
        setConversations(result.items);
        setConversationId(result.items[0]?.conversation_id ?? null);
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : "Conversation history could not be loaded.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setConversationsLoading(false);
      });
    return () => controller.abort();
  }, [datasetId]);

  useEffect(() => {
    if (!datasetId || !conversationId) {
      setMessages([]);
      return;
    }
    const controller = new AbortController();
    setHistoryLoading(true);
    setError(null);
    companyIqFetch<ConversationHistoryResponse>(`datasets/${datasetId}/chat/${conversationId}`, { signal: controller.signal })
      .then((result) => {
        if (!controller.signal.aborted) setMessages(result.messages);
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : "This conversation could not be loaded.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setHistoryLoading(false);
      });
    return () => controller.abort();
  }, [datasetId, conversationId]);

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  const refreshConversations = useCallback(async (forDataset: string) => {
    const result = await companyIqFetch<ConversationListResponse>(`datasets/${forDataset}/conversations`);
    setConversations(result.items);
  }, []);

  async function sendQuestion(rawQuestion: string, isRetry = false) {
    const text = rawQuestion.trim();
    if (!text || !datasetId || sending || conversationsLoading || historyLoading) return;
    const localId = isRetry ? null : `pending-${crypto.randomUUID()}`;
    if (!isRetry) {
      setMessages((current) => [...current, {
        message_id: localId!,
        role: "user",
        content: text,
        created_at: new Date().toISOString(),
        facts: [],
        possible_explanations: [],
        recommended_actions: [],
        missing_information: [],
        supporting_metrics: [],
        limitations: [],
      }]);
      setQuestion("");
    }
    setSending(true);
    setError(null);
    setFailedQuestion(null);
    try {
      const result = await companyIqFetch<ChatTurnResponse>(`datasets/${datasetId}/chat`, {
        method: "POST",
        body: JSON.stringify({ question: text, ...(conversationId ? { conversation_id: conversationId } : {}) }),
      });
      setMessages((current) => {
        const withoutPending = localId ? current.filter((item) => item.message_id !== localId) : current;
        return [...withoutPending, result.user_message, result.assistant_message];
      });
      setConversationId(result.conversation_id);
      try {
        await refreshConversations(datasetId);
      } catch {
        setError("Your answer was saved, but the conversation list could not refresh. Reload the list to see it.");
      }
    } catch (cause) {
      if (localId) setMessages((current) => current.filter((item) => item.message_id !== localId));
      setError(cause instanceof Error ? cause.message : "The analyst could not answer. Please retry.");
      setFailedQuestion(text);
    } finally {
      setSending(false);
    }
  }

  function startNewConversation() {
    setConversationId(null);
    setMessages([]);
    setQuestion("");
    setError(null);
    setFailedQuestion(null);
    setDeleteError(null);
  }

  async function deleteCurrentConversation() {
    if (!datasetId || !conversationId) return;
    setDeleteError(null);
    try {
      await companyIqFetch<void>(`datasets/${datasetId}/chat/${conversationId}`, { method: "DELETE" });
      const remaining = conversations.filter((item) => item.conversation_id !== conversationId);
      setConversations(remaining);
      setConversationId(remaining[0]?.conversation_id ?? null);
      if (remaining.length === 0) setMessages([]);
    } catch (cause) {
      setDeleteError(cause instanceof Error ? cause.message : "This conversation could not be deleted.");
    }
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendQuestion(question);
  }

  const activeConversation = conversations.find((item) => item.conversation_id === conversationId);

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-5">
      <section className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-[0.13em] text-slate-400 uppercase">
            <Sparkles aria-hidden="true" className="size-3.5 text-[#8972e8]" />
            Dataset-grounded business analysis
          </div>
          <h2 className="text-[25px] font-semibold tracking-[-0.045em] text-[#17233d] sm:text-[28px]">AI Analyst</h2>
          <p className="mt-1.5 max-w-xl text-[12px] leading-5 text-slate-500">Ask questions about the selected dataset. Answers are based on calculated evidence, with verified figures shown separately.</p>
        </div>
        <div className="relative flex flex-wrap items-center gap-2">
          <div className="relative">
            <Button
              type="button"
              variant="outline"
              className="h-9 min-w-[220px] max-w-[min(88vw,360px)] justify-between border-slate-200 bg-white px-3 text-[11px]"
              onClick={() => setDatasetMenuOpen((open) => !open)}
              aria-expanded={datasetMenuOpen}
              disabled={datasetsLoading || datasets.length === 0 || sending || conversationsLoading || historyLoading}
            >
              <span className="flex min-w-0 items-center gap-2"><Database className="size-3.5 shrink-0 text-[#526de5]" /><span className="truncate">{datasetsLoading ? "Loading datasets…" : selectedDataset?.original_filename ?? "Select a dataset"}</span></span>
              <ChevronDown className="size-3.5 shrink-0 text-slate-400" />
            </Button>
            {datasetMenuOpen && datasets.length > 0 && (
              <div className="absolute right-0 z-30 mt-2 max-h-72 w-[min(88vw,360px)] overflow-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-[0_12px_35px_rgba(24,39,75,0.13)]">
                {datasets.map((dataset) => (
                  <button
                    key={dataset.dataset_id}
                    type="button"
                    onClick={() => { setConversationId(null); setMessages([]); setDatasetId(dataset.dataset_id); setDatasetMenuOpen(false); }}
                    className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-left transition hover:bg-slate-50"
                  >
                    <span className="min-w-0"><span className="block truncate text-xs font-medium text-slate-700">{dataset.original_filename}</span><span className="mt-0.5 block text-[10px] text-slate-400">{dataset.total_rows.toLocaleString()} rows · {dataset.total_columns} columns</span></span>
                    {dataset.dataset_id === datasetId && <Check className="size-3.5 shrink-0 text-[#526de5]" />}
                  </button>
                ))}
              </div>
            )}
          </div>
          <Button type="button" onClick={startNewConversation} disabled={!selectedDataset || sending || conversationsLoading || historyLoading} className="h-9 bg-[#526de5] px-3 text-[11px] shadow-[0_2px_5px_rgba(82,109,229,0.16)] hover:bg-[#425bd1]">
            <MessageSquarePlus className="size-3.5" />New conversation
          </Button>
        </div>
      </section>

      {datasetError && <Notice tone="error" message={datasetError} actionLabel="Retry" onAction={() => window.location.reload()} />}

      {!datasetsLoading && !datasetError && datasets.length === 0 && (
        <Card className="border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
          <div className="mx-auto max-w-xl px-5 py-14 text-center sm:py-16">
            <div className="mx-auto grid size-12 place-items-center rounded-2xl bg-[#eef1ff] text-[#526de5]"><Database className="size-5" /></div>
            <h3 className="mt-4 text-sm font-semibold text-[#17233d]">No backend datasets yet</h3>
            <p className="mx-auto mt-2 max-w-md text-xs leading-5 text-slate-500">Upload a CSV or Excel file from Data Sources first. Once the CompanyIQ API has stored it, refresh this page to ask grounded questions about the uploaded data.</p>
            <Link href="/data-sources" className="mt-4 inline-flex rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[10px] font-medium text-slate-600 hover:border-[#a5b0ee] hover:text-[#435dcc]">Open Data Sources</Link>
          </div>
        </Card>
      )}

      {selectedDataset && (
        <div className="grid items-start gap-4 xl:grid-cols-[270px_minmax(0,1fr)]">
          <aside className="space-y-3">
            <Card className="border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3.5">
                <div><h3 className="text-xs font-semibold text-[#17233d]">Conversations</h3><p className="mt-0.5 text-[10px] text-slate-400">Saved to this dataset</p></div>
                {conversationsLoading && <LoaderCircle className="size-3.5 animate-spin text-slate-400" />}
              </div>
              <div className="max-h-[360px] space-y-1 overflow-y-auto p-2">
                {conversations.length === 0 && !conversationsLoading && <p className="px-3 py-5 text-center text-[10px] leading-4 text-slate-400">Your questions and answers will appear here.</p>}
                {conversations.map((item) => {
                  const active = item.conversation_id === conversationId;
                  return <button key={item.conversation_id} type="button" disabled={sending || historyLoading} onClick={() => setConversationId(item.conversation_id)} className={`group w-full rounded-lg px-3 py-2.5 text-left transition disabled:cursor-not-allowed disabled:opacity-60 ${active ? "bg-[#eef1ff]" : "hover:bg-slate-50"}`}>
                    <span className={`block truncate text-[11px] font-medium ${active ? "text-[#425bd1]" : "text-slate-700"}`}>{item.title}</span>
                    <span className="mt-1 flex items-center gap-1.5 text-[9px] text-slate-400"><Clock3 className="size-2.5" />{new Date(item.updated_at).toLocaleDateString()}<span>·</span>{Math.ceil(item.message_count / 2)} turns</span>
                  </button>;
                })}
              </div>
              {conversationId && <div className="border-t border-slate-100 p-2"><button type="button" disabled={sending || historyLoading} onClick={() => void deleteCurrentConversation()} className="flex h-8 w-full items-center gap-2 rounded-lg px-2.5 text-[10px] text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 disabled:cursor-not-allowed disabled:opacity-50"><Trash2 className="size-3" />Delete current conversation</button></div>}
              {deleteError && <p className="px-3 pb-3 text-[10px] text-rose-600">{deleteError}</p>}
            </Card>

            <Card className="border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
              <div className="border-b border-slate-100 px-4 py-3.5"><h3 className="text-xs font-semibold text-[#17233d]">Suggested questions</h3><p className="mt-0.5 text-[10px] text-slate-400">Based on columns in this dataset</p></div>
              <div className="space-y-1.5 p-2.5">
                {suggestions.map((suggestion) => <button key={suggestion} type="button" disabled={sending || conversationsLoading || historyLoading} onClick={() => void sendQuestion(suggestion)} className="flex w-full items-start gap-2 rounded-lg border border-transparent px-2.5 py-2 text-left text-[10px] leading-4 text-slate-600 transition hover:border-slate-200 hover:bg-slate-50 disabled:opacity-50"><Plus className="mt-0.5 size-3 shrink-0 text-[#526de5]" />{suggestion}</button>)}
              </div>
            </Card>
          </aside>

          <Card className="flex min-h-[680px] flex-col overflow-hidden border-slate-200/80 bg-white shadow-[0_3px_14px_rgba(24,39,75,0.035)]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3.5 sm:px-5">
              <div className="flex min-w-0 items-center gap-3">
                <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#eef1ff] text-[#526de5]"><Bot className="size-[18px]" /></div>
                <div className="min-w-0"><h3 className="truncate text-xs font-semibold text-[#17233d]">{activeConversation?.title ?? "New analyst conversation"}</h3><p className="mt-0.5 truncate text-[10px] text-slate-400">{selectedDataset.original_filename} · {selectedDataset.total_rows.toLocaleString()} rows</p></div>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-100 bg-emerald-50 px-2.5 py-1 text-[9px] font-medium text-emerald-700"><span className="size-1.5 rounded-full bg-emerald-500" />Grounded in calculated data</span>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto px-4 py-5 sm:px-6 sm:py-6">
              {historyLoading && <div className="flex items-center justify-center gap-2 py-16 text-xs text-slate-400"><LoaderCircle className="size-4 animate-spin" />Loading conversation…</div>}
              {!historyLoading && messages.length === 0 && <div className="mx-auto flex min-h-[360px] max-w-lg flex-col items-center justify-center py-10 text-center">
                <div className="grid size-12 place-items-center rounded-2xl bg-[#eef1ff] text-[#526de5]"><Sparkles className="size-5" /></div>
                <h4 className="mt-4 text-sm font-semibold text-[#17233d]">Start with a business question</h4>
                <p className="mt-1.5 text-[11px] leading-5 text-slate-500">I’ll use this dataset’s verified KPIs, quality results, trends, and business findings. Figures appear as linked evidence, not generated estimates.</p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  {suggestions.slice(0, 2).map((item) => <button key={item} type="button" disabled={conversationsLoading || historyLoading || sending} onClick={() => void sendQuestion(item)} className="rounded-full border border-slate-200 bg-white px-3 py-2 text-[10px] text-slate-600 transition hover:border-[#c7cff7] hover:bg-[#f7f8ff] disabled:opacity-50">{item}</button>)}
                </div>
              </div>}
              {!historyLoading && messages.map((message) => <AnalystMessage key={message.message_id} message={message} />)}
              {sending && <div className="flex items-start gap-3"><div className="grid size-8 shrink-0 place-items-center rounded-xl bg-[#eef1ff] text-[#526de5]"><Bot className="size-4" /></div><div className="rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3"><div className="flex items-center gap-2 text-[11px] text-slate-500"><LoaderCircle className="size-3.5 animate-spin text-[#526de5]" />Reviewing calculated evidence…</div></div></div>}
              <div ref={transcriptEndRef} />
            </div>

            <div className="border-t border-slate-100 bg-white px-3 py-3 sm:px-5 sm:py-4">
              {error && <div className="mb-3 flex flex-col gap-2 rounded-xl border border-rose-100 bg-rose-50/70 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between"><p className="flex items-start gap-2 text-[10px] leading-4 text-rose-700"><TriangleAlert className="mt-0.5 size-3.5 shrink-0" />{error}</p>{failedQuestion && <Button type="button" variant="outline" onClick={() => void sendQuestion(failedQuestion, true)} disabled={sending || conversationsLoading || historyLoading} className="h-7 shrink-0 border-rose-200 bg-white px-2.5 text-[10px] text-rose-700"><RefreshCw className="size-3" />Retry</Button>}</div>}
              <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-2 transition focus-within:border-[#a5b0ee] focus-within:ring-2 focus-within:ring-[#eef1ff]">
                <label htmlFor="analyst-question" className="sr-only">Ask a question about this dataset</label>
                <textarea id="analyst-question" rows={2} maxLength={2000} value={question} onChange={(event) => setQuestion(event.currentTarget.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void sendQuestion(question); } }} placeholder="Ask about performance, trends, categories, or next steps…" className="max-h-36 min-h-[52px] w-full resize-y border-0 bg-transparent px-2 py-1.5 text-xs leading-5 text-slate-700 outline-none placeholder:text-slate-400" disabled={sending || conversationsLoading || historyLoading || !selectedDataset} />
                <div className="flex items-center justify-between px-1 pt-1">
                  <span className="text-[9px] text-slate-400">Enter to send · Shift + Enter for a new line · {question.length}/2000</span>
                  <Button type="submit" size="icon" aria-label="Send question" disabled={!question.trim() || sending || conversationsLoading || historyLoading || !selectedDataset} className="size-8 rounded-lg bg-[#526de5] text-white hover:bg-[#425bd1]"><ArrowUp className="size-4" /></Button>
                </div>
              </form>
              <p className="mt-2 text-center text-[9px] leading-4 text-slate-400">Possible explanations are labeled as hypotheses. Confirm important decisions against source records and business context.</p>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

function AnalystMessage({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return <div className="flex justify-end gap-2.5"><div className="max-w-[88%] rounded-2xl rounded-tr-md bg-[#526de5] px-4 py-3 text-xs leading-5 text-white shadow-[0_3px_10px_rgba(82,109,229,0.13)]">{message.content}</div><div className="grid size-8 shrink-0 place-items-center rounded-xl bg-slate-100 text-slate-500"><UserRound className="size-4" /></div></div>;
  }
  const metrics = new Map(message.supporting_metrics.map((metric) => [metric.evidence_id, metric]));
  return <div className="flex items-start gap-3"><div className="grid size-8 shrink-0 place-items-center rounded-xl bg-[#eef1ff] text-[#526de5]"><Bot className="size-4" /></div><article className="min-w-0 max-w-[94%] space-y-3 text-xs leading-5 text-slate-700">
    <section><p>{message.content}</p><EvidenceRefs evidenceIds={evidenceForSummary(message)} metrics={metrics} /></section>
    {message.facts.length > 0 && <StatementSection title="What the data shows" items={message.facts} metrics={metrics} />}
    {message.possible_explanations.length > 0 && <StatementSection title="Possible explanations" items={message.possible_explanations} metrics={metrics} tone="violet" />}
    {message.recommended_actions.length > 0 && <StatementSection title="Actions to consider" items={message.recommended_actions} metrics={metrics} tone="blue" />}
    {message.missing_information.length > 0 && <StatementSection title="Data limitations" items={message.missing_information} metrics={metrics} tone="amber" />}
    {message.limitations.length > 0 && <details className="rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2"><summary className="cursor-pointer text-[10px] font-medium text-slate-500">About this analysis</summary><ul className="mt-2 list-disc space-y-1 pl-4 text-[9px] leading-4 text-slate-500">{message.limitations.slice(0, 5).map((note) => <li key={note}>{note}</li>)}</ul></details>}
    <p className="text-[9px] text-slate-400">{new Date(message.created_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}</p>
  </article></div>;
}

function evidenceForSummary(message: ChatMessage): string[] {
  const used = new Set([...message.facts, ...message.possible_explanations, ...message.recommended_actions, ...message.missing_information].flatMap((item) => item.evidence_ids));
  const summaryMetrics = message.supporting_metrics.filter((metric) => !used.has(metric.evidence_id));
  return summaryMetrics.slice(0, 4).map((metric) => metric.evidence_id);
}

function StatementSection({ title, items, metrics, tone = "slate" }: { title: string; items: GroundedText[]; metrics: Map<string, SupportingMetric>; tone?: "slate" | "violet" | "blue" | "amber" }) {
  const dot = tone === "violet" ? "bg-violet-400" : tone === "blue" ? "bg-[#526de5]" : tone === "amber" ? "bg-amber-400" : "bg-slate-300";
  return <section><h4 className="mb-1.5 flex items-center gap-2 text-[10px] font-semibold text-[#17233d]"><span className={`size-1.5 rounded-full ${dot}`} />{title}</h4><ul className="space-y-2">{items.map((item, index) => <li key={`${title}-${index}`} className="pl-0.5"><p>{item.text}</p><EvidenceRefs evidenceIds={item.evidence_ids} metrics={metrics} /></li>)}</ul></section>;
}

function EvidenceRefs({ evidenceIds, metrics }: { evidenceIds: string[]; metrics: Map<string, SupportingMetric> }) {
  const selected = evidenceIds.map((id) => metrics.get(id)).filter((item): item is SupportingMetric => Boolean(item));
  if (!selected.length) return null;
  return <div className="mt-2 flex flex-wrap gap-1.5">{selected.slice(0, 5).map((metric) => <span key={metric.evidence_id} title={`${metric.label}${metric.source_columns.length ? ` · ${metric.source_columns.join(", ")}` : ""}`} className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-[#e2e7ff] bg-[#f7f8ff] px-2 py-1 text-[9px] text-[#4058c2]"><span className="truncate">{metric.label}</span>{metric.value !== null && <strong className="shrink-0 tabular-nums">{formatVerifiedValue(metric.value)}{metric.unit ? ` ${metric.unit}` : ""}</strong>}</span>)}</div>;
}

function Notice({ tone, message, actionLabel, onAction }: { tone: "error"; message: string; actionLabel?: string; onAction?: () => void }) {
  return <div role="alert" className="flex flex-col gap-2 rounded-xl border border-rose-100 bg-rose-50/70 px-3.5 py-3 sm:flex-row sm:items-center sm:justify-between"><p className="flex items-start gap-2 text-[11px] leading-5 text-rose-700"><FileQuestion className="mt-0.5 size-3.5 shrink-0" />{message}</p>{actionLabel && onAction && <Button type="button" variant="outline" onClick={onAction} className="h-7 border-rose-200 bg-white px-2.5 text-[10px] text-rose-700"><RefreshCw className="size-3" />{actionLabel}</Button>}</div>;
}
