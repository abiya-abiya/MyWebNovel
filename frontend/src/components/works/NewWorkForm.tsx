"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { useRouter } from "@/i18n/navigation";
import type { Genre, Language, Novel, Person } from "@/lib/api";
import { api, type User } from "@/lib/api-client";
import { Field, Form } from "../account/Form";
import { useAuth } from "../AuthProvider";
import { PeoplePicker } from "./PeoplePicker";
import { Problem } from "./Problem";
import type { MyEdition } from "./types";
import { useMine } from "./useMine";
import styles from "./works.module.css";

type Lists = { languages: Language[]; genres: Genre[] };

/** A new novel with its first edition. */
export function NewNovel(lists: Lists) {
  useMine("me"); // Sends guests to the login page.
  const { user } = useAuth();
  return user ? <NewWorkForm {...lists} user={user} /> : null;
}

/** One more language for a novel that is here already. */
export function NewTranslation({ slug, ...lists }: Lists & { slug: string }) {
  const { data: novel, error } = useMine<Novel>(`novels/${encodeURIComponent(slug)}`);
  const { user } = useAuth();
  if (!novel || !user) return <Problem code={error} />;
  return <NewWorkForm {...lists} user={user} novel={novel} />;
}

function NewWorkForm({ languages, genres, user, novel }: Lists & { user: User; novel?: Novel }) {
  const t = useTranslations("NewWork");
  const locale = useLocale();
  const router = useRouter();
  const [authors, setAuthors] = useState<Person[]>([]);
  const [translators, setTranslators] = useState<Person[]>(novel ? [user.profile] : []);
  const [chosenGenres, setChosenGenres] = useState<string[]>([]);

  const slugs = (people: Person[]) => people.map(({ slug }) => slug);
  const options = (list: Language[]) => list.map(({ code, name }) => ({ value: code, label: name }));
  const taken = novel?.editions.map(({ language }) => language.code) ?? [];
  const free = languages.filter(({ code, is_active }) => is_active && !taken.includes(code));

  return (
    <Form<MyEdition>
      submitLabel={t("submit")}
      send={(values) => {
        const edition = { ...values, translators: slugs(translators) };
        return novel
          ? api("POST", `novels/${novel.slug}/editions`, edition)
          : api("POST", "novels", { ...edition, authors: slugs(authors), genres: chosenGenres });
      }}
      onDone={({ id }) => router.push(`/works/${id}`)}
    >
      {(errors) => (
        <>
          {novel ? (
            <p className={styles.note}>{t("translationOf", { title: novel.original_title })}</p>
          ) : (
            <>
              <h2 className={styles.formTitle}>{t("aboutNovel")}</h2>
              <Field name="original_title" label={t("originalTitle")} errors={errors} />
              <Field
                name="original_language"
                label={t("originalLanguage")}
                options={options(languages)}
                defaultValue={locale}
                errors={errors}
              />
              <PeoplePicker
                field="authors"
                label={t("authors")}
                hint={t("authorsHint")}
                errorCode={errors.authors?.[0] ?? ""}
                people={authors}
                onChange={setAuthors}
              />
              <fieldset className={styles.genres}>
                <legend>{t("genres")}</legend>
                {genres.map((genre) => (
                  <label key={genre.slug}>
                    <input
                      type="checkbox"
                      checked={chosenGenres.includes(genre.slug)}
                      onChange={({ target }) =>
                        setChosenGenres((old) =>
                          target.checked ? [...old, genre.slug] : old.filter((slug) => slug !== genre.slug),
                        )
                      }
                    />
                    {genre[`name_${locale}`]}
                  </label>
                ))}
              </fieldset>
              <h2 className={styles.formTitle}>{t("aboutEdition")}</h2>
            </>
          )}
          <Field
            name="language"
            label={t("language")}
            options={options(free)}
            defaultValue={free.some(({ code }) => code === locale) ? locale : free[0]?.code}
            errors={errors}
          />
          <Field name="title" label={t("editionTitle")} errors={errors} />
          <Field name="synopsis" label={t("synopsis")} multiline errors={errors} />
          <PeoplePicker
            field="translators"
            label={t("translators")}
            errorCode={errors.translators?.[0] ?? ""}
            people={translators}
            onChange={setTranslators}
          />
        </>
      )}
    </Form>
  );
}
