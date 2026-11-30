"use client";
import { useCallback, useEffect, useState } from "react";
import type { DashboardDTO, ProfileDTO, ScoresDTO } from "../types/api.generated";
import { api, ApiError } from "../services/api";
import { rangeStart } from "../features/today/presentation";

export const PROFILE_KEY = "vitalis.selected-profile.v1";
export interface TodayData { dashboard: DashboardDTO; scores: ScoresDTO }
export function useToday() {
  const [profiles, setProfiles] = useState<ProfileDTO[]>([]);
  const [profileId, setProfileId] = useState(""); const [day, setDay] = useState("");
  const [range, setRange] = useState(7); const [refreshKey, setRefreshKey] = useState(0);
  const [data, setData] = useState<TodayData | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");
  const refresh = useCallback(() => setRefreshKey(key => key + 1), []);

  useEffect(() => {
    if (profiles.length) return;
    const controller = new AbortController(); setState("loading"); setError("");
    api.profiles(controller.signal).then(result => {
      if (controller.signal.aborted) return;
      if (!result.profiles.length) { setProfiles([]); setState("error"); setError("У базі немає доступних синтетичних профілів."); return; }
      let remembered: string | null = null;
      try { remembered = localStorage.getItem(PROFILE_KEY); } catch { /* Browser storage is optional. */ }
      const initial = result.profiles.find(p => p.id === remembered) ?? result.profiles[0];
      setProfiles(result.profiles); setProfileId(initial.id); setDay(initial.last_date);
    }).catch(cause => { if (!controller.signal.aborted) { setState("error"); setError(cause instanceof ApiError ? cause.message : "Не вдалося прочитати профілі."); } });
    return () => controller.abort();
  }, [profiles.length, refreshKey]);

  const profile = profiles.find(p => p.id === profileId) ?? null;
  useEffect(() => {
    if (!profile || !day) return;
    const controller = new AbortController(); setState("loading"); setData(null); setError("");
    const start = rangeStart(day, range, profile.first_date);
    Promise.all([api.dashboard(profile.id, day, controller.signal), api.scores(profile.id, start, day, controller.signal)])
      .then(([dashboard, scores]) => {
        if (!controller.signal.aborted) { setData({ dashboard, scores }); setState("ready"); }
      }).catch(cause => {
        if (!controller.signal.aborted) { setData(null); setState("error"); setError(cause instanceof ApiError ? cause.message : "Не вдалося завантажити дані."); }
      });
    return () => controller.abort();
  }, [profile, day, range, refreshKey]);

  function chooseProfile(id: string) {
    if (id === profileId) return;
    const next = profiles.find(p => p.id === id); if (!next) return;
    setData(null); setState("loading"); setProfileId(id); setDay(next.last_date);
    try { localStorage.setItem(PROFILE_KEY, id); } catch { /* No health payload is stored. */ }
  }
  function chooseDay(value: string) { if (value !== day && profile && value >= profile.first_date && value <= profile.last_date) { setData(null); setState("loading"); setDay(value); } }
  return { profiles, profile, profileId, day, range, setRange, chooseProfile, chooseDay, data, state, error, refresh };
}
