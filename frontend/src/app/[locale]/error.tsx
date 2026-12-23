"use client";

import { useTranslations } from "next-intl";
import styles from "@/components/account/account.module.css";

export default function ErrorPage() {
  const t = useTranslations("ErrorPage");
  const errors = useTranslations("Errors");
  return (
    <>
      <h1 className={styles.title}>{t("title")}</h1>
      <p className={styles.text}>{errors("server")}</p>
      <button type="button" className={styles.quietButton} onClick={() => window.location.reload()}>
        {t("again")}
      </button>
    </>
  );
}
