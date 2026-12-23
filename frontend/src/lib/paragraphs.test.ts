import assert from "node:assert/strict";
import { test } from "node:test";
import { getSchema } from "@tiptap/core";
import { Bold } from "@tiptap/extension-bold";
import { Document } from "@tiptap/extension-document";
import { Italic } from "@tiptap/extension-italic";
import { Text } from "@tiptap/extension-text";
import { history, undo } from "@tiptap/pm/history";
import { EditorState, type Transaction } from "@tiptap/pm/state";
import {
  fromEditor,
  insertSlice,
  keepIdsUnique,
  newId,
  ParagraphWithId,
  toEditor,
  writeText,
} from "./paragraphs.ts";
import { readText } from "./text.ts";

const schema = getSchema([Document, Text, Bold, Italic, ParagraphWithId.configure({ chapter: 1 })]);
const start = [
  { id: "a", text: "One two" },
  { id: "b", text: "Three" },
];

function open(paragraphs = start) {
  let state = EditorState.create({
    doc: schema.nodeFromJSON(toEditor(paragraphs)),
    plugins: [history(), keepIdsUnique()],
  });
  return {
    change(make: (tr: Transaction) => Transaction) {
      state = state.apply(make(state.tr));
      return this;
    },
    undo() {
      undo(state, (tr) => (state = state.apply(tr)));
      return this;
    },
    get rows() {
      return fromEditor(state.doc.toJSON());
    },
    get state() {
      return state;
    },
  };
}

test("text goes to the editor and back without changes", () => {
  for (const text of ["Oddiy", "**a**b*c*", "***a***", "**a***b*", "*a***b**", "**a*b**c*", "2 \\* 2 \\\\ 3", "a \\**b*"]) {
    assert.equal(fromEditor(toEditor([{ id: "x", text }]))[0].text, text);
  }
});

test("marks are read", () => {
  assert.deepEqual(readText("a **b*c***"), [
    { text: "a ", bold: false, italic: false },
    { text: "b", bold: true, italic: false },
    { text: "c", bold: true, italic: true },
  ]);
  assert.deepEqual(readText("2 \\* 3 \\"), [{ text: "2 * 3 \\", bold: false, italic: false }]);
  assert.equal(writeText([{ text: "<b>*", bold: false, italic: false }]), "<b>\\*");
});

test("split: the first half keeps the ID", () => {
  const rows = open().change((tr) => tr.split(5)).rows;
  assert.deepEqual([rows[0], rows[1].text, rows[2]], [{ id: "a", text: "One " }, "two", start[1]]);
  assert.match(rows[1].id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});

test("Enter at the start or the end: the text keeps the ID, not the empty line", () => {
  assert.deepEqual(open().change((tr) => tr.split(1)).rows, start);
  assert.deepEqual(open().change((tr) => tr.split(8)).rows, start);
});

test("join: the first ID stays", () => {
  assert.deepEqual(open().change((tr) => tr.join(9)).rows, [{ id: "a", text: "One twoThree" }]);
});

test("undo gives the old IDs back", () => {
  assert.deepEqual(open().change((tr) => tr.split(5)).undo().rows, start);
  assert.deepEqual(open().change((tr) => tr.join(9)).undo().rows, start);
  assert.deepEqual(open().change((tr) => tr.delete(0, 9)).undo().rows, start);
});

test("a moved paragraph keeps its ID, a copy gets a new one", () => {
  const editor = open();
  const first = editor.state.doc.child(0);
  assert.deepEqual(editor.change((tr) => tr.delete(0, 9).insert(7, first)).rows, [start[1], start[0]]);
  const rows = open().change((tr) => tr.insert(16, first)).rows;
  assert.deepEqual([rows.length, rows[0].id, new Set(rows.map((row) => row.id)).size], [3, "a", 3]);
});

test("cut and paste: every moved paragraph keeps its ID", () => {
  const four = ["a", "b", "c", "d"].map((id) => ({ id, text: id.repeat(3) })); // Each takes 5 places.
  const move = (from: number, to: number, target: number) => {
    const editor = open(four);
    const slice = editor.state.doc.slice(from, to, true); // The same as selection.content().
    editor.change((tr) => tr.delete(from, to));
    editor.change((tr) => insertSlice(tr, target, slice));
    return editor.rows.map(({ id, text }) => `${id}:${text}`).join(" ");
  };
  // b and c to the start of a.
  assert.equal(move(5, 15, 1), "b:bbb c:ccc a:aaa d:ddd");
  // b and c to the end of d.
  assert.equal(move(5, 15, 9), "a:aaa d:ddd b:bbb c:ccc");
  // Only the text of b, so an empty line stays behind. Before it and after it.
  assert.equal(move(6, 9, 1), "b:bbb a:aaa c:ccc d:ddd");
  assert.equal(move(6, 9, 16), "a:aaa c:ccc d:ddd b:bbb");
  // Back into the empty line.
  assert.equal(move(6, 9, 6), "a:aaa b:bbb c:ccc d:ddd");
});

test("copy and paste: the original keeps its ID, wherever the copy goes", () => {
  const copy = (from: number, to: number, target: number) => {
    const editor = open();
    const slice = editor.state.doc.slice(from, to, true);
    const { rows } = editor.change((tr) => insertSlice(tr, target, slice));
    assert.equal(new Set(rows.map((row) => row.id)).size, rows.length);
    return rows.map(({ id, text }) => `${id.length === 1 ? id : "new"}:${text}`).join(" ");
  };
  // Both paragraphs above themselves.
  assert.equal(copy(1, 15, 1), "new:One two new:Three a:One two b:Three");
  // Both paragraphs into the middle of the first one.
  assert.equal(copy(1, 15, 4), "a:OneOne two new:Three two b:Three");
  // A few words into a sentence stay in that sentence.
  assert.equal(copy(1, 4, 15), "a:One two b:ThreeOne");
  assert.equal(copy(10, 15, 1), "a:ThreeOne two b:Three");
});

test("empty lines are not saved", () => {
  assert.deepEqual(fromEditor(toEditor([])), []);
  assert.deepEqual(fromEditor(toEditor([{ id: "a", text: " " }])), []);
});

test("IDs are different", () => assert.notEqual(newId(), newId()));
