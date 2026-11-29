import { useEffect, useState, type ReactNode } from "react";
import { message, type RequestApi } from "../services/api";

type Resource<T> = { state: "loading" } | { state: "ready"; data: T } | { state: "error"; error: string };

export function useResource<T>(request: RequestApi, path: string) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; resource: Resource<T> }>();
  const key = `${path}:${attempt}`;
  useEffect(() => {
    const controller = new AbortController();
    void request<T>(path, { signal: controller.signal }).then(
      (data) => { if (!controller.signal.aborted) setResult({ key, resource: { state: "ready", data } }); },
      (error) => { if (!controller.signal.aborted) setResult({ key, resource: { state: "error", error: message(error) } }); },
    );
    return () => controller.abort();
  }, [key, path, request]);
  return {
    resource: (result?.key === key ? result.resource : { state: "loading" }) as Resource<T>,
    refresh: () => setAttempt((current) => current + 1),
  };
}

export function Load<T>({ resource, refresh, children }: {
  resource: Resource<T>; refresh: () => void; children: (data: T) => ReactNode;
}) {
  if (resource.state === "loading") return <p role="status" className="panel">جارٍ التحميل…</p>;
  if (resource.state === "error") return <div className="panel"><ErrorNotice error={resource.error} /><button onClick={refresh}>إعادة المحاولة</button></div>;
  return children(resource.data);
}

export function ErrorNotice({ error }: { error: string }) {
  return error ? <p role="alert" className="notice error">{error}</p> : null;
}

export function Heading({ title, children }: { title: string; children?: ReactNode }) {
  return <header className="page-heading"><h1>{title}</h1>{children}</header>;
}

export function projectLink(id: string) { return `#/projects/${id}`; }
export function runLink(project: string, run: string) { return `${projectLink(project)}/runs/${run}`; }
