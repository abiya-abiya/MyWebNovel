"use client";

import { useLocale, useTranslations } from "next-intl";
import type { MouseEvent } from "react";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { routing, type SiteLanguage } from "@/i18n/routing";
import styles from "./LanguageSwitch.module.css";

const names = { uz: "Oʻzbekcha", en: "English", ru: "Русский" };

export function LanguageSwitch() {
  const t = useTranslations("LanguageSwitch");
  const current = useLocale();
  const pathname = usePathname();
  const router = useRouter();

  // Links from our emails keep their secret after "#". Do not lose it when the language changes.
  function keepRestOfAddress(event: MouseEvent, locale: SiteLanguage) {
    const rest = window.location.search + window.location.hash;
    if (!rest || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    router.replace(pathname + rest, { locale });
  }

  return (
    <nav aria-label={t("label")} className={styles.list}>
      {routing.locales.map((locale) => (
        <Link
          key={locale}
          href={pathname}
          locale={locale}
          lang={locale}
          aria-current={locale === current ? "true" : undefined}
          className={styles.item}
          onClick={(event) => keepRestOfAddress(event, locale)}
        >
          {names[locale]}
        </Link>
      ))}
    </nav>
  );
}
