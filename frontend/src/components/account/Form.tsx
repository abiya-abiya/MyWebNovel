"use client";

import { useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useId, useState } from "react";
import type { ApiError, ApiResult } from "@/lib/api-client";
import styles from "./Form.module.css";

const noError: ApiError = { code: "", fields: {} };

/** Turns the error codes of the API into text in the site language. */
export function useErrorText() {
  const t = useTranslations("Errors");
  return (code: string, field = "") => {
    for (const key of [`${field}_${code}`, code]) {
      if (t.has(key as never)) return t(key as never) as string;
    }
    return t("unknown");
  };
}

type FormProps<T> = {
  submitLabel: string;
  send: (values: Record<string, string>) => Promise<ApiResult<T>>;
  onDone: (data: T) => void;
  /** Field names, with the same names as in the API. */
  children: (errors: ApiError["fields"]) => ReactNode;
};

export function Form<T>({ submitLabel, send, onDone, children }: FormProps<T>) {
  const errorText = useErrorText();
  const [error, setError] = useState(noError);
  const [sending, setSending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending) return;
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form)) as Record<string, string>;
    setSending(true);
    const result = await send(values);
    setSending(false);
    if (result.ok) {
      setError(noError);
      form.reset();
      onDone(result.data);
      return;
    }
    setError(result.error);
    const firstWrong = [...form.elements].find(
      (element) => "name" in element && result.error.fields[element.name as string],
    );
    (firstWrong as HTMLElement | undefined)?.focus();
  }

  const general = error.fields.non_field_errors?.[0] ?? (error.code !== "invalid" ? error.code : "");

  // method="post": if JavaScript fails, the browser never puts a password in the address bar.
  return (
    <form method="post" noValidate onSubmit={submit} className={styles.form}>
      {children(error.fields)}
      {general && (
        <p role="alert" className={styles.error}>
          {errorText(general)}
        </p>
      )}
      <button type="submit" disabled={sending} className={styles.submit}>
        {submitLabel}
      </button>
    </form>
  );
}

type FieldProps = {
  name: string;
  label: string;
  hint?: string;
  type?: "text" | "email" | "password" | "file";
  /** For a file: the types to choose from. */
  accept?: string;
  autoComplete?: string;
  defaultValue?: string;
  /** A tall field for long text. */
  multiline?: boolean;
  rows?: number;
  /** With options, the field is a list to choose from. */
  options?: { value: string; label: string }[];
  onChange?: (value: string) => void;
  errors: ApiError["fields"];
};

export function Field(props: FieldProps) {
  const { name, label, hint, type = "text", autoComplete = "off", defaultValue, multiline, options, errors } = props;
  const { accept, onChange, rows = 6 } = props;
  const id = useId();
  const t = useTranslations("Form");
  const errorText = useErrorText();
  const [visible, setVisible] = useState(false);
  const code = errors[name]?.[0];
  const note = code ? errorText(code, name) : hint;
  const shared = {
    id,
    name,
    defaultValue,
    "aria-invalid": code ? true : undefined,
    "aria-describedby": note ? `${id}-note` : undefined,
  };

  return (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      <div className={styles.inputRow}>
        {options ? (
          <select {...shared} onChange={(event) => onChange?.(event.target.value)}>
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        ) : multiline ? (
          <textarea {...shared} rows={rows} />
        ) : (
          <input
            {...shared}
            type={visible ? "text" : type}
            accept={accept}
            autoComplete={autoComplete}
            autoCapitalize={autoComplete === "off" ? undefined : "none"}
            spellCheck={autoComplete === "off" ? undefined : false}
          />
        )}
        {type === "password" && (
          <button type="button" aria-pressed={visible} onClick={() => setVisible(!visible)}>
            {visible ? t("hide") : t("show")}
          </button>
        )}
      </div>
      {note && (
        <p id={`${id}-note`} className={code ? styles.error : styles.hint}>
          {note}
        </p>
      )}
    </div>
  );
}
