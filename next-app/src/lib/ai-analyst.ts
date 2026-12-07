export interface DatasetMetadata {
  dataset_id: string;
  original_filename: string;
  file_format: "csv" | "xlsx" | "xls";
  file_size: number;
  total_rows: number;
  total_columns: number;
  column_names: string[];
  data_types: Record<string, string>;
  uploaded_at: string;
}

export interface DatasetListResponse {
  items: DatasetMetadata[];
  total: number;
}

export interface DatasetPreviewResponse {
  metadata: DatasetMetadata;
  column_names: string[];
  data_types: Record<string, string>;
  rows: Array<Record<string, unknown>>;
  limit: number;
  offset: number;
  returned_rows: number;
}

export interface GroundedText {
  text: string;
  evidence_ids: string[];
}

export interface SupportingMetric {
  evidence_id: string;
  kind: string;
  label: string;
  value: string | number | boolean | null;
  unit?: string | null;
  source_columns: string[];
  details: Record<string, string | number | boolean | null>;
  description?: string | null;
}

export interface ChatMessage {
  message_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  facts: GroundedText[];
  possible_explanations: GroundedText[];
  recommended_actions: GroundedText[];
  missing_information: GroundedText[];
  supporting_metrics: SupportingMetric[];
  limitations: string[];
}

export interface ConversationSummary {
  conversation_id: string;
  dataset_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  last_message: string | null;
}

export interface ConversationListResponse {
  dataset_id: string;
  total: number;
  items: ConversationSummary[];
}

export interface ConversationHistoryResponse {
  dataset_id: string;
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface ChatTurnResponse {
  dataset_id: string;
  conversation_id: string;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
  model: string;
}

export async function companyIqFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/companyiq/${path.replace(/^\/+/, "")}`, {
    ...init,
    cache: "no-store",
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json") ? await response.json() : null;
  if (!response.ok) {
    const message = typeof payload?.message === "string"
      ? payload.message
      : `The request failed with status ${response.status}.`;
    throw new Error(message);
  }
  return payload as T;
}

export function formatVerifiedValue(value: SupportingMetric["value"]): string {
  if (typeof value === "number") {
    return new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 }).format(value);
  }
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return value ?? "Calculated";
}

export function suggestQuestions(dataset: DatasetMetadata): string[] {
  const columns = dataset.column_names;
  const numeric = columns.filter((name) => /int|float|numeric|decimal/i.test(dataset.data_types[name] ?? ""));
  const numericCandidates = numeric.filter((name) => !/(^|[_\s-])(id|code|sku)([_\s-]|$)/i.test(name));
  const dimension = columns.find((name) => /product|category|region|department|channel|segment/i.test(name));
  const date = columns.find((name) => /date|time|month|period/i.test(name) || /date|time/i.test(dataset.data_types[name] ?? ""));
  const measure = numericCandidates.find((name) => /revenue|sales|profit|cost|expense|salary|conversion|quantity|units|amount|spend/i.test(name))
    ?? numericCandidates[0];
  const questions = ["Summarize the most important findings in this dataset."];
  if (dimension && measure) questions.push(`Which ${dimension} performs best on ${measure}?`);
  else if (dimension) questions.push(`What stands out across ${dimension}?`);
  if (date && measure) questions.push(`What trend do you see in ${measure} over ${date}?`);
  else if (measure) questions.push(`What does the data show about ${measure}?`);
  questions.push("What data limitations should I keep in mind?");
  return questions.slice(0, 4);
}
