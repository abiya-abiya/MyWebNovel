// How the text of a paragraph is stored. Apart from the editor code, so the reader page stays small.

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
