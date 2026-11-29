import { useState, type FormEvent } from "react";
import { ErrorNotice } from "../components/common";
import { api, message, type Session } from "../services/api";

export function Auth({ register, onLogin }: { register: boolean; onLogin: (token: string) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const form = new FormData(event.currentTarget);
    const body = { username: String(form.get("username")), password: String(form.get("password")) };
    if (register && body.password !== form.get("confirm")) {
      setError("كلمتا المرور غير متطابقتين.");
      return;
    }
    setBusy(true);
    try {
      if (register) {
        await api("/auth/register", { method: "POST", body });
        setCreated(true);
      } else {
        const session = await api<Session>("/auth/login", { method: "POST", body });
        onLogin(session.access_token);
      }
    } catch (failure) { setError(message(failure)); }
    finally { setBusy(false); }
  }
  return <main className="auth-card">
    <div className="auth-title"><span className="brand-mark" aria-hidden="true">⌑</span><h1>محرك التصميم المعماري</h1></div>
    <div className="auth-body">
      <h2>{register ? "إنشاء حساب" : "تسجيل الدخول"}</h2>
      {created ? <div role="status"><p>تم إنشاء حسابك.</p><a className="button" href="#/login">الانتقال إلى تسجيل الدخول</a></div> : <>
        <form onSubmit={submit} className="stack">
          <label>اسم المستخدم<input name="username" required minLength={3} maxLength={64} autoComplete="username" /></label>
          <label>كلمة المرور<input name="password" type="password" required minLength={register ? 12 : 1} maxLength={128} autoComplete={register ? "new-password" : "current-password"} /></label>
          {register && <label>تأكيد كلمة المرور<input name="confirm" type="password" required autoComplete="new-password" /></label>}
          <ErrorNotice error={error} />
          <button type="submit" disabled={busy}>{busy ? "جارٍ الإرسال…" : register ? "إنشاء حساب" : "دخول"}</button>
        </form>
        <a href={register ? "#/login" : "#/register"}>{register ? "لديّ حساب" : "إنشاء حساب جديد"}</a>
      </>}
    </div>
  </main>;
}
