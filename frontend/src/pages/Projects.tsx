import { useState, type FormEvent } from "react";
import { ErrorNotice, Heading, Load, projectLink, runLink, useResource } from "../components/common";
import { residentialExample } from "../data/residentialExample";
import { message, number, type Project, type RequestApi, type Requirements, type Room, type Run, type RunSummary } from "../services/api";

export function Projects({ request }: { request: RequestApi }) {
  const [page, setPage] = useState(0);
  const query = useResource<Project[]>(request, `/projects?limit=20&offset=${page * 20}`);
  return <>
    <Heading title="مشاريعي"><a className="button" href="#/new">＋ مشروع جديد</a></Heading>
    <Load {...query}>{(projects) => <>
      {projects.length ? <section className="cards">{projects.map((project) => <a className="panel project-card" key={project.id} href={projectLink(project.id)}>
        <span className="card-icon" aria-hidden="true">⌑</span><h2>{project.name}</h2>
        <p>{project.requirements ? `${number(project.requirements.site.area_m2 ?? Number(project.requirements.site.width) * Number(project.requirements.site.depth))} م² · ${number(project.requirements.floor_count)} طوابق` : "مسودة · أضف متطلبات المشروع"}</p>
        <small>الإصدار {number(project.version)}</small>
      </a>)}</section> : <div className="panel">لا توجد مشاريع في هذه الصفحة.</div>}
      <Pagination page={page} setPage={setPage} hasNext={projects.length === 20} />
    </>}</Load>
  </>;
}

export function Pagination({ page, setPage, hasNext }: { page: number; setPage: (n: number) => void; hasNext: boolean }) {
  return <div className="actions">
    {page > 0 && <button className="secondary" onClick={() => setPage(page - 1)}>السابق</button>}
    {hasNext && <button className="secondary" onClick={() => setPage(page + 1)}>التالي</button>}
  </div>;
}

const blankRoom: Room = { room_type: "", count: 1, min_area_m2: "", target_area_m2: "", floor: null };
const exampleKey = (id: string) => `ade.residential-example.${id}`;
const floorNames = ["الأرضي", "الأول", "الثاني"];
const text = (form: FormData, key: string) => String(form.get(key) ?? "").trim();

export function ProjectPage({ request, id }: { request: RequestApi; id: string }) {
  const query = useResource<Project>(request, `/projects/${id}`);
  return <Load {...query}>{(project) =>
    <ProjectEditor key={`${id}:${project.version}`} request={request} initial={project} />
  }</Load>;
}

export function ProjectEditor({ request, initial }: { request: RequestApi; initial?: Project }) {
  const [example, setExample] = useState(false);
  return <ProjectForm key={String(example)} request={request} initial={initial} example={example}
    loadExample={initial ? undefined : () => setExample(true)} />;
}

