export type User = { id: number; name: string; role: "admin" | "viewer" };
export type Session = { setup: boolean; user: User | null };
export type Status = { configured: boolean; online: boolean; live: boolean };
/** Left, top, right and bottom of the bird in its photo, between 0 and 1. */
export type Box = [number, number, number, number];
export type Visit = {
  id: number;
  started_at: number;
  ended_at: number;
  species: string | null;
  score: number | null;
  suggestions: [string, string, number][];
  corrected: boolean;
  favorite: boolean;
};
export type SpeciesRow = {
  species: string;
  visits: number;
  first_at: number;
  last_at: number;
  photo_visit: number | null;
  photo_box: Box | null;
  rarity: Rarity | null;
  new: boolean;
};
export type Portrait = {
  text: string;
  details: { topic: "looks" | "food" | "habitat" | "nest" | "song"; text: string }[];
  source: string;
  photo: { author: string; site: string; license: string; source: string; box: Box | null } | null;
};
export type Rarity = "very_common" | "common" | "uncommon" | "rare" | "very_rare" | "unseen";
export type Day = {
  visits: number;
  species: number;
  starts: number[];
  bird: { species: string; visit: number } | null;
};
export type RegionSummary = { name: string; area: string; species: number; common: { fr?: string; en?: string }[] };
export type Settings = {
  region: RegionSummary | null;
  min_score: number;
  retention_days: number | null;
  max_gigabytes: number | null;
  camera: string;
  camera_error: string;
  used_bytes: number;
};
export type Preferences = {
  mode: "never" | "new_species" | "selected" | "all";
  species: string[];
  quiet_from: string | null;
  quiet_to: string | null;
  min_gap_minutes: number;
  language: "fr" | "en";
};
export type Names = Record<string, { fr?: string; en?: string }>;

export class ApiError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

export async function api<T = void>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`/api/${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    if (response.status === 401 && path !== "login") {
      window.dispatchEvent(new Event("wazo:signed-out"));
    }
    throw new ApiError(response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export const photo = (visit: number, size: "full" | "light" | "square" = "full") => `/api/visits/${visit}/photo?size=${size}`;
