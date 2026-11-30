import type { DashboardDTO, DomainDTO, ProfilesDTO, ScoresDTO } from "../types/api.generated";

export class ApiError extends Error {
  constructor(message: string, public readonly status = 0, public readonly code = "network_error") { super(message); }
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try { response = await fetch(`/api/v1${path}`, { method: "GET", cache: "no-store", signal }); }
  catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError("Локальний API недоступний. Перевірте запуск backend і спробуйте ще раз.");
  }
  let body: unknown;
  try { body = await response.json(); }
  catch { throw new ApiError("API повернув некоректну відповідь.", response.status, "invalid_response"); }
  if (!response.ok) {
    const detail = (body as { error?: { message?: string; code?: string } })?.error;
    throw new ApiError(detail?.message ?? "Не вдалося завантажити збережені дані.", response.status, detail?.code);
  }
  if (!body || typeof body !== "object") throw new ApiError("API повернув некоректну відповідь.", 0, "invalid_response");
  return body as T;
}

export const api = {
  profiles: (signal?: AbortSignal) => get<ProfilesDTO>("/profiles", signal),
  dashboard: (profile: string, day: string, signal?: AbortSignal) =>
    get<DashboardDTO>(`/profiles/${encodeURIComponent(profile)}/dashboard?${new URLSearchParams({ date: day })}`, signal),
  scores: (profile: string, start: string, end: string, signal?: AbortSignal) =>
    get<ScoresDTO>(`/profiles/${encodeURIComponent(profile)}/scores?${new URLSearchParams({ start_date: start, end_date: end, limit: "100" })}`, signal),
  domain: (profile: string, domain: "heart" | "sleep", start: string, end: string, signal?: AbortSignal) =>
    get<DomainDTO>(`/profiles/${encodeURIComponent(profile)}/${domain}?${new URLSearchParams({ start_date: start, end_date: end, limit: "100" })}`, signal),
};
