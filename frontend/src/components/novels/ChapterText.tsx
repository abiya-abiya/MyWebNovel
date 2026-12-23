"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import type { ReaderParagraph } from "@/lib/api";
import { api } from "@/lib/api-client";
import { readText } from "@/lib/text";
import { useAuth } from "../AuthProvider";
import { CommentPanel } from "../community/CommentPanel";
import type { Mine } from "../community/types";
import styles from "./novels.module.css";

type Props = { slug: string; lang: string; number: number; paragraphs: ReaderParagraph[] };

/** The text of a chapter. It is in the first HTML, so search engines can read it. */
export function ChapterText({ slug, lang, number, paragraphs }: Props) {
  const t = useTranslations("Comments");
  const { user } = useAuth();
  const userId = user?.id;
  const [added, setAdded] = useState<Record<string, number>>({});
  const [open, setOpen] = useState<ReaderParagraph>();

  // A notification about a reply opens the comments of that paragraph.
  useEffect(() => {
    const id = window.location.hash.replace(/^#p-/, "");
    setOpen(paragraphs.find((paragraph) => paragraph.id === id));
  }, [paragraphs]);

  // Remember the place, but only for novels in the library.
  useEffect(() => {
    if (!userId) return;
    let current = true;
    void api<Mine>("GET", `novels/${slug}/mine`).then((result) => {
      if (!current || !result.ok || !result.data.library) return;
      void api("PATCH", `me/library/${slug}`, { language: lang, last_chapter_number: number });
    });
    return () => {
      current = false;
    };
  }, [userId, slug, lang, number]);

  return (
    <>
      <div className={styles.text}>
        {paragraphs.map((paragraph) => {
          const count = paragraph.comment_count + (added[paragraph.id] ?? 0);
          return (
            <p key={paragraph.id} id={`p-${paragraph.id}`}>
              <span lang={lang}>
                <Text text={paragraph.text} />
              </span>{" "}
              <button
                type="button"
                className={styles.bubble}
                aria-label={t("open", { count })}
                onClick={() => setOpen(paragraph)}
              >
                <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <path d="M4 4h16v12H10l-5 4v-4H4z" strokeWidth="2" strokeLinejoin="round" />
                </svg>
                {count > 0 && count}
              </button>
            </p>
          );
        })}
      </div>
      {open && (
        <CommentPanel
          key={open.id}
          paragraph={open.id}
          quote={
            <span lang={lang}>
              <Text text={open.text} />
            </span>
          }
          onClose={() => setOpen(undefined)}
          onCount={(change) => setAdded((old) => ({ ...old, [open.id]: (old[open.id] ?? 0) + change }))}
        />
      )}
    </>
  );
}

function Text({ text }: { text: string }) {
  return readText(text).map((run, index) => {
    const inner = run.italic ? <em>{run.text}</em> : run.text;
    return run.bold ? <strong key={index}>{inner}</strong> : <span key={index}>{inner}</span>;
  });
}
