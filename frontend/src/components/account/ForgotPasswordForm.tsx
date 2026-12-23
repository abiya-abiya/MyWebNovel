"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { api } from "@/lib/api-client";
import { Field, Form } from "./Form";
import styles from "./account.module.css";

export function ForgotPasswordForm() {
  const t = useTranslations("ForgotPassword");
  const f = useTranslations("Form");
  const [sent, setSent] = useState(false);

  if (sent) {
    return (
      <p role="status" className={styles.good}>
        {t("sent")}
      </p>
    );
  }
  return (
    <>
      <p className={styles.text}>{t("text")}</p>
      <Form
        submitLabel={t("submit")}
        send={(values) => api("POST", "auth/password/forgot", values)}
        onDone={() => setSent(true)}
      >
        {(errors) => <Field name="email" type="email" label={f("email")} autoComplete="email" errors={errors} />}
      </Form>
    </>
  );
}
