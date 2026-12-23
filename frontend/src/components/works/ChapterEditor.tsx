"use client";

import { Bold } from "@tiptap/extension-bold";
import { Document } from "@tiptap/extension-document";
import { Italic } from "@tiptap/extension-italic";
import { Text } from "@tiptap/extension-text";
import { UndoRedo } from "@tiptap/extensions";
import { EditorContent, useEditor, useEditorState } from "@tiptap/react";
import { useTranslations } from "next-intl";
import { useId, useRef, useState } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { api, type ApiResult } from "@/lib/api-client";
import { fromEditor, ParagraphWithId, toEditor } from "@/lib/paragraphs";
import formStyles from "../account/Form.module.css";
import { Problem } from "./Problem";
import type { MyChapter } from "./types";
import { useMine } from "./useMine";
import { useUnsavedWarning } from "./useUnsavedWarning";
import styles from "./works.module.css";

export function ChapterEditor({ id }: { id: string }) {
  const { data: chapter, error } = useMine<MyChapter>(`chapters/${encodeURIComponent(id)}`);
  return chapter ? <Editor chapter={chapter} /> : <Problem code={error} />;
}

function Editor({ chapter }: { chapter: MyChapter }) {
  const t = useTranslations("Editor");
  const works = useTranslations("Works");
  const router = useRouter();
  const id = useId();
  const path = `chapters/${chapter.id}`;
  // The last answer of the server. The text on the screen is never replaced with it,
  // because the author may have typed more in the meantime.
  const [server, setServer] = useState(chapter);
  const [number, setNumber] = useState(String(chapter.number));
  const [title, setTitle] = useState(chapter.title);
  const [unsaved, setUnsaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState({ code: "", field: "" });
  const changes = useRef(0);

  function changed() {
    changes.current += 1;
    setUnsaved(true);
  }

  const editor = useEditor({
    immediatelyRender: false, // Next.js also makes this page on the server.
    extensions: [Document, Text, Bold, Italic, UndoRedo, ParagraphWithId.configure({ chapter: chapter.id })],
    content: toEditor(chapter.paragraphs),
    onUpdate: changed,
    editorProps: {
      attributes: { class: styles.text, role: "textbox", "aria-multiline": "true", "aria-label": t("text") },
    },
  });
  useUnsavedWarning(unsaved, t("leave"));

  function showProblem(result: ApiResult<MyChapter>) {
    if (result.ok) {
      setProblem({ code: "", field: "" });
    } else {
      const [field, codes] = Object.entries(result.error.fields)[0] ?? ["", []];
      setProblem({ code: codes[0] ?? result.error.code, field });
    }
  }

  async function save() {
    if (!editor) return false;
    const before = changes.current;
    const result = await api<MyChapter>("PUT", path, {
      number,
      title,
      updated_at: server.updated_at,
      paragraphs: fromEditor(editor.getJSON()),
    });
    showProblem(result);
    if (!result.ok) return false;
    setServer(result.data);
    if (changes.current === before) setUnsaved(false);
    return true;
  }

  async function run(work: () => Promise<unknown>) {
    setBusy(true);
    await work();
    setBusy(false);
  }

  const setPublished = async (step: "publish" | "unpublish") => {
    if (step === "publish" && unsaved && !(await save())) return;
    const result = await api<MyChapter>("POST", `${path}/${step}`);
    showProblem(result);
    // Keep our own updated_at. Another tab may have saved newer text, and the next save must notice it.
    if (result.ok) setServer((old) => ({ ...result.data, updated_at: old.updated_at }));
  };

  async function remove() {
    if (!window.confirm(t("deleteSure"))) return;
    const result = await api("DELETE", path);
    if (!result.ok) return setProblem({ code: result.error.code, field: "" });
    setUnsaved(false);
    router.replace(`/works/${server.edition}`);
  }

  const isPublished = server.state === "published";
  return (
    <>
      <p className={styles.links}>
        <Link href={`/works/${server.edition}`}>{t("back")}</Link>
        <span className={styles.muted}>{works(`state_${server.state}`)}</span>
      </p>
      <div className={styles.head}>
        <div className={formStyles.field}>
          <label htmlFor={`${id}-number`}>{t("number")}</label>
          <div className={formStyles.inputRow}>
            <input
              id={`${id}-number`}
              inputMode="numeric"
              value={number}
              onChange={({ target }) => {
                setNumber(target.value);
                changed();
              }}
            />
          </div>
        </div>
        <div className={formStyles.field}>
          <label htmlFor={`${id}-title`}>{t("title")}</label>
          <div className={formStyles.inputRow}>
            <input
              id={`${id}-title`}
              maxLength={200}
              value={title}
              onChange={({ target }) => {
                setTitle(target.value);
                changed();
              }}
            />
          </div>
        </div>
      </div>

      {editor && <Toolbar editor={editor} />}
      <EditorContent editor={editor} />

      <div className={styles.bar}>
        <button type="button" className={styles.button} disabled={busy || !unsaved} onClick={() => run(save)}>
          {t("save")}
        </button>
        {server.state !== "hidden" && (
          <button
            type="button"
            className={styles.quiet}
            disabled={busy}
            onClick={() => run(() => setPublished(isPublished ? "unpublish" : "publish"))}
          >
            {t(isPublished ? "unpublish" : "publish")}
          </button>
        )}
        <span role="status" className={styles.muted}>
          {t(busy ? "saving" : unsaved ? "unsaved" : "saved")}
        </span>
      </div>
      <Problem code={problem.code} field={problem.field} />
      {isPublished && <p className={styles.muted}>{t("liveHint")}</p>}
      {!server.published_at && server.state === "draft" && (
        <button type="button" className={styles.danger} disabled={busy} onClick={() => run(remove)}>
          {t("delete")}
        </button>
      )}
    </>
  );
}

function Toolbar({ editor }: { editor: NonNullable<ReturnType<typeof useEditor>> }) {
  const t = useTranslations("Editor");
  const state = useEditorState({
    editor,
    selector: ({ editor }) => ({
      bold: editor.isActive("bold"),
      italic: editor.isActive("italic"),
      undo: editor.can().undo(),
      redo: editor.can().redo(),
    }),
  });
  const start = () => editor.chain().focus();
  const marks = [
    { name: "bold", active: state.bold, run: () => start().toggleBold().run() },
    { name: "italic", active: state.italic, run: () => start().toggleItalic().run() },
  ] as const;
  const steps = [
    { name: "undo", possible: state.undo, run: () => start().undo().run() },
    { name: "redo", possible: state.redo, run: () => start().redo().run() },
  ] as const;
  // Without this, a tap on a button closes the keyboard and loses the selected text.
  const keepFocus = (event: React.MouseEvent) => event.preventDefault();

  return (
    <div role="toolbar" aria-label={t("text")} className={styles.toolbar} onMouseDown={keepFocus}>
      {marks.map(({ name, active, run }) => (
        <button key={name} type="button" aria-pressed={active} onClick={run}>
          {t(name)}
        </button>
      ))}
      {steps.map(({ name, possible, run }) => (
        <button key={name} type="button" disabled={!possible} onClick={run}>
          {t(name)}
        </button>
      ))}
    </div>
  );
}
