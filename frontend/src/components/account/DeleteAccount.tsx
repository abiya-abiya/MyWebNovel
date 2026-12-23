"use client";

import { useTranslations } from "next-intl";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import styles from "./account.module.css";
import { Field, Form } from "./Form";

export function DeleteAccount() {
  const t = useTranslations("DeleteAccount");
  const f = useTranslations("Form");
  const { reload } = useAuth();

  return (
    <section className={styles.section}>
      <details>
        <summary className={styles.summary}>{t("title")}</summary>
        <p className={styles.text}>{t("text")}</p>
        <Form
          submitLabel={t("submit")}
          send={async (values) => {
            if (!window.confirm(t("sure"))) return { ok: false, status: 0, error: { code: "", fields: {} } };
            return api("DELETE", "me", {
              current_password: values.current_password,
              remove_works: values.remove_works === "yes",
            });
          }}
          // The account is gone, so this makes the visitor a guest.
          onDone={() => void reload()}
        >
          {(errors) => (
            <>
              <Field
                name="remove_works"
                label={t("works")}
                options={[
                  { value: "no", label: t("keepWorks") },
                  { value: "yes", label: t("removeWorks") },
                ]}
                errors={errors}
              />
              <Field
                name="current_password"
                type="password"
                label={f("currentPassword")}
                autoComplete="current-password"
                errors={errors}
              />
            </>
          )}
        </Form>
      </details>
    </section>
  );
}
