import { useState, type FormEvent } from "react";
import { ErrorNotice, Load, useResource } from "../components/common";
import { message, number, type CatalogRule, type RequestApi } from "../services/api";
import { Pagination } from "./Projects";

const kinds = {
  min_room_area: { label: "أدنى مساحة الغرفة (م²)", key: "area_m2", room: "optional" },
  min_room_count: { label: "أدنى عدد للغرف", key: "count", room: "required" },
  max_floor_count: { label: "أقصى عدد طوابق", key: "count" },
  max_footprint_ratio: { label: "أقصى نسبة لبصمة الأرضي", key: "ratio" },
  max_floor_area_ratio: { label: "أقصى نسبة لمجموع المساحات", key: "ratio" },
  min_setback: { label: "أدنى ارتداد (م)", key: "distance_m" },
  max_height: { label: "أقصى ارتفاع (م)", key: "height_m" },
  min_glazing_ratio: { label: "أدنى نسبة زجاج", key: "ratio", room: "optional" },
  min_openable_ratio: { label: "أدنى نسبة فتح للتهوية", key: "ratio", room: "optional" },
  max_cost: { label: "أقصى تكلفة", key: "amount" },
} as const;
type Kind = keyof typeof kinds;
const categories = { geometry: "هندسي", experimental: "تجريبي", yemeni_legal: "قانوني يمني" } as const;
const sides = { front: "أمامي", rear: "خلفي", left: "يسار", right: "يمين", north: "شمال", south: "جنوب", east: "شرق", west: "غرب" };
const read = (form: FormData, key: string) => String(form.get(key) ?? "").trim();

function ruleLimit(rule: CatalogRule) {
  const spec = kinds[rule.params.kind as Kind];
  if (!spec) return rule.params.kind;
  const limit = rule.params[spec.key];
  return `${spec.label} · ${limit === null ? "—" : number(limit, 6)}`;
}

export function RuleCatalog({ request }: { request: RequestApi }) {
  const [page, setPage] = useState(0);
  const [editing, setEditing] = useState<CatalogRule>();
  const [history, setHistory] = useState("");
  const [notice, setNotice] = useState("");
  const [serial, setSerial] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const query = useResource<CatalogRule[]>(request, `/admin/constraints?offset=${page * 20}&limit=20`);

  function saved() { setNotice("تم حفظ إصدار القيد."); setEditing(undefined); setSerial((value) => value + 1); query.refresh(); }
  async function deactivate(rule: CatalogRule) {
    setBusy(rule.id); setError("");
    try {
      await request(`/admin/constraints/${rule.id}?expected_version=${rule.version}`, { method: "DELETE" });
      saved();
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(""); }
  }

  return <section className="stack">
    <div className="panel stack">
      <h2>إدارة القواعد</h2>
      <p className="notice">تظل القواعد القانونية مسودات معطلة حتى مراجعة النص الرسمي وشروط انطباقه.</p>
      <RuleEditor key={editing ? `${editing.id}:${editing.version}` : `new:${serial}`} request={request} existing={editing}
        onSaved={saved} cancel={editing ? () => setEditing(undefined) : undefined} />
      {notice && <p role="status" className="notice">{notice}</p>}
      <ErrorNotice error={error} />
    </div>
    <div className="panel stack">
      <h2>سجل القواعد</h2>
      <Load {...query}>{(rules) => <>
        {rules.length ? <ul className="list">{rules.map((rule) => <li key={rule.id}>
          <div className="row-title"><strong>{rule.name}</strong><small>{categories[rule.category]} · الإصدار {number(rule.version)} · {rule.active ? "نشط" : "معطّل"}</small></div>
          <p>{rule.description}</p><small>{ruleLimit(rule)}</small>
          <div className="actions">
            <button className="secondary" onClick={() => { setEditing(rule); setNotice(""); }}>تعديل القيد</button>
            <button className="secondary" onClick={() => setHistory(history === rule.id ? "" : rule.id)}>{history === rule.id ? "إخفاء الإصدارات" : "عرض الإصدارات"}</button>
            {rule.active && <button className="secondary" disabled={Boolean(busy)} onClick={() => void deactivate(rule)}>تعطيل القيد</button>}
          </div>
          {history === rule.id && <RuleHistory key={`${rule.id}:${rule.version}`} request={request} id={rule.id} />}
        </li>)}</ul> : <p>لا توجد قواعد في هذه الصفحة.</p>}
        <Pagination page={page} setPage={setPage} hasNext={rules.length === 20} />
      </>}</Load>
    </div>
  </section>;
}

function RuleHistory({ request, id }: { request: RequestApi; id: string }) {
  const [page, setPage] = useState(0);
  const query = useResource<CatalogRule[]>(request, `/admin/constraints/${id}/versions?offset=${page * 20}&limit=20`);
  return <Load {...query}>{(versions) => <>
    <ul className="list">{versions.map((rule) => <li key={rule.version}>
      <strong>الإصدار {number(rule.version)} · {rule.active ? "نشط وقت الحفظ" : "معطّل وقت الحفظ"}</strong>
      <span>{rule.name} · {rule.description}</span>
      <small>{ruleLimit(rule)}</small>
    </li>)}</ul>
    <Pagination page={page} setPage={setPage} hasNext={versions.length === 20} />
  </>}</Load>;
}

