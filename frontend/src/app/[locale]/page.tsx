import Form from "next/form";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { NovelList } from "@/components/novels/NovelList";
import styles from "@/components/novels/novels.module.css";
import { Link } from "@/i18n/navigation";
import type { SiteLanguage } from "@/i18n/routing";
import { getCatalogue, getGenres, getLanguages } from "@/lib/api";
import pageStyles from "./page.module.css";

const SORTS = ["new", "updated", "likes"] as const;
const STATUSES = ["ongoing", "completed", "on_hold"] as const;

export default async function HomePage({ params, searchParams }: PageProps<"/[locale]">) {
  const [{ locale }, query] = await Promise.all([params, searchParams]);
  setRequestLocale(locale as SiteLanguage);

  // An address that somebody changed by hand must not break the page.
  const read = (name: string, allowed?: readonly string[]) => {
    const value = query[name];
    return typeof value === "string" && (!allowed || allowed.includes(value)) ? value.slice(0, 100) : "";
  };
  const slug = (name: string) => read(name).replace(/[^\w-]/g, "");
  const filters = {
    search: read("search"),
    genre: slug("genre"),
    language: slug("language"),
    status: read("status", STATUSES),
    sort: read("sort", SORTS),
    page: read("page").replace(/\D/g, ""),
  };
  const chosen = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));

  const [t, novelText, page, genres, languages] = await Promise.all([
    getTranslations("Home"),
    getTranslations("Novel"),
    getCatalogue(chosen),
    getGenres(),
    getLanguages(),
  ]);
  if (!page) notFound(); // For example page=99.
  const genreName = `name_${locale as SiteLanguage}` as const;
  const other = (number: number) => {
    const next = new URLSearchParams(chosen);
    next.set("page", String(number));
    return `/?${next}`;
  };
  const number = Number(filters.page) || 1;

  return (
    <>
      <h1 className={pageStyles.title}>{t("title")}</h1>
      {/* The key: the fields show the new values after "back" too. */}
      <Form key={chosen.toString()} action={`/${locale}`} className={styles.filters} role="search">
        <label className={styles.search}>
          {t("search")}
          <input type="search" name="search" defaultValue={filters.search} maxLength={100} />
        </label>
        <label>
          {t("genre")}
          <select name="genre" defaultValue={filters.genre}>
            <option value="">{t("all")}</option>
            {genres.map((genre) => (
              <option key={genre.slug} value={genre.slug}>
                {genre[genreName]}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("language")}
          <select name="language" defaultValue={filters.language}>
            <option value="">{t("all")}</option>
            {languages
              .filter((language) => language.is_active)
              .map(({ code, name }) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
          </select>
        </label>
        <label>
          {t("status")}
          <select name="status" defaultValue={filters.status}>
            <option value="">{t("all")}</option>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {novelText(`status_${status}`)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("sort")}
          <select name="sort" defaultValue={filters.sort || "new"}>
            {SORTS.map((sort) => (
              <option key={sort} value={sort}>
                {t(`sort_${sort}`)}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">{t("submit")}</button>
      </Form>

      {page.results.length === 0 && <p>{t("nothing")}</p>}
      <NovelList novels={page.results} language={filters.language || locale} />
      {(page.previous || page.next) && (
        <nav aria-label={t("pages")} className={styles.around}>
          {page.previous && <Link href={other(number - 1)}>{t("previous")}</Link>}
          {page.next && <Link href={other(number + 1)}>{t("next")}</Link>}
        </nav>
      )}
    </>
  );
}