function ProjectForm({ request, initial, example, loadExample }: {
  request: RequestApi; initial?: Project; example: boolean; loadExample?: () => void;
}) {
  const [saved, setSaved] = useState(initial);
  const original = example ? residentialExample.requirements : initial?.requirements;
  const [floorCount, setFloorCount] = useState(original?.floor_count ?? 1);
  const [width, setWidth] = useState(original?.site.width ?? "");
  const [depth, setDepth] = useState(original?.site.depth ?? "");
  const [rooms, setRooms] = useState((original?.rooms ?? [blankRoom]).map((values, key) => ({ key, values })));
  const [minima, setMinima] = useState((original?.min_room_counts ?? []).map((values, key) => ({ key, values })));
  const [nextKey, setNextKey] = useState(rooms.length + minima.length);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState("");

  async function save(event: FormEvent<HTMLFormElement>, draft = false) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const name = text(form, "name");
    if (!name) { setError("أدخل اسم المشروع."); return; }
    const requirements: Requirements = {
      building_type: text(form, "building_type"), floor_count: floorCount,
      site: { width, depth, main_facade: text(form, "main_facade") || null },
      budget: { amount: text(form, "budget"), currency: text(form, "currency").toUpperCase() },
      rooms: rooms.map(({ key }) => ({
        room_type: text(form, `room-${key}`), count: Number(form.get(`count-${key}`)),
        min_area_m2: text(form, `min-${key}`), target_area_m2: text(form, `target-${key}`),
        floor: text(form, `floor-${key}`) ? Number(form.get(`floor-${key}`)) : null,
      })),
      min_room_counts: minima.map(({ key }) => ({
        room_type: text(form, `minimum-type-${key}`), min_count: Number(form.get(`minimum-count-${key}`)),
      })),
    };
    const startedOn = window.location.hash;
    setSaving(true); setError(""); setNote("");
    try {
      const body = draft ? { name } : { name, requirements };
      const project = await request<Project>(saved ? `/projects/${saved.id}` : "/projects", {
        method: saved ? "PATCH" : "POST", body: saved ? { ...body, expected_version: saved.version } : body,
      });
      if (!saved) {
        if (example && !draft) sessionStorage.setItem(exampleKey(project.id), "1");
        if (window.location.hash === startedOn) window.location.hash = projectLink(project.id);
        return;
      }
      setSaved(project); setDirty(false); setNote("تم حفظ متطلبات المشروع.");
    } catch (failure) { setError(message(failure)); }
    finally { setSaving(false); }
  }

  const area = Number(width) * Number(depth);
  return <>
    <Heading title={saved ? saved.name : "مشروع جديد"}><a href="#/">مشاريعي</a></Heading>
    <div className="editor-grid">
      <form className="panel stack" onSubmit={(event) => {
        const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
        void save(event, submitter?.value === "draft");
      }} onChange={() => { setDirty(true); setNote(""); }}>
        <h2>متطلبات المشروع</h2>
        {loadExample && !example && <div>
          <button className="secondary" type="button" disabled={saving} onClick={() => {
            if (!dirty || window.confirm("هل تريد استبدال المدخلات الحالية ببيانات المثال السكني؟")) loadExample();
          }}>تحميل مثال سكني</button>
        </div>}
        {example && <p role="status" className="notice">حُمّل مثال فيلا من ثلاثة طوابق. يمكنك تعديل البيانات قبل الحفظ.</p>}
        <label>اسم المشروع<input name="name" defaultValue={example ? residentialExample.name : initial?.name} required maxLength={120} /></label>
        <fieldset><legend>الأرض والمبنى</legend>
          <div className="fields">
            <label>عرض الأرض (م)<input name="width" type="number" min="0.001" step="0.001" required value={width} onChange={(e) => setWidth(e.target.value)} /></label>
            <label>عمق الأرض (م)<input name="depth" type="number" min="0.001" step="0.001" required value={depth} onChange={(e) => setDepth(e.target.value)} /></label>
            <label>الواجهة الرئيسية<select name="main_facade" defaultValue={original?.site.main_facade ?? ""}><option value="">غير محددة</option><option value="north">شمال</option><option value="south">جنوب</option><option value="east">شرق</option><option value="west">غرب</option></select></label>
            <label>نوع المبنى<select name="building_type" defaultValue={original?.building_type ?? "villa"}><option value="villa">فيلا</option><option value="detached_house">منزل مستقل</option></select></label>
            <label>عدد الطوابق<select name="floor_count" value={floorCount} onChange={(e) => setFloorCount(Number(e.target.value))}>{[1, 2, 3].map((i) => <option key={i}>{i}</option>)}</select></label>
          </div>
          {area > 0 && <p className="muted">مساحة الأرض {number(area)} م²</p>}
        </fieldset>
        <fieldset><legend>برنامج الغرف</legend>
          {rooms.map(({ key, values }, index) => <div className="room-row" key={key}>
            <div className="row-title"><strong>مجموعة {number(index + 1)}</strong><button type="button" className="quiet" disabled={rooms.length === 1} onClick={() => { setRooms(rooms.filter((room) => room.key !== key)); setDirty(true); }}>إزالة المجموعة</button></div>
            <div className="fields">
              <label>نوع الغرفة<input name={`room-${key}`} required maxLength={64} defaultValue={values.room_type} /></label>
              <label>العدد<input name={`count-${key}`} type="number" min="1" max="100" required defaultValue={values.count} /></label>
              <label>المساحة الدنيا (م²)<input name={`min-${key}`} type="number" min="0.001" step="0.001" required defaultValue={values.min_area_m2} /></label>
              <label>المساحة المطلوبة (م²)<input name={`target-${key}`} type="number" min="0.001" step="0.001" required defaultValue={values.target_area_m2} /></label>
              <label>الطابق<select name={`floor-${key}`} defaultValue={values.floor ?? ""}><option value="">توزيع حر</option>{floorNames.map((floor, i) => <option key={i} value={i}>{floor}{i >= floorCount ? " (خارج النطاق)" : ""}</option>)}</select></label>
            </div>
          </div>)}
          <button className="secondary" type="button" disabled={rooms.length >= 100} onClick={() => { setRooms([...rooms, { key: nextKey, values: blankRoom }]); setNextKey(nextKey + 1); setDirty(true); }}>＋ إضافة مجموعة غرف</button>
        </fieldset>
        <fieldset><legend>الميزانية والقيود</legend>
          <div className="fields">
            <label>الميزانية المستهدفة<input name="budget" type="number" min="0.01" step="0.01" required defaultValue={original?.budget.amount} /></label>
            <label>رمز العملة<input name="currency" dir="ltr" pattern="[A-Za-z]{3}" maxLength={3} required defaultValue={original?.budget.currency ?? "YER"} /></label>
          </div>
          {minima.map(({ key, values }) => <div className="fields minimum-row" key={key}>
            <label>نوع الغرفة المقيّد<input required name={`minimum-type-${key}`} defaultValue={values.room_type} /></label>
            <label>الحد الأدنى للعدد<input type="number" min="1" max="100" required name={`minimum-count-${key}`} defaultValue={values.min_count} /></label>
            <button type="button" className="quiet" onClick={() => { setMinima(minima.filter((row) => row.key !== key)); setDirty(true); }}>إزالة القيد</button>
          </div>)}
          <button type="button" className="secondary" disabled={minima.length >= 100} onClick={() => { setMinima([...minima, { key: nextKey, values: { room_type: "", min_count: 1 } }]); setNextKey(nextKey + 1); setDirty(true); }}>＋ إضافة حد أدنى لعدد الغرف</button>
        </fieldset>
        <ErrorNotice error={error} />
        {note && <p role="status" className="notice">{note}</p>}
        <div className="actions">
          <button type="submit" disabled={saving}>{saving ? "جارٍ الحفظ…" : "حفظ المتطلبات"}</button>
          {!saved && <button className="secondary" formNoValidate value="draft" type="submit" disabled={saving}>حفظ مسودة بالاسم</button>}
        </div>
      </form>
      <aside className="stack">
        {saved?.requirements && <Generate request={request} project={saved} dirty={dirty} />}
        {saved && <History request={request} project={saved.id} />}
      </aside>
    </div>
  </>;
}

