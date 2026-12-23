import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { People } from "@/components/People";
import { Link } from "@/i18n/navigation";
import type { SiteLanguage } from "@/i18n/routing";
import { getEdition, getNovel } from "@/lib/api";
import styles from "./page.module.css";

type Props = PageProps<"/[locale]/novels/[slug]/[lang]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug, lang } = await params;
  const edition = await getEdition(slug, lang);
  if (!edition) notFound();
  return { title: edition.title, description: edition.synopsis.slice(0, 160) || undefined };
}

export default async function NovelPage({ params }: Props) {
  // locale is the language of the site, lang is the language of the novel.
  const { locale, slug, lang } = await params;
  setRequestLocale(locale as SiteLanguage);
  const [t, novel, edition] = await Promise.all([getTranslations("Novel"), getNovel(slug), getEdition(slug, lang)]);
  if (!novel || !edition) notFound();
  const genreName = `name_${locale as SiteLanguage}` as const;

  return (
    <>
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
            <dd>{novel.genres.map((genre) => genre[genreName]).join(", ")}</dd>
          </>
        )}
      </dl>
      {novel.editions.length > 1 && (
        <nav aria-label={t("languages")} className={styles.languages}>
          {novel.editions.map(({ language }) => (
            <Link
              key={language.code}
              href={`/novels/${slug}/${language.code}`}
              lang={language.code}
              aria-current={language.code === lang ? "page" : undefined}
            >
              {language.name}
            </Link>
          ))}
        </nav>
      )}
      <p lang={lang} className={styles.synopsis}>
        {edition.synopsis}
      </p>
      <p className={styles.translate}>
        <Link href={`/works/new?novel=${slug}`}>{t("translate")}</Link>
      </p>
    </>
  );
}
