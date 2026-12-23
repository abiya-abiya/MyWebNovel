import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { EditionLanguages } from "@/components/novels/EditionLanguages";
import { NovelActions } from "@/components/novels/NovelActions";
import novelStyles from "@/components/novels/novels.module.css";
import { People } from "@/components/People";
import { Cover } from "@/components/Pictures";
import { Link } from "@/i18n/navigation";
import type { SiteLanguage } from "@/i18n/routing";
import { getChapters, getEdition, getNovel } from "@/lib/api";
import styles from "./page.module.css";

type Props = PageProps<"/[locale]/novels/[slug]/[lang]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug, lang } = await params;
  const edition = await getEdition(slug, lang);
  if (!edition) notFound();
  return { title: edition.title, description: edition.synopsis.slice(0, 160) || undefined };
}

export default async function NovelPage({ params, searchParams }: Props) {
  // locale is the language of the site, lang is the language of the novel.
  const { locale, slug, lang } = await params;
  setRequestLocale(locale as SiteLanguage);
  const [t, editionText, novel, edition, chapters, { missing }] = await Promise.all([
    getTranslations("Novel"),
    getTranslations("Edition"),
    getNovel(slug),
    getEdition(slug, lang),
    getChapters(slug, lang),
    searchParams,
  ]);
  if (!novel || !edition) notFound();
  const genreName = `name_${locale as SiteLanguage}` as const;

  return (
    <>
      {typeof missing === "string" && /^\d{1,6}$/.test(missing) && (
        <p role="status" className={novelStyles.notice}>
          {t("missing", { number: missing, language: edition.language.name })}
        </p>
      )}
      {novel.cover && <Cover work={{ cover: novel.cover, title: edition.title }} large />}
      <h1 lang={lang} className={styles.title}>
        {edition.title}
      </h1>
      <dl className={styles.facts}>
        <dt>{t("authors")}</dt>
        <dd>
          <People people={novel.authors} />
        </dd>
        {edition.translators.length > 0 && (
          <>
            <dt>{t("translators")}</dt>
            <dd>
              <People people={edition.translators} />
            </dd>
          </>
        )}
        <dt>{t("originalTitle")}</dt>
        <dd lang={novel.original_language.code}>{novel.original_title}</dd>
        <dt>{t("originalLanguage")}</dt>
        <dd lang={novel.original_language.code}>{novel.original_language.name}</dd>
        <dt>{t("status")}</dt>
        <dd>{t(`status_${novel.status}`)}</dd>
        {novel.genres.length > 0 && (
          <>
            <dt>{t("genres")}</dt>
            <dd>
              {novel.genres.map((genre, index) => (
                <span key={genre.slug}>
                  {index > 0 && ", "}
                  <Link href={`/?genre=${genre.slug}`}>{genre[genreName]}</Link>
                </span>
              ))}
            </dd>
          </>
        )}
      </dl>
      <NovelActions slug={slug} lang={lang} likeCount={novel.like_count} firstChapter={chapters[0]?.number} />
      <EditionLanguages slug={slug} editions={novel.editions} lang={lang} />
      <p lang={lang} className={styles.synopsis}>
        {edition.synopsis}
      </p>
      <h2 className={novelStyles.chaptersTitle}>{editionText("chapters")}</h2>
      {chapters.length === 0 && <p className={novelStyles.muted}>{editionText("noChapters")}</p>}
      <ol className={novelStyles.chapters}>
        {chapters.map((chapter) => (
          <li key={chapter.number}>
            <Link href={`/novels/${slug}/${lang}/${chapter.number}`} prefetch={false}>
              {editionText("chapter", { number: chapter.number })}
              {chapter.title && <span lang={lang}>. {chapter.title}</span>}
            </Link>
          </li>
        ))}
      </ol>
      <p className={styles.translate}>
        <Link href={`/works/new?novel=${slug}`}>{t("translate")}</Link>
        {" · "}
        <Link href={`/report?edition=${edition.id}`}>{t("report")}</Link>
      </p>
    </>
  );
}
