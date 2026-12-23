"use client";

import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import { showTime } from "@/lib/date";
import { Problem } from "../works/Problem";
import { More } from "./CommentPanel";
import styles from "./community.module.css";
import { useLoginRequired } from "./Library";
import { NOTICES_READ } from "./NoticeBell";
import type { Notice } from "./types";
import { useList } from "./useList";

function address({ type, novel, language, number, paragraph, edition }: Notice) {
  if (type === "new_chapter") return `/novels/${novel}/${language}/${number}`;
  if (type === "comment_reply") return `/novels/${novel}/${language}/${number}#p-${paragraph}`;
  return `/works/${edition}`;
}

export function Notices() {
  const t = useTranslations("Notices");
  const user = useLoginRequired();
  const { rows, error, more } = useList<Notice>("me/notifications", "id");

  // What is on the screen counts as read. It stays bold until the page is opened again.
  useEffect(() => {
    const ids = rows?.filter((row) => !row.is_read).map((row) => row.id) ?? [];
    // The server takes at most 100 at once.
    if (!ids.length) return;
    void api("POST", "me/notifications/read", { ids: ids.slice(-100) }).then((result) => {
      if (result.ok) window.dispatchEvent(new Event(NOTICES_READ));
    });
  }, [rows]);

  if (!user || !rows) return <Problem code={user ? error : ""} />;
  return (
    <>
      {rows.length === 0 && <p>{t("empty")}</p>}
      <ul className={styles.list}>
        {rows.map((row) => (
          <li key={row.id}>
            <Link href={address(row)} className={row.is_read ? undefined : styles.new}>
              {t(row.type, { title: row.title, number: row.number ?? 0, author: row.author || t("somebody") })}
            </Link>
            <p className={styles.muted}>{showTime(row.created_at)}</p>
          </li>
        ))}
      </ul>
      <More more={more} />
      <Problem code={error} />
    </>
  );
}
