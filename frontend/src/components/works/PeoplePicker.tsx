"use client";

import { useTranslations } from "next-intl";
import { useEffect, useId, useState } from "react";
import type { Person } from "@/lib/api";
import { api } from "@/lib/api-client";
import { useErrorText } from "../account/Form";
import formStyles from "../account/Form.module.css";
import { useAuth } from "../AuthProvider";
import styles from "./works.module.css";

type Props = {
  /** The name in the API, for the error texts. */
  field: string;
  label: string;
  hint?: string;
  errorCode: string;
  people: Person[];
  onChange: (people: Person[]) => void;
};

/** Find people by name, or add a person who has no account. */
export function PeoplePicker({ label, hint, errorCode, field, people, onChange }: Props) {
  const t = useTranslations("People");
  const errorText = useErrorText();
  const id = useId();
  const me = useAuth().user?.profile;
  const [search, setSearch] = useState("");
  const [found, setFound] = useState<Person[] | null>(null);
  const [problem, setProblem] = useState("");

  const query = search.trim();
  useEffect(() => {
    setFound(null);
    if (query.length < 2) return;
    let current = true;
    const timer = setTimeout(async () => {
      const result = await api<{ results: Person[] }>("GET", `profiles?search=${encodeURIComponent(query)}`);
      if (current) setFound(result.ok ? result.data.results : []);
    }, 300);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [query]);

  const chosen = new Set(people.map((person) => person.slug));

  function add({ slug, display_name }: Person) {
    if (!chosen.has(slug)) onChange([...people, { slug, display_name }]);
    setSearch("");
    setProblem("");
  }

  async function addNew() {
    const result = await api<Person>("POST", "profiles", { display_name: query });
    if (result.ok) add(result.data);
    else setProblem(result.error.fields.display_name?.[0] ?? result.error.code);
  }

  const code = problem || errorCode;
  const note = code ? errorText(code, field) : hint;
  return (
    <div className={formStyles.field}>
      <label htmlFor={id}>{label}</label>
      {people.length > 0 && (
        <ul className={styles.chips}>
          {people.map((person) => (
            <li key={person.slug}>
              {person.display_name}
              <button
                type="button"
                aria-label={t("remove", { name: person.display_name })}
                onClick={() => onChange(people.filter(({ slug }) => slug !== person.slug))}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className={formStyles.inputRow}>
        <input
          id={id}
          type="search"
          autoComplete="off"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          // "Enter" here must not send the whole form.
          onKeyDown={(event) => event.key === "Enter" && event.preventDefault()}
          aria-invalid={code ? true : undefined}
          aria-describedby={note ? `${id}-note` : undefined}
        />
      </div>
      {found && (
        <ul className={styles.results}>
          {found
            .filter(({ slug }) => !chosen.has(slug))
            .map((person) => (
              <li key={person.slug}>
                <button type="button" onClick={() => add(person)}>
                  {person.display_name} <span className={styles.muted}>{person.slug}</span>
                </button>
              </li>
            ))}
          <li>
            <button type="button" onClick={addNew}>
              {t("addNew", { name: query })}
            </button>
          </li>
        </ul>
      )}
      {me && !chosen.has(me.slug) && !query && (
        <button type="button" className={styles.quiet} onClick={() => add(me)}>
          {t("addMe")}
        </button>
      )}
      {note && (
        <p id={`${id}-note`} role={code ? "alert" : undefined} className={code ? formStyles.error : formStyles.hint}>
          {note}
        </p>
      )}
    </div>
  );
}
