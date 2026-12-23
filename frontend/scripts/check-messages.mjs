// Fails when uz.json, en.json and ru.json do not contain the same texts.
import { readFileSync } from "node:fs";

const read = (locale) =>
  JSON.parse(readFileSync(new URL(`../messages/${locale}.json`, import.meta.url), "utf8"));

const keysOf = (value, path = "") =>
  Object.entries(value).flatMap(([key, child]) =>
    typeof child === "object" ? keysOf(child, `${path}${key}.`) : child.trim() ? [`${path}${key}`] : [],
  );

const files = Object.fromEntries(["uz", "en", "ru"].map((locale) => [locale, new Set(keysOf(read(locale)))]));
const all = new Set(Object.values(files).flatMap((keys) => [...keys]));
let missing = 0;

for (const key of all) {
  for (const [locale, keys] of Object.entries(files)) {
    if (!keys.has(key)) {
      console.error(`${locale}.json has no text for ${key}`);
      missing += 1;
    }
  }
}

if (missing) process.exit(1);
console.log(`All ${all.size} texts exist in every language.`);
