"use client";

import { useTranslations } from "next-intl";
import { Link, useRouter } from "@/i18n/navigation";
import { api, type LoginAnswer } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { Field, Form } from "./Form";
import styles from "./account.module.css";

export function LoginForm() {
  const t = useTranslations("Login");
  const f = useTranslations("Form");
  const router = useRouter();
  const { accept } = useAuth();

  return (
    <>
      <Form<LoginAnswer>
        submitLabel={t("submit")}
        send={(values) => api("POST", "auth/login", values)}
        onDone={(answer) => {
          accept(answer);
          router.push("/");
        }}
      >
        {(errors) => (
          <>
            <Field name="email" type="email" label={f("email")} autoComplete="username" errors={errors} />
            <Field
              name="password"
              type="password"
              label={f("password")}
              autoComplete="current-password"
              errors={errors}
            />
          </>
        )}
      </Form>
      <p className={styles.links}>
        <Link href="/forgot-password">{t("forgot")}</Link>
        <Link href="/register">{t("register")}</Link>
      </p>
    </>
  );
}
