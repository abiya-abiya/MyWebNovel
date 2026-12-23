"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { Cover } from "../Pictures";
import { Problem } from "../works/Problem";
import { More } from "./CommentPanel";
import styles from "./community.module.css";
import type { LibraryItem } from "./types";
import { useList } from "./useList";

/** Pages for one person: guests go to the login page. */
export function useLoginRequired() {
  const { user } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (user === null) router.replace("/login");
  }, [user, router]);
  return user;
}

export function Library() {
  const t = useTranslations("Library");
  const user = useLoginRequired();
  const { rows, setRows, error, more } = useList<LibraryItem>("me/library", "slug");
  const [problem, setProblem] = useState("");

  async function setNotify(slug: string, notify: boolean) {
    const result = await api("PATCH", `me/library/${slug}`, { notify });
    setProblem(result.ok ? "" : result.error.code);
    if (result.ok) setRows((old) => old?.map((row) => (row.slug === slug ? { ...row, notify } : row)));
  }

  async function remove(slug: string) {
    const result = await api("DELETE", `me/library/${slug}`);
    setProblem(result.ok ? "" : result.error.code);
    if (result.ok) setRows((old) => old?.filter((row) => row.slug !== slug));
  }

  if (!user || !rows) return <Problem code={user ? error : ""} />;
  return (
    <>
      {rows.length === 0 && <p>{t("empty")}</p>}
      <Problem code={problem || error} />
      <ul className={styles.list}>
        {rows.map((row) => {
          const page = `/novels/${row.slug}/${row.language.code}`;
          const place = row.last_chapter_number;
          return (
            <li key={row.slug} className={styles.item}>
              <Cover work={row} />
              <div className={styles.about}>
                <h2 lang={row.language.code}>
                  <Link href={page}>{row.title}</Link>
                </h2>
                <p className={styles.muted}>
                  {row.language.name}
                  {row.last_published !== null && ` · ${t("newest", { number: row.last_published })}`}
                </p>
                {place !== null && (
                  <p>
                    <Link href={`${page}/${place}`}>{t("continue", { number: place })}</Link>
                  </p>
                )}
                <label className={styles.notify}>
                  <input
                    type="checkbox"
                    checked={row.notify}
                    onChange={(event) => setNotify(row.slug, event.target.checked)}
                  />
                  {t("notify")}
                </label>
                <button type="button" className={styles.quiet} onClick={() => remove(row.slug)}>
                  {t("remove")}
                </button>
              </div>
            </li>
          );
        })}
      </ul>
      <More more={more} />
    </>
  );
}
