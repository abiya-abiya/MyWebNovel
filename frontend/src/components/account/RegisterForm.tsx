"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link, useRouter } from "@/i18n/navigation";
import { api, type LoginAnswer } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { Field, Form } from "./Form";
import styles from "./account.module.css";

export function RegisterForm() {
  const t = useTranslations("Register");
  const f = useTranslations("Form");
  const locale = useLocale();
  const router = useRouter();
  const { accept } = useAuth();

  return (
    <>
      <Form<LoginAnswer>
        submitLabel={t("submit")}
        send={(values) => api("POST", "auth/register", { ...values, site_language: locale })}
        onDone={(answer) => {
          accept(answer);
          router.push("/account");
        }}
      >
        {(errors) => (
          <>
            <Field name="email" type="email" label={f("email")} autoComplete="email" errors={errors} />
            <Field
              name="username"
              label={f("username")}
              hint={f("usernameHint")}
              autoComplete="username"
              errors={errors}
            />
            <Field
              name="password"
              type="password"
              label={f("password")}
              hint={f("passwordHint")}
              autoComplete="new-password"
              errors={errors}
            />
          </>
        )}
      </Form>
      <p className={styles.links}>
        <Link href="/login">{t("login")}</Link>
      </p>
    </>
  );
}
