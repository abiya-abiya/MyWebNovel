"use client";

import { useTranslations } from "next-intl";
import { useRef } from "react";
import { Link, usePathname } from "@/i18n/navigation";
import { useAuth } from "./AuthProvider";
import { NoticeBell } from "./community/NoticeBell";
import { Avatar } from "./Pictures";
import styles from "./AccountMenu.module.css";

export function AccountMenu() {
  const t = useTranslations("AccountMenu");
  const { user } = useAuth();
  const pathname = usePathname();
  const menu = useRef<HTMLDetailsElement>(null);

  function close() {
    if (menu.current) menu.current.open = false;
  }

  return (
    <nav aria-label={t("label")} className={styles.menu}>
      {user && (
        <>
          <NoticeBell />
          {/* The key closes the list when another page opens. */}
          <details
            key={pathname}
            ref={menu}
            className={styles.dropdown}
            onBlur={(event) => !event.currentTarget.contains(event.relatedTarget) && close()}
            onKeyDown={(event) => event.key === "Escape" && close()}
          >
            <summary className={styles.link}>
              <Avatar person={user.profile} />
              <span className={styles.name}>{user.username}</span>
            </summary>
            {/* tabIndex: a click on the edge of the list must not close it. */}
            <div className={styles.links} tabIndex={-1}>
              <Link href="/library">{t("library")}</Link>
              <Link href="/works">{t("works")}</Link>
              <Link href={`/profiles/${user.profile.slug}`}>{t("profile")}</Link>
              <Link href="/account">{t("account")}</Link>
            </div>
          </details>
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
