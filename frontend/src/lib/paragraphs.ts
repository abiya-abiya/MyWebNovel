// The text of a chapter in the editor: how it becomes text for the API, and how each
// paragraph keeps its ID. The rules are in docs/02, section 4.

import type { JSONContent } from "@tiptap/core";
import { Paragraph } from "@tiptap/extension-paragraph";
import { Fragment, type Node, Slice } from "@tiptap/pm/model";
import { Plugin, Selection, type Transaction } from "@tiptap/pm/state";

export type ApiParagraph = { id: string; text: string };
export type Run = { text: string; bold: boolean; italic: boolean };

/**
 * Reads **bold** and *italic*. Each mark switches bold or italic on or off, so they may overlap.
 * A real star is written \* and a real backslash \\.
 */
export function readText(text: string): Run[] {
  const runs: Run[] = [];
  let bold = false;
  let italic = false;
  for (const [token] of text.matchAll(/\\[\\*]|\*\*|[^\\*]+|[\\*]/g)) {
    if (token === "**") bold = !bold;
    else if (token === "*") italic = !italic;
    else {
      const plain = token.length === 2 && token[0] === "\\" ? token[1] : token;
      const last = runs.at(-1);
      if (last && last.bold === bold && last.italic === italic) last.text += plain;
      else runs.push({ text: plain, bold, italic });
    }
  }
  return runs;
}

export function writeText(runs: Run[]): string {
  let text = "";
  let bold = false;
  let italic = false;
  for (const run of [...runs, { text: "", bold: false, italic: false }]) {
    if (run.bold !== bold) text += "**";
    if (run.italic !== italic) text += "*";
    ({ bold, italic } = run);
    text += run.text.replace(/[\\*]/g, "\\$&");
  }
  return text;
}

export function toEditor(paragraphs: ApiParagraph[]): JSONContent {
  const content = paragraphs.map(({ id, text }) => ({
    type: "paragraph",
    attrs: { id },
    content: readText(text).map((run) => ({
      type: "text",
      text: run.text,
      marks: [...(run.bold ? [{ type: "bold" }] : []), ...(run.italic ? [{ type: "italic" }] : [])],
    })),
  }));
  return { type: "doc", content: content.length ? content : [{ type: "paragraph" }] };
}

/** Empty lines are not saved. */
export function fromEditor(doc: JSONContent): ApiParagraph[] {
  return (doc.content ?? []).flatMap(({ attrs, content = [] }) => {
    const has = (marks: JSONContent["marks"], type: string) => marks?.some((mark) => mark.type === type) ?? false;
    const runs = content.map(({ text = "", marks }) => ({
      text,
      bold: has(marks, "bold"),
      italic: has(marks, "italic"),
    }));
    return runs.some((run) => run.text.trim()) ? [{ id: attrs?.id as string, text: writeText(runs) }] : [];
  });
}

/** A random UUID. crypto.randomUUID does not exist when a phone opens the site over plain http. */
export function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
}

/** After each change: every paragraph has an ID, and no ID stands twice. */
export const keepIdsUnique = () =>
  new Plugin({
    appendTransaction(transactions, _before, state) {
      if (!transactions.some((transaction) => transaction.docChanged)) return null;
      const owners = new Map<string, { position: number; node: Node }>();
      const needNew: number[] = [];
      state.doc.forEach((node, position) => {
        const id = node.attrs.id as string | null;
        const first = id ? owners.get(id) : undefined;
        if (id && !first) {
          owners.set(id, { position, node });
        } else if (id && first && !first.node.textContent.trim() && node.textContent.trim()) {
          // "Enter" at the start of a paragraph: the comments stay with the text, not with the empty line.
          needNew.push(first.position);
          owners.set(id, { position, node });
        } else {
          needNew.push(position);
        }
      });
      if (!needNew.length) return null;
      const fix = state.tr;
      for (const position of needNew) fix.setNodeAttribute(position, "id", newId());
      return fix;
    },
  });

/**
 * Puts pasted or dropped text at `position`, so that every ID stays with its own text.
 *
 * The editor normally joins the first pasted paragraph with the one at the cursor. At the start
 * of a paragraph this moves every ID one step, and comments stand next to the wrong text.
 */
export function insertSlice(tr: Transaction, position: number, slice: Slice): Transaction {
  // Text that is still in the chapter was copied, not moved. The original keeps its ID.
  const stillHere = new Set(tr.doc.content.content.map((node) => node.textContent.trim() && node.attrs.id));
  const nodes = slice.content.content.map((node) =>
    stillHere.has(node.attrs.id) ? node.type.create({ ...node.attrs, id: null }, node.content, node.marks) : node,
  );
  const place = tr.doc.resolve(position);
  const pasted = nodes.filter((node) => node.textContent.trim());
  const isEmpty = place.parent.content.size === 0;
  const atStart = place.parentOffset === 0;
  const atEnd = place.parentOffset === place.parent.content.size;
  const isMoved = pasted.some((node) => node.attrs.id);

  const asParagraphs =
    place.depth === 1 &&
    pasted.length > 0 &&
    pasted.every((node) => node.type === place.parent.type) &&
    (isMoved ? atStart || atEnd : atStart && !isEmpty && pasted.length > 1);
  if (!asParagraphs) {
    return tr.replace(position, position, new Slice(Fragment.from(nodes), slice.openStart, slice.openEnd));
  }
  const from = atStart ? place.before() : place.after();
  tr.replaceWith(from, isEmpty ? place.after() : from, pasted);
  const end = pasted.reduce((sum, node) => sum + node.nodeSize, from);
  return tr.setSelection(Selection.near(tr.doc.resolve(end), -1));
}

const pasteParagraphs = () =>
  new Plugin({
    props: {
      handlePaste(view, _event, slice) {
        if (!slice.size) return false; // An image, for example. The selected text must stay.
        const tr = view.state.tr.deleteSelection();
        view.dispatch(insertSlice(tr, tr.selection.from, slice).scrollIntoView().setMeta("paste", true));
        return true;
      },
      handleDrop(view, event, slice, isMove) {
        const target = view.posAtCoords({ left: event.clientX, top: event.clientY });
        if (!target || !slice.size) return false;
        const tr = view.state.tr;
        if (isMove) tr.deleteSelection();
        view.dispatch(insertSlice(tr, tr.mapping.map(target.pos), slice).setMeta("uiEvent", "drop"));
        view.focus();
        return true;
      },
    },
  });

/** A paragraph with a permanent ID. */
export const ParagraphWithId = Paragraph.extend<{ chapter: number; HTMLAttributes: Record<string, unknown> }>({
  addAttributes() {
    const chapter = String(this.options.chapter);
    return {
      id: {
        default: null,
        // Cut and paste keeps the ID, so a moved paragraph keeps its comments. Text that was
        // copied from another chapter gets new IDs, because the server refuses the old ones.
        renderHTML: ({ id }) => (id ? { "data-id": id, "data-chapter": chapter } : {}),
        parseHTML: (element) => (element.dataset.chapter === chapter ? (element.dataset.id ?? null) : null),
      },
    };
  },
  addProseMirrorPlugins() {
    return [keepIdsUnique(), pasteParagraphs()];
  },
  // A line break inside a paragraph becomes a new paragraph. Without this, two words would join.
  transformPastedHTML: (html) => html.replace(/<br\b[^>]*>/gi, "</p><p>"),
});