function Generate({ request, project, dirty }: { request: RequestApi; project: Project; dirty: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const currency = project.requirements!.budget.currency;
  const useExampleRate = currency === residentialExample.requirements.budget.currency &&
    sessionStorage.getItem(exampleKey(project.id)) === "1";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const startedOn = window.location.hash;
    const form = new FormData(event.currentTarget);
    const optional = (key: string) => text(form, key) || undefined;
    const priority = text(form, "rankingPriority");
    try {
      const run = await request<Run>(`/projects/${project.id}/generate`, { method: "POST", body: {
        expected_version: project.version,
        geometry: { seed: Number(form.get("seed")), requested: Number(form.get("requested")) },
        assessment: { ranking: { weights: {
          space_utilization: priority === "space" ? 2 : 1,
          estimated_cost: priority === "cost" ? 2 : 1,
        } }, evaluation: {
          cost_rate: { amount_per_m2: text(form, "rate"), currency, source: text(form, "source") },
          glazing_height_m: optional("glazing"), openable_fraction: optional("openable"),
          lighting_targets: { default: optional("lightTarget") },
          ventilation_targets: { default: optional("ventTarget") },
          private_room_types: optional("privateTypes")?.split(/[,،]/).map((item) => item.trim()).filter(Boolean),
          privacy_reference_hops: optional("privacyHops") ? Number(form.get("privacyHops")) : undefined,
        } },
        optimization: { budget_mode: text(form, "budgetMode"), budget_penalty_factor: optional("penalty") },
      } });
      if (window.location.hash === startedOn) window.location.hash = runLink(project.id, run.id);
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }
  return <form className="panel stack" onSubmit={submit}>
    <h2>توليد بدائل</h2>
    {useExampleRate && <p className="muted">معامل التكلفة مُعبّأ بقيمة تجريبية للتدريب. يمكنك تغييره وإدخال مصدره.</p>}
    <label>تكلفة المتر المربع ({currency})<input type="number" name="rate" min="0.000001" step="any" required defaultValue={useExampleRate ? residentialExample.costRate : ""} key={currency} /></label>
    <label>مصدر معامل التكلفة<input name="source" required maxLength={250} defaultValue={useExampleRate ? residentialExample.costSource : ""} key={currency} /></label>
    <div className="fields compact">
      <label>عدد البدائل<select name="requested" defaultValue="5">{[5, 6, 7, 8, 9, 10].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label>بذرة التوليد<input name="seed" type="number" min="0" max="9007199254740991" step="1" required defaultValue={187} /></label>
    </div>
    <label>أولوية ترتيب العرض<select name="rankingPriority">
      <option value="balanced">وزن متساوٍ للمساحة والتكلفة</option>
      <option value="space">استغلال المساحة بوزن مضاعف</option>
      <option value="cost">التكلفة بوزن مضاعف</option>
    </select></label>
    <label>سياسة الميزانية<select name="budgetMode"><option value="soft">هدف مرن</option><option value="hard">سقف إلزامي</option></select></label>
    <details><summary>مدخلات التقييم الاختيارية</summary><div className="fields compact">
      <label>معامل عقوبة تجاوز الميزانية<input name="penalty" type="number" min="0.000001" max="100" step="any" placeholder="1" /></label>
      <label>ارتفاع الزجاج (م)<input name="glazing" type="number" min="0.001" step="any" /></label>
      <label>نسبة الجزء القابل للفتح<input name="openable" type="number" min="0" max="1" step="any" /></label>
      <label>مرجع الإضاءة<input name="lightTarget" type="number" min="0.001" max="1" step="any" /></label>
      <label>مرجع التهوية<input name="ventTarget" type="number" min="0.001" max="1" step="any" /></label>
      <label>أنواع الغرف الخاصة (تفصلها فاصلة)<input name="privateTypes" /></label>
      <label>مرجع الخصوصية (عدد الحواف)<input name="privacyHops" type="number" min="1" /></label>
    </div></details>
    {dirty && <p className="notice">احفظ التعديلات قبل التوليد.</p>}
    {busy && <p role="status">جارٍ البحث عن البدائل وحفظها…</p>}
    <ErrorNotice error={error} />
    <button disabled={busy || dirty}>توليد البدائل</button>
  </form>;
}

function History({ request, project }: { request: RequestApi; project: string }) {
  const [page, setPage] = useState(0);
  const query = useResource<RunSummary[]>(request, `/projects/${project}/generations?limit=20&offset=${20 * page}`);
  return <section className="panel stack"><h2>سجل التوليد</h2><Load {...query}>{(runs) => <>
    {runs.length ? <ul className="list">{runs.map((run) => <li key={run.id}><a href={runLink(project, run.id)}>دفعة من {number(run.alternative_count)} بدائل</a><small>{new Date(run.created_at).toLocaleString("ar")}</small></li>)}</ul> : <p className="muted">لا توجد دفعات محفوظة في هذه الصفحة.</p>}
    <Pagination page={page} setPage={setPage} hasNext={runs.length === 20} />
  </>}</Load></section>;
}
