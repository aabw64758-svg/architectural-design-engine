export type Role = "USER" | "ADMIN";
export type Account = { id: string; username: string; role: Role; is_active: boolean };
export type Session = { access_token: string; expires_at: string };
export type Room = { room_type: string; count: number; min_area_m2: string; target_area_m2: string; floor: number | null };
export type Requirements = {
  site: { width: string; depth: string; main_facade: string | null; area_m2?: string; shape?: string };
  building_type: string;
  floor_count: number;
  rooms: Room[];
  budget: { amount: string; currency: string };
  min_room_counts: { room_type: string; min_count: number }[];
};
export type Project = { id: string; name: string; version: number; requirements: Requirements | null; updated_at: string };
export type RunSummary = { id: string; project_id: string; project_version: number; created_at: string; alternative_count: number };
export type Rect = { x: string; y: string; width: string; depth: string; area_m2?: string };
type Segment = { start: [string, string]; end: [string, string] };
type Space = { id: string; kind: "room" | "corridor" | "stair" | "unassigned"; bounds: Rect; room_type: string | null };
export type Plan = {
  site: Rect;
  buildable: Rect;
  entrance_side: string;
  floors: {
    level: number;
    boundary: Rect;
    spaces: Space[];
    walls: { id: string; segment: Segment; exterior: boolean }[];
    doors: { wall_id: string; segment: Segment; external_entry: boolean }[];
    windows: { wall_id: string; segment: Segment }[];
  }[];
};
export const metricLabels = {
  space_utilization: "استغلال المساحة", estimated_cost: "التكلفة التقديرية",
  natural_lighting: "الإضاءة الطبيعية", ventilation: "التهوية",
  privacy: "الخصوصية", constraint_satisfaction: "استيفاء القيود",
} as const;
export type MetricName = keyof typeof metricLabels;
export type Metric = { value: string | null; score: string | null; unit: string; note: string };
export type Check = {
  rule: { id: string; name: string; severity: string; category: string };
  status: string; measured: string | null; required: string | null; unit: string | null; reason: string;
};
export type Evaluation = Record<MetricName, Metric> & {
  budget: { currency: string; target: string; overrun_amount: string; overrun_percent: string; penalty: string } | null;
  assessment: { eligible: boolean; legal_status: string; checks: Check[] };
  constraint_coverage: { fraction: string | null };
};
export type Alternative = { alternative_id: string; plan: Plan; evaluation: Evaluation };
export type RankingEntry = {
  alternative_id: string; position: number; score: string; contributions: Partial<Record<MetricName, string>>;
};
export type Run = RunSummary & {
  requirements: Requirements;
  alternative_ids: Record<string, string>;
  result: {
    alternatives: Alternative[];
    issue: { code: string; message: string } | null;
    pareto_front_size: number;
    evaluations: number;
    placement_rejections: number;
    hard_rejections: number;
    geometry_settings: { seed: number; requested: number };
    settings: { budget_mode: "soft" | "hard"; budget_penalty_factor: string };
    ranking: { ranked: RankingEntry[] } | null;
  };
};
export type Report = {
  id: string; alternative_id: string; template_version: string; created_at: string; checksum: string; size: number;
};
export type CatalogRule = {
  id: string; name: string; description: string; version: number; active: boolean;
  category: "geometry" | "experimental" | "yemeni_legal";
  severity: "hard" | "soft";
  scope: { building_types: string[]; min_floors: number; max_floors: number };
  params: { kind: string; [key: string]: string | number | null };
  legal_source: string | null; article_reference: string | null; created_at: string;
};
export type SavedAlternative = Alternative & { id: string; project_id: string; generation_id: string };

const fieldNames: Record<string, string> = {
  width: "عرض الأرض", depth: "عمق الأرض", floor_count: "عدد الطوابق",
  min_area_m2: "المساحة الدنيا", target_area_m2: "المساحة المطلوبة", floor: "الطابق",
  amount: "الميزانية", amount_per_m2: "تكلفة المتر", currency: "العملة",
  cost_rate: "معامل التكلفة", username: "اسم المستخدم", password: "كلمة المرور", rooms: "الغرف",
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Options = { method?: "GET" | "POST" | "PATCH" | "DELETE"; response?: "blob"; body?: unknown; signal?: AbortSignal; token?: string };
export type RequestApi = <T>(path: string, options?: Omit<Options, "token">) => Promise<T>;
export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method: options.method ?? "GET", signal: options.signal, cache: "no-store",
    headers: {
      ...(options.body === undefined ? {} : { "Content-Type": "application/json" }),
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (response.status === 204) return undefined as T;
  if (response.ok && options.response === "blob") return await response.blob() as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const issue = data?.errors?.[0] as { location?: (string | number)[]; message?: string } | undefined;
    const field = issue?.location?.at(-1);
    const label = typeof field === "string" ? fieldNames[field] : undefined;
    const message = issue?.message ?? (label ? `تحقق من حقل «${label}».` : data?.detail);
    throw new ApiError(response.status, typeof message === "string" ? message : "تعذّر تنفيذ الطلب. حاول مرة أخرى.");
  }
  if (data === null) throw new Error("استجابة الخدمة غير صالحة.");
  return data as T;
}

export function message(error: unknown) {
  if (error instanceof ApiError) return error.message;
  return "تعذّر الاتصال بالخادم. تحقق من تشغيل الخدمات وحاول مرة أخرى.";
}

const numberFormat = new Intl.NumberFormat("ar", { maximumFractionDigits: 2 });
export function number(value: string | number, precision = 2) {
  const format = precision === 2 ? numberFormat : new Intl.NumberFormat("ar", { maximumFractionDigits: precision });
  return format.format(Number(value));
}
