import { useCallback, useEffect, useState } from "react";
import { ErrorNotice, Load, useResource } from "./components/common";
import { Admin } from "./pages/Admin";
import { AlternativePage, Alternatives, Comparison, ReportPage } from "./pages/Alternatives";
import { Auth } from "./pages/Auth";
import { Health } from "./pages/Health";
import { ProjectEditor, ProjectPage, Projects } from "./pages/Projects";
import { api, ApiError, message, type Account, type RequestApi } from "./services/api";

const sessionKey = "ade.session";
const currentPath = () => window.location.hash.replace(/^#\/?/, "");
const uuid = (value: string | undefined): value is string => typeof value === "string" && /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(value);

export function App() {
  const [path, setPath] = useState(currentPath);
  const [token, setToken] = useState(() => sessionStorage.getItem(sessionKey));
  useEffect(() => {
    const navigate = () => { setPath(currentPath()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);

  const updateToken = useCallback((value: string | null) => {
    if (value === null) sessionStorage.removeItem(sessionKey);
    else sessionStorage.setItem(sessionKey, value);
    setToken(value);
  }, []);
  const request = useCallback<RequestApi>(async (url, options) => {
    try { return await api(url, { ...options, token: token ?? undefined }); }
    catch (error) {
      if (error instanceof ApiError && error.status === 401 && sessionStorage.getItem(sessionKey) === token) updateToken(null);
      throw error;
    }
  }, [token, updateToken]);

  if (path === "health") return <Health />;
  if (!token) return <Auth key={path === "register" ? "register" : "login"} register={path === "register"} onLogin={(accessToken) => {
    updateToken(accessToken);
    if (path === "login" || path === "register") window.location.hash = "#/";
  }} />;
  return <Workspace key={token} request={request} path={path} signOut={() => { updateToken(null); window.location.hash = "#/login"; }} />;
}

function Workspace({ request, path, signOut }: { request: RequestApi; path: string; signOut: () => void }) {
  const query = useResource<Account>(request, "/auth/me");
  const [leaving, setLeaving] = useState(false);
  const [error, setError] = useState("");
  async function logout() {
    setLeaving(true); setError("");
    try { await request("/auth/logout", { method: "POST" }); signOut(); }
    catch (failure) { setError(message(failure)); }
    finally { setLeaving(false); }
  }
  return <>
    <header className="topbar">
      <a className="app-logo" href="#/"><span className="brand-mark" aria-hidden="true">⌑</span>محرك التصميم المعماري</a>
      <nav aria-label="التنقل الرئيسي" className="actions">
        <a href="#/" aria-current={path === "" ? "page" : undefined}>مشاريعي</a>
        {query.resource.state === "ready" && query.resource.data.role === "ADMIN" && <a href="#/admin">الإدارة</a>}
        {query.resource.state === "ready" && <span className="account-name">{query.resource.data.username}</span>}
        <button className="nav-button" disabled={leaving} onClick={() => void logout()}>تسجيل الخروج</button>
      </nav>
    </header>
    <main className="app-page" id="content" key={path}>
      <ErrorNotice error={error} />
      <Load {...query}>{(account) => <Screen request={request} path={path} account={account} />}</Load>
    </main>
  </>;
}

function Screen({ request, path, account }: { request: RequestApi; path: string; account: Account }) {
  const [section, id, action, runId, comparison, selected, extra] = path.split("/");
  if (path === "" || path === "login" || path === "register") return <Projects request={request} />;
  if (path === "new") return <ProjectEditor request={request} />;
  if (path === "admin" && account.role === "ADMIN") return <Admin request={request} />;
  if (section === "projects" && uuid(id)) {
    if (!action) return <ProjectPage request={request} id={id} />;
    if (action === "runs" && uuid(runId)) {
      if (!comparison) return <Alternatives request={request} project={id} runId={runId} />;
      if (comparison === "compare" && !extra && selected) {
        const ids = selected.split(",").filter(uuid);
        return <Comparison request={request} project={id} runId={runId} ids={ids} />;
      }
    }
  }
  if (section === "alternatives" && uuid(id) && !action) return <AlternativePage request={request} id={id} />;
  if (section === "reports" && uuid(id) && !action) return <ReportPage request={request} id={id} />;
  return <div className="panel"><h1>الصفحة غير متاحة</h1><a href="#/">العودة إلى المشاريع</a></div>;
}
