"use client";

import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link } from "@/i18n/navigation";
import { api, type ApiResult } from "@/lib/api-client";
import { showDate } from "@/lib/date";
import { Field, Form } from "../account/Form";
import { useAuth } from "../AuthProvider";
import { Avatar } from "../Pictures";
import { Problem } from "../works/Problem";
import styles from "./community.module.css";
import type { Comment } from "./types";
import { useList } from "./useList";

type PanelProps = {
  /** The ID of the paragraph. */
  paragraph: string;
  quote: ReactNode;
  onClose: () => void;
  onCount: (change: number) => void;
};

/** Comments of one paragraph: from the right on a computer, from the bottom on a phone. */
export function CommentPanel({ paragraph, quote, onClose, onCount }: PanelProps) {
  const t = useTranslations("Comments");
  const dialog = useRef<HTMLDialogElement>(null);
  const path = `paragraphs/${paragraph}/comments`;
  const { rows, setRows, error, more } = useList<Comment>(path, "id");

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);

  return (
    <dialog
      ref={dialog}
      aria-label={t("title")}
      className={styles.panel}
      onClose={onClose}
      // The dark area around the panel belongs to the dialog itself.
      onClick={(event) => event.target === event.currentTarget && event.currentTarget.close()}
    >
      <div className={styles.inside}>
        <div className={styles.head}>
          <h2>{t("title")}</h2>
          <button type="button" className={styles.quiet} onClick={() => dialog.current?.close()}>
            {t("close")}
          </button>
        </div>
        <blockquote className={styles.quote}>{quote}</blockquote>
        <Write
          path={path}
          label={t("yourComment")}
          onDone={(comment) => {
            setRows((old = []) => [comment, ...old]);
            onCount(1);
          }}
        />
        {rows?.length === 0 && <p className={styles.muted}>{t("empty")}</p>}
        <List comments={rows ?? []} setComments={setRows} path={path} onCount={onCount} />
        <More more={more} />
        <Problem code={error} />
      </div>
    </dialog>
  );
}

type ListProps = {
  comments: Comment[];
  setComments: (change: (old?: Comment[]) => Comment[]) => void;
  path: string;
  onCount: (change: number) => void;
  onRemoved?: () => void;
};

function List({ comments, setComments, path, onCount, onRemoved }: ListProps) {
  return (
    <ul className={styles.list}>
      {comments.map((comment) => (
        <Row
          key={comment.id}
          comment={comment}
          path={path}
          onCount={onCount}
          onChange={(change) =>
            setComments((old = []) => old.map((row) => (row.id === comment.id ? { ...row, ...change } : row)))
          }
          onDeleted={() => {
            onCount(-1);
            onRemoved?.();
            // With answers under it, the place stays.
            setComments((old = []) =>
              old
                .map((row) => (row.id === comment.id ? { ...row, is_gone: true, body: "", author: null } : row))
                .filter((row) => !row.is_gone || row.reply_count > 0),
            );
          }}
        />
      ))}
    </ul>
  );
}

type RowProps = {
  comment: Comment;
  path: string;
  onCount: (change: number) => void;
  onChange: (change: Partial<Comment>) => void;
  onDeleted: () => void;
};

