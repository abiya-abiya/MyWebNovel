"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import { Field, Form } from "../account/Form";
import { PictureForm } from "../account/PictureForm";
import { Cover } from "../Pictures";
import { Problem } from "./Problem";
import { SendForReview } from "./SendForReview";
import type { ChapterRow, MyChapter, MyEdition } from "./types";
import { useMine } from "./useMine";
import styles from "./works.module.css";

export function EditionManager({ id }: { id: string }) {
  const t = useTranslations("Edition");
  const works = useTranslations("Works");
  const form = useTranslations("NewWork");
  const router = useRouter();
  const path = `editions/${encodeURIComponent(id)}`;
  const { data: edition, setData: setEdition, error } = useMine<MyEdition>(path);
  const { data: chapters, error: chaptersError } = useMine<ChapterRow[]>(`${path}/chapters`);
  const [saved, setSaved] = useState(false);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  if (!edition || !chapters) return <Problem code={error || chaptersError} />;

  async function newChapter() {
    setBusy(true);
    const result = await api<MyChapter>("POST", `${path}/chapters`, {});
    if (result.ok) return router.push(`/works/chapters/${result.data.id}`);
    setProblem(result.error.code);
    setBusy(false);
  }

  async function remove() {
    if (!window.confirm(t("deleteSure"))) return;
    const result = await api("DELETE", path);
    if (result.ok) router.replace("/works");
    else setProblem(result.error.code);
  }

  return (
    <>
      <h1 lang={edition.language.code} className={styles.title}>
        {edition.title}
      </h1>
      <p className={styles.muted}>
        {edition.language.name} · {works(`state_${edition.state}`)}
      </p>
      <p className={styles.links}>
        {edition.state === "published" && (
          <Link href={`/novels/${edition.novel}/${edition.language.code}`}>{t("open")}</Link>
        )}
        <Link href={`/works/new?novel=${edition.novel}`}>{t("addLanguage")}</Link>
      </p>

      <h2 className={styles.subtitle}>{t("chapters")}</h2>
      {chapters.length === 0 && <p className={styles.muted}>{t("noChapters")}</p>}
      <ol className={styles.list}>
        {chapters.map((chapter) => (
          <li key={chapter.id}>
            <Link href={`/works/chapters/${chapter.id}`} className={styles.row}>
              {[t("chapter", { number: chapter.number }), chapter.title].filter(Boolean).join(". ")}
            </Link>
            <p className={styles.muted}>{works(`state_${chapter.state}`)}</p>
          </li>
        ))}
      </ol>
      <button type="button" className={styles.button} disabled={busy} onClick={newChapter}>
        {t("newChapter")}
      </button>
      <Problem code={problem} />

      {edition.can_change_cover && (
        <details className={styles.details}>
          <summary>{t("cover")}</summary>
          {edition.cover && <Cover work={edition} />}
          <PictureForm
            path={`novels/${edition.novel}/cover`}
            picture={edition.cover}
            hint={t("coverHint")}
            onChange={(cover) => setEdition({ ...edition, cover })}
          />
        </details>
      )}

      <SendForReview edition={edition} onChange={setEdition} />

      <details className={styles.details}>
        <summary>{t("edit")}</summary>
        <Form<MyEdition>
          submitLabel={t("save")}
          send={(values) => {
            setSaved(false);
            return api("PATCH", path, values);
          }}
          onDone={(answer) => {
            setEdition(answer);
            setSaved(true);
          }}
        >
          {(errors) => (
            <>
              <Field name="title" label={form("editionTitle")} defaultValue={edition.title} errors={errors} />
              <Field
                name="synopsis"
                label={form("synopsis")}
                defaultValue={edition.synopsis}
                multiline
                errors={errors}
              />
            </>
          )}
        </Form>
        {saved && <p role="status">{t("saved")}</p>}
      </details>
      {!edition.published_at && (
        <button type="button" className={styles.danger} onClick={remove}>
          {t("delete")}
        </button>
      )}
    </>
  );
}
