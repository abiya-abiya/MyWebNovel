import "server-only";
import { cache } from "react";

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

export type Person = { slug: string; display_name: string };
export type EditionLink = { language: { code: string; name: string }; title: string };
export type Work = { slug: string; original_title: string; editions: EditionLink[] };
export type Profile = Person & { bio: string };
export type Genre = { slug: string; name_uz: string; name_en: string; name_ru: string };
export type Language = { code: string; name: string; is_active: boolean };
export type Novel = Work & {
  original_language: { code: string; name: string };
  status: "ongoing" | "completed" | "on_hold";
  genres: Genre[];
  authors: Person[];
};
export type Edition = EditionLink & { synopsis: string; translators: Person[] };

/** Asks the API as a guest. null means "not found". Other problems open the error page. */
const get = cache(async <T>(path: string): Promise<T | null> => {
  const response = await fetch(`${API_URL}/${path}`, { cache: "no-store", signal: AbortSignal.timeout(10000) });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`The API answered ${response.status} to ${path}`);
  return response.json();
});

export const getProfile = (slug: string) => get<Profile>(`profiles/${encodeURIComponent(slug)}`);
export const getNovel = (slug: string) => get<Novel>(`novels/${encodeURIComponent(slug)}`);
export const getEdition = (slug: string, language: string) =>
  get<Edition>(`novels/${encodeURIComponent(slug)}/${encodeURIComponent(language)}`);

export const getGenres = async () => (await get<Genre[]>("genres")) ?? [];
export const getLanguages = async () => (await get<Language[]>("languages")) ?? [];

/** Every published work of a person. */
export async function getWorks(slug: string, role: "author" | "translator"): Promise<Work[]> {
  // shortcut: loads all pages of 20, add page links when somebody has hundreds of works.
  const works: Work[] = [];
  for (let page = 1; ; page++) {
    const answer = await get<{ next: string | null; results: Work[] }>(
      `profiles/${encodeURIComponent(slug)}/works?role=${role}&page=${page}`,
    );
    works.push(...(answer?.results ?? []));
    if (!answer?.next) return works;
  }
}
