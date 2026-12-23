"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { api, type ApiResult } from "@/lib/api-client";
import { Problem } from "../works/Problem";
import styles from "./account.module.css";
import { Field, Form } from "./Form";

const MAX_SIZE = 5 * 1024 * 1024;

const wrong = (code: string): ApiResult<never> => ({
  ok: false,
  status: 400,
  error: { code: "invalid", fields: { image: [code] } },
});

type Props = {
  /** The address in the API. */
  path: string;
  /** The picture now, or empty. */
  picture: string;
  hint: string;
  onChange: (picture: string) => void;
};

/** Upload a new picture, or remove the old one. */
export function PictureForm({ path, picture, hint, onChange }: Props) {
  const t = useTranslations("Pictures");
  const [problem, setProblem] = useState("");

  async function remove() {
    const result = await api("DELETE", path);
    setProblem(result.ok ? "" : result.error.code);
    if (result.ok) onChange("");
  }

  return (
    <>
      <Form<{ image: string }>
        submitLabel={t("upload")}
        send={async (values) => {
          const file = values.image as unknown as File;
          if (!file.size) return wrong("required");
          // Next.js cuts big requests, so the server could not answer correctly.
          if (file.size > MAX_SIZE) return wrong("file_too_big");
          const body = new FormData();
          body.set("image", file);
          return api("PUT", path, body);
        }}
        onDone={(answer) => onChange(answer.image)}
      >
        {(errors) => (
          <Field
            name="image"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            label={t("file")}
            hint={hint}
            errors={errors}
          />
        )}
      </Form>
      {picture && (
        <p>
          <button type="button" className={styles.quietButton} onClick={remove}>
            {t("remove")}
          </button>
        </p>
      )}
      <Problem code={problem} />
    </>
  );
}
