import "server-only";
import { cache } from "react";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000/api/v1";

export type Person = { slug: string; display_name: string };
export type EditionLink = { language: { code: string; name: string }; title: string };
export type Work = { slug: string; original_title: string; cover: string; editions: EditionLink[] };
export type Status = "ongoing" | "completed" | "on_hold";
export type CatalogueNovel = Work & { status: Status; authors: Person[]; like_count: number };
/** A page of a long list. */
export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
/** The picture is an address, or empty. */
export type Face = Person & { avatar: string };
export type Profile = Face & { bio: string };
export type Genre = { slug: string; name_uz: string; name_en: string; name_ru: string };
export type Language = { code: string; name: string; is_active: boolean };
export type Novel = CatalogueNovel & { original_language: { code: string; name: string }; genres: Genre[] };
export type Edition = EditionLink & { id: number; synopsis: string; translators: Person[] };
export type ReaderChapterRow = { number: number; title: string; published_at: string };
export type ReaderParagraph = { id: string; text: string; comment_count: number };
export type ReaderChapter = {
  id: number;
  number: number;
  title: string;
  language: string;
  /** The languages that have this chapter. */
  languages: string[];
  previous: number | null;
  next: number | null;
  paragraphs: ReaderParagraph[];
};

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
export const getChapters = async (slug: string, language: string) =>
  (await get<ReaderChapterRow[]>(`novels/${encodeURIComponent(slug)}/${encodeURIComponent(language)}/chapters`)) ?? [];
export const getChapter = (slug: string, language: string, number: string) =>
  get<ReaderChapter>(
    `novels/${encodeURIComponent(slug)}/${encodeURIComponent(language)}/chapters/${encodeURIComponent(number)}`,
  );
export const getCatalogue = (query: URLSearchParams) => get<Page<CatalogueNovel>>(`novels?${query}`);

/** The edition in the wanted language when there is one. */
export const pickEdition = (editions: EditionLink[], wanted: string) =>
  editions.find(({ language }) => language.code === wanted) ?? editions[0];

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
