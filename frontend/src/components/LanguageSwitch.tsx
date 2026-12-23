"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";
import { routing } from "@/i18n/routing";
import styles from "./LanguageSwitch.module.css";

const names = { uz: "Oʻzbekcha", en: "English", ru: "Русский" };

export function LanguageSwitch() {
  const t = useTranslations("LanguageSwitch");
  const current = useLocale();
  const pathname = usePathname();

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
        >
          {names[locale]}
        </Link>
      ))}
    </nav>
  );
}
