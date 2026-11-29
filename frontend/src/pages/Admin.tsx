import { useState, type FormEvent } from "react";
import { ErrorNotice, Heading, Load, useResource } from "../components/common";
import { message, type Account, type RequestApi } from "../services/api";
import { Pagination } from "./Projects";

export function Admin({ request }: { request: RequestApi }) {
  const [page, setPage] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const query = useResource<Account[]>(request, `/admin/users?offset=${page * 20}&limit=20`);

  async function save(path: string, method: "POST" | "PATCH", body: unknown, reset?: () => void) {
    setBusy(true); setError(""); setSaved(false);
    try { await request(path, { method, body }); reset?.(); setSaved(true); query.refresh(); }
    catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }
  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    void save("/admin/users", "POST", { username: data.get("username"), password: data.get("password") }, () => form.reset());
  }
  return <>
    <Heading title="إدارة الحسابات"><a href="#/">مشاريعي</a></Heading>
    <div className="stack">
      <form className="panel stack" onSubmit={create}>
        <h2>إضافة مستخدم</h2><div className="fields">
          <label>اسم المستخدم<input name="username" required minLength={3} maxLength={64} /></label>
          <label>كلمة المرور<input name="password" type="password" required minLength={12} maxLength={128} autoComplete="new-password" /></label>
        </div><div><button disabled={busy}>إضافة مستخدم</button></div>
      </form>
      <ErrorNotice error={error} />
      {saved && <p role="status" className="notice">تم حفظ تغيير الحساب.</p>}
      <section className="panel stack"><h2>الحسابات</h2><Load {...query}>{(accounts) => <>
        {accounts.length ? <ul className="list account-list">{accounts.map((account) => <li key={account.id}>
          {account.role === "ADMIN" ? <strong>{account.username} · مدير النظام</strong> : <form className="actions" onSubmit={(event) => {
            event.preventDefault();
            const name = new FormData(event.currentTarget).get("username");
            void save(`/admin/users/${account.id}`, "PATCH", { username: name });
          }}>
            <input name="username" aria-label={`اسم الحساب ${account.username}`} defaultValue={account.username} required minLength={3} maxLength={64} />
            <button className="secondary" disabled={busy}>حفظ الاسم</button>
            <button type="button" className="secondary" disabled={busy} onClick={() => void save(`/admin/users/${account.id}`, "PATCH", { is_active: !account.is_active })}>{account.is_active ? "تعطيل الحساب" : "إعادة التفعيل"}</button>
          </form>}
          <small>{account.is_active ? "نشط" : "معطّل"}</small>
        </li>)}</ul> : <p>لا توجد حسابات في هذه الصفحة.</p>}
        <Pagination page={page} setPage={setPage} hasNext={accounts.length === 20} />
      </>}</Load></section>
      <p className="notice">تتاح إدارة القواعد وإصداراتها عند اكتمال خدمات المرحلة السابعة.</p>
    </div>
  </>;
}
