import "server-only";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000/api/v1";

/** True when Django and its database both answer. Never throws. */
export async function isApiWorking(): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    return response.ok;
  } catch {
    return false;
  }
}
