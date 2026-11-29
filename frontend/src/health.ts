export type ServiceHealth = "ready" | "database-unavailable";

export async function checkHealth(signal: AbortSignal): Promise<ServiceHealth> {
  const response = await fetch("/api/v1/health", { cache: "no-store", signal });
  const result: unknown = await response.json();

  if (typeof result === "object" && result !== null && "status" in result && "database" in result) {
    if (response.status === 200 && result.status === "ready" && result.database === "up") {
      return "ready";
    }
    if (response.status === 503 && result.status === "unavailable" && result.database === "down") {
      return "database-unavailable";
    }
  }

  throw new Error("Unexpected health response");
}