function Row({ comment, path, onCount, onChange, onDeleted }: RowProps) {
  const t = useTranslations("Comments");
  const { user } = useAuth();
  const [editing, setEditing] = useState(false);
  const [open, setOpen] = useState(false);
  const [problem, setProblem] = useState("");
  const address = `comments/${comment.id}`;

  async function change<T>(request: Promise<ApiResult<T>>, done: (data: T) => void) {
    const result = await request;
    setProblem(result.ok ? "" : result.error.code);
    if (result.ok) done(result.data);
  }

  const like = () =>
    change(
      api<Pick<Comment, "is_liked" | "like_count">>(comment.is_liked ? "DELETE" : "PUT", `${address}/like`),
      onChange,
    );
  const remove = () => window.confirm(t("deleteSure")) && change(api("DELETE", address), onDeleted);

  return (
    <li>
      {comment.is_gone ? (
        <p className={styles.muted}>{t("gone")}</p>
      ) : (
        <>
          <p className={styles.author}>
            {comment.author ? (
              <>
                <Avatar person={comment.author} />
                <Link href={`/profiles/${comment.author.slug}`}>{comment.author.display_name}</Link>
              </>
            ) : (
              <span className={styles.muted}>{t("deletedUser")}</span>
            )}
            <span className={styles.muted}>
              {showDate(comment.created_at)}
              {comment.edited_at && ` · ${t("edited")}`}
            </span>
          </p>
          {editing ? (
            <Form<Comment>
              submitLabel={t("save")}
              send={(values) => api("PATCH", address, values)}
              onDone={(answer) => {
                onChange(answer);
                setEditing(false);
              }}
            >
              {(errors) => (
                <Field name="body" label={t("edit")} defaultValue={comment.body} multiline rows={3} errors={errors} />
              )}
            </Form>
          ) : (
            <p className={styles.body}>{comment.body}</p>
          )}
        </>
      )}
      <div className={styles.tools}>
        {!comment.is_gone && (
          <button
            type="button"
            disabled={!user}
            aria-pressed={comment.is_liked}
            aria-label={t("like", { count: comment.like_count })}
            onClick={like}
          >
            {comment.is_liked ? "♥" : "♡"} {comment.like_count}
          </button>
        )}
        {comment.parent === null && (
          <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
            {comment.reply_count > 0 ? t("replies", { count: comment.reply_count }) : t("reply")}
          </button>
        )}
        {comment.is_mine && !comment.is_gone && (
          <>
            <button type="button" onClick={() => setEditing(!editing)}>
              {editing ? t("cancel") : t("edit")}
            </button>
            <button type="button" onClick={remove}>
              {t("delete")}
            </button>
          </>
        )}
        {!comment.is_mine && !comment.is_gone && <Link href={`/report?comment=${comment.id}`}>{t("report")}</Link>}
      </div>
      <Problem code={problem} />
      {open && <Replies parent={comment} path={path} onCount={onCount} onChange={onChange} />}
    </li>
  );
}

type RepliesProps = Pick<RowProps, "path" | "onCount" | "onChange"> & { parent: Comment };

function Replies({ parent, path, onCount, onChange }: RepliesProps) {
  const t = useTranslations("Comments");
  const { rows, setRows, error, more } = useList<Comment>(`comments/${parent.id}/replies`, "id");

  return (
    <div className={styles.replies}>
      <List
        comments={rows ?? []}
        setComments={setRows}
        path={path}
        onCount={onCount}
        onRemoved={() => onChange({ reply_count: parent.reply_count - 1 })}
      />
      <More more={more} />
      <Problem code={error} />
      {!parent.is_gone && (
        <Write
          path={path}
          parent={parent.id}
          label={t("yourReply")}
          onDone={(reply) => {
            setRows((old = []) => [...old, reply]);
            onChange({ reply_count: parent.reply_count + 1 });
            onCount(1);
          }}
        />
      )}
    </div>
  );
}

type WriteProps = { path: string; parent?: number; label: string; onDone: (comment: Comment) => void };

function Write({ path, parent, label, onDone }: WriteProps) {
  const t = useTranslations("Comments");
  const { user } = useAuth();
  if (user === undefined) return null;
  if (!user?.is_email_verified) {
    return (
      <p className={styles.muted}>
        {user ? <Link href="/account">{t("verifyFirst")}</Link> : <Link href="/login">{t("loginFirst")}</Link>}
      </p>
    );
  }
  return (
    <Form<Comment>
      submitLabel={t("send")}
      send={(values) => api("POST", path, { body: values.body, parent })}
      onDone={onDone}
    >
      {(errors) => <Field name="body" label={label} multiline rows={3} errors={errors} />}
    </Form>
  );
}

export function More({ more }: { more?: () => void }) {
  const t = useTranslations("Comments");
  if (!more) return null;
  return (
    <button type="button" className={styles.quiet} onClick={more}>
      {t("more")}
    </button>
  );
}
