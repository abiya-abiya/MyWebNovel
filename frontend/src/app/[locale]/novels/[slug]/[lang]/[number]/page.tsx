import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { ChapterText } from "@/components/novels/ChapterText";
import { EditionLanguages } from "@/components/novels/EditionLanguages";
import styles from "@/components/novels/novels.module.css";
import { Link, redirect } from "@/i18n/navigation";
import type { SiteLanguage } from "@/i18n/routing";
import { getChapter, getEdition, getNovel } from "@/lib/api";

type Props = PageProps<"/[locale]/novels/[slug]/[lang]/[number]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug, lang, number } = await params;
  const [t, edition, chapter] = await Promise.all([
    getTranslations("Edition"),
    getEdition(slug, lang),
    getChapter(slug, lang, number),
  ]);
  if (!edition || !chapter) return {};
  const name = [t("chapter", { number: chapter.number }), chapter.title].filter(Boolean).join(". ");
  return { title: `${name} — ${edition.title}` };
}

export default async function ChapterPage({ params }: Props) {
  const { locale, slug, lang, number } = await params;
  setRequestLocale(locale as SiteLanguage);
  const [t, editionText, novel, edition, chapter] = await Promise.all([
    getTranslations("Reader"),
    getTranslations("Edition"),
    getNovel(slug),
    getEdition(slug, lang),
    getChapter(slug, lang, number),
  ]);
  if (!novel || !edition || !/^\d{1,6}$/.test(number)) notFound();
  const list = `/novels/${slug}/${lang}`;
  // Not translated yet, or hidden. The page of the novel says so.
  if (!chapter) return redirect({ href: `${list}?missing=${number}`, locale: locale as SiteLanguage });

  return (
    <article>
      <p className={styles.back}>
        <Link href={list} lang={lang}>
          {edition.title}
        </Link>
      </p>
      <h1 className={styles.chapterTitle}>
        {editionText("chapter", { number: chapter.number })}
        {chapter.title && <span lang={lang}>. {chapter.title}</span>}
      </h1>
      <EditionLanguages slug={slug} editions={novel.editions} lang={lang} chapter={chapter.number} />
      <ChapterText
        key={chapter.id}
        slug={slug}
        lang={lang}
        number={chapter.number}
        paragraphs={chapter.paragraphs}
      />
      <nav aria-label={t("chapters")} className={styles.around}>
        {chapter.previous !== null && <Link href={`${list}/${chapter.previous}`}>← {t("previous")}</Link>}
        <Link href={list}>{t("chapters")}</Link>
        {chapter.next !== null && <Link href={`${list}/${chapter.next}`}>{t("next")} →</Link>}
      </nav>
      <p>
        <Link href={`/report?chapter=${chapter.id}`}>{t("report")}</Link>
      </p>
    </article>
  );
}
