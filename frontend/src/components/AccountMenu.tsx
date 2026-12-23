"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { useAuth } from "./AuthProvider";
import styles from "./AccountMenu.module.css";

export function AccountMenu() {
  const t = useTranslations("AccountMenu");
  const { user } = useAuth();

  return (
    <nav aria-label={t("label")} className={styles.menu}>
      {user && (
        <>
          <Link href="/works" className={styles.link}>
            {t("works")}
          </Link>
          <Link href="/account" className={styles.link}>
            {user.username}
          </Link>
        </>
      )}
      {user === null && (
        <>
          <Link href="/login" className={styles.link}>
            {t("login")}
          </Link>
          <Link href="/register" className={styles.button}>
            {t("register")}
          </Link>
        </>
      )}
    </nav>
  );
}