function RuleEditor({ request, existing, onSaved, cancel }: {
  request: RequestApi; existing?: CatalogRule; onSaved: () => void; cancel?: () => void;
}) {
  const [kind, setKind] = useState<Kind>((existing?.params.kind as Kind | undefined) ?? "min_setback");
  const [category, setCategory] = useState<CatalogRule["category"]>(existing?.category ?? "experimental");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const spec = kinds[kind];

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const form = new FormData(event.currentTarget);
    const params: Record<string, string | number | null> = {
      kind, [spec.key]: spec.key === "count" ? Number(form.get("threshold")) : read(form, "threshold"),
    };
    if ("room" in spec) params.room_type = read(form, "room_type") || null;
    if (kind === "min_setback") params.side = read(form, "side");
    if (kind === "max_cost") params.currency = read(form, "currency").toUpperCase();
    const building = read(form, "building");
    const definition = {
      name: read(form, "name"), description: read(form, "description"), category, params,
      severity: read(form, "severity"), active: category !== "yemeni_legal" && form.has("active"),
      scope: {
        building_types: building ? [building] : [],
        min_floors: Number(form.get("min_floors")), max_floors: Number(form.get("max_floors")),
      },
      legal_source: read(form, "source") || null, article_reference: read(form, "article") || null,
    };
    try {
      await request(existing ? `/admin/constraints/${existing.id}` : "/admin/constraints", {
        method: existing ? "PATCH" : "POST",
        body: existing ? { expected_version: existing.version, definition } : { id: read(form, "id"), ...definition },
      });
      onSaved();
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }

  return <form onSubmit={save} className="stack">
    <h3>{existing ? `تعديل ${existing.name}` : "إضافة قيد"}</h3>
    <div className="fields">
      {!existing && <label>معرّف القيد<input name="id" required maxLength={80} pattern={"[A-Za-z0-9][A-Za-z0-9_.\\-]{0,79}"} dir="ltr" /></label>}
      <label>اسم القيد<input name="name" defaultValue={existing?.name} required maxLength={250} /></label>
      <label>وصف القيد<input name="description" defaultValue={existing?.description} required maxLength={250} /></label>
      <label>فئة القيد<select value={category} onChange={(event) => setCategory(event.target.value as CatalogRule["category"])}>
        {Object.entries(categories).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
      </select></label>
      <label>الشدة<select name="severity" defaultValue={existing?.severity ?? "soft"}><option value="soft">مرن</option><option value="hard">إلزامي</option></select></label>
      <label>نوع القياس<select value={kind} onChange={(event) => setKind(event.target.value as Kind)}>{Object.entries(kinds).map(([value, item]) => <option value={value} key={value}>{item.label}</option>)}</select></label>
    </div>
    <div className="fields" key={kind}>
      <label>الحد المطلوب<input name="threshold" type="number" min={kind === "min_setback" ? "0" : spec.key === "count" ? "1" : "0.000001"}
        step={spec.key === "count" ? "1" : "any"} required defaultValue={existing?.params.kind === kind ? existing.params[spec.key] ?? "" : ""} /></label>
      {"room" in spec && <label>نوع الغرفة<input name="room_type" required={spec.room === "required"} defaultValue={existing?.params.room_type ?? ""} /></label>}
      {kind === "min_setback" && <label>جهة الارتداد<select name="side" defaultValue={existing?.params.side ?? "front"}>{Object.entries(sides).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}
      {kind === "max_cost" && <label>رمز العملة<input name="currency" dir="ltr" pattern="[A-Za-z]{3}" required defaultValue={existing?.params.currency ?? "YER"} /></label>}
    </div>
    <div className="fields">
      <label>نطاق نوع المبنى<select name="building" defaultValue={existing?.scope.building_types.length === 1 ? existing.scope.building_types[0] : ""}>
        <option value="">جميع الأنواع</option><option value="villa">فيلا</option><option value="detached_house">منزل مستقل</option>
      </select></label>
      <label>أقل عدد طوابق في النطاق<input name="min_floors" type="number" min={1} max={3} required defaultValue={existing?.scope.min_floors ?? 1} /></label>
      <label>أقصى عدد طوابق في النطاق<input name="max_floors" type="number" min={1} max={3} required defaultValue={existing?.scope.max_floors ?? 3} /></label>
    </div>
    {category === "yemeni_legal" ? <div className="fields">
      <label>رابط المصدر الرسمي<input name="source" dir="ltr" type="url" defaultValue={existing?.legal_source ?? ""} /></label>
      <label>المادة المرجعية<input name="article" defaultValue={existing?.article_reference ?? ""} maxLength={250} /></label>
    </div> : <label className="check"><input type="checkbox" name="active" defaultChecked={existing?.active ?? false} />تفعيل القيد للدفعات الجديدة</label>}
    <ErrorNotice error={error} />
    <div className="actions">
      <button disabled={busy}>{busy ? "جارٍ الحفظ…" : "حفظ القيد"}</button>
      {cancel && <button type="button" className="secondary" onClick={cancel}>إلغاء التعديل</button>}
    </div>
  </form>;
}
