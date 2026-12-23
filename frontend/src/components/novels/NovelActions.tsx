"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { api, type ApiResult } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import type { Mine } from "../community/types";
import { Problem } from "../works/Problem";
import styles from "./novels.module.css";

type Props = { slug: string; lang: string; likeCount: number; firstChapter?: number };

export function NovelActions({ slug, lang, likeCount, firstChapter }: Props) {
  const t = useTranslations("Novel");
  const router = useRouter();
  const { user } = useAuth();
  const userId = user?.id;
  const [mine, setMine] = useState<Mine>();
  const [likes, setLikes] = useState(likeCount);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!userId) return;
    void api<Mine>("GET", `novels/${slug}/mine`).then((result) => {
      if (result.ok) setMine(result.data);
    });
  }, [userId, slug]);

  async function change<T>(request: () => Promise<ApiResult<T>>, done: (data: T) => void) {
    if (!user) return router.push("/login");
    setBusy(true);
    const result = await request();
    setBusy(false);
    setProblem(result.ok ? "" : result.error.code);
    if (result.ok) done(result.data);
  }

  const like = () =>
    change(
      () => api<{ is_liked: boolean; like_count: number }>(mine?.is_liked ? "DELETE" : "PUT", `novels/${slug}/like`),
      (answer) => {
        setMine((old) => ({ library: null, ...old, is_liked: answer.is_liked }));
        setLikes(answer.like_count);
      },
    );
  const save = () =>
    change(
      () =>
        mine?.library
          ? api<Mine | null>("DELETE", `me/library/${slug}`)
          : api<Mine | null>("PUT", `me/library/${slug}`, { language: lang }),
      (answer) => setMine((old) => answer ?? { is_liked: false, ...old, library: null }),
    );

  const place = mine?.library?.last_chapter_number;
  return (
    <>
      <div className={styles.actions}>
        {place != null ? (
          <Link href={`/novels/${slug}/${mine?.library?.language}/${place}`} className={styles.action}>
            {t("continue", { number: place })}
          </Link>
        ) : (
          firstChapter !== undefined && (
            <Link href={`/novels/${slug}/${lang}/${firstChapter}`} className={styles.action}>
              {t("start")}
            </Link>
          )
        )}
        <button type="button" disabled={busy} aria-pressed={Boolean(mine?.library)} onClick={save}>
          {mine?.library ? t("saved") : t("save")}
        </button>
        <button
          type="button"
          disabled={busy}
          aria-pressed={Boolean(mine?.is_liked)}
          aria-label={t("like", { count: likes })}
          onClick={like}
        >
          {mine?.is_liked ? "♥" : "♡"} {likes}
        </button>
      </div>
      <Problem code={problem} />
    </>
  );
}
