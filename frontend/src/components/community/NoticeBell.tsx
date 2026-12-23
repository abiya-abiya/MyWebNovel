"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import styles from "../AccountMenu.module.css";

/** The notifications page sends this event after it marked something as read. */
export const NOTICES_READ = "notices-read";

export function NoticeBell() {
  const t = useTranslations("Notices");
  const [count, setCount] = useState(0);

  useEffect(() => {
    async function ask() {
      if (document.hidden) return;
      const result = await api<{ count: number }>("GET", "me/notifications/unread-count");
      if (result.ok) setCount(result.data.count);
    }
    void ask();
    const timer = setInterval(ask, 60_000);
    window.addEventListener(NOTICES_READ, ask);
    return () => {
      clearInterval(timer);
      window.removeEventListener(NOTICES_READ, ask);
    };
  }, []);

  return (
    <Link href="/notifications" aria-label={t("bell", { count })} className={styles.bell}>
      <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M6 9a6 6 0 0 1 12 0c0 6 2 7 2 8H4c0-1 2-2 2-8" strokeLinejoin="round" />
        <path d="M10 21h4" strokeLinecap="round" />
      </svg>
      {count > 0 && <span className={styles.badge}>{count > 99 ? "99+" : count}</span>}
    </Link>
  );
}
