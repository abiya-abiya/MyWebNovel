import { getTranslations, setRequestLocale } from "next-intl/server";
import type { SiteLanguage } from "@/i18n/routing";
import { isApiWorking } from "@/lib/api";
import styles from "./page.module.css";

// The API is asked on every visit, so the page cannot be built in advance.
export const dynamic = "force-dynamic";

export default async function HomePage({ params }: PageProps<"/[locale]">) {
  const { locale } = await params;
  setRequestLocale(locale as SiteLanguage);
  const t = await getTranslations("Home");
  const working = await isApiWorking();

  return (
    <>
      <h1 className={styles.title}>{t("title")}</h1>
      <p className={styles.text}>{t("text")}</p>
      <p className={working ? styles.good : styles.bad}>{working ? t("apiWorking") : t("apiDown")}</p>
    </>
  );
}
