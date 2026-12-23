"use client";

import { useTranslations } from "next-intl";
import { Link } from "@/i18n/navigation";
import { Problem } from "./Problem";
import type { MyEdition } from "./types";
import { useMine } from "./useMine";
import styles from "./works.module.css";

export function MyWorks() {
  const t = useTranslations("Works");
  const { data: works, error } = useMine<MyEdition[]>("me/editions");

  if (!works) return <Problem code={error} />;
  return (
    <>
      <Link href="/works/new" className={styles.button}>
        {t("new")}
      </Link>
      {works.length === 0 && <p className={styles.muted}>{t("empty")}</p>}
      <ul className={styles.list}>
        {works.map(({ id, title, language, state }) => (
          <li key={id}>
            <Link href={`/works/${id}`} lang={language.code} className={styles.row}>
              {title}
            </Link>
            <p className={styles.muted}>
              {language.name} · {t(`state_${state}`)}
            </p>
          </li>
        ))}
      </ul>
    </>
  );
}
