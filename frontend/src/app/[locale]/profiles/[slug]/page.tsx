import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { Avatar } from "@/components/Pictures";
import { Link } from "@/i18n/navigation";
import type { SiteLanguage } from "@/i18n/routing";
import { getProfile, getWorks, pickEdition, type Work } from "@/lib/api";
import styles from "./page.module.css";

type Props = PageProps<"/[locale]/profiles/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const profile = await getProfile((await params).slug);
  if (!profile) notFound();
  return { title: profile.display_name, description: profile.bio || undefined };
}

export default async function ProfilePage({ params }: Props) {
  const { locale, slug } = await params;
  setRequestLocale(locale as SiteLanguage);
  const [t, profile, written, translated] = await Promise.all([
    getTranslations("Profile"),
    getProfile(slug),
    getWorks(slug, "author"),
    getWorks(slug, "translator"),
  ]);
  if (!profile) notFound();

  return (
    <>
      <Avatar person={profile} large />
      <h1 className={styles.name}>{profile.display_name}</h1>
      {profile.bio && <p className={styles.bio}>{profile.bio}</p>}
      {written.length > 0 && <Works title={t("authorWorks")} works={written} locale={locale} />}
      {translated.length > 0 && <Works title={t("translatorWorks")} works={translated} locale={locale} />}
      {written.length + translated.length === 0 && <p className={styles.bio}>{t("noWorks")}</p>}
      <p className={styles.section}>
        <Link href={`/report?profile=${slug}`}>{t("report")}</Link>
      </p>
    </>
  );
}

function Works({ title, works, locale }: { title: string; works: Work[]; locale: string }) {
  return (
    <section className={styles.section}>
      <h2>{title}</h2>
      <ul className={styles.works}>
        {works.map(({ slug, original_title, editions }) => {
          const shown = pickEdition(editions, locale);
          const details = editions.map(({ language }) => language.name);
          if (original_title !== shown.title) details.unshift(original_title);
          return (
            <li key={slug}>
              <Link href={`/novels/${slug}/${shown.language.code}`} lang={shown.language.code} className={styles.work}>
                {shown.title}
              </Link>
              <p className={styles.details}>{details.join(" · ")}</p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
