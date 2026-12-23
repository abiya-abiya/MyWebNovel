"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import type { Profile } from "@/lib/api";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";
import { Avatar } from "../Pictures";
import { Problem } from "../works/Problem";
import { useMine } from "../works/useMine";
import styles from "./account.module.css";
import { Field, Form } from "./Form";
import { PictureForm } from "./PictureForm";

export function ProfileSettings({ slug }: { slug: string }) {
  const t = useTranslations("ProfileSettings");
  const { reload } = useAuth();
  const { data: profile, setData: setProfile, error } = useMine<Profile>(`profiles/${slug}`);
  const [saved, setSaved] = useState(false);

  if (!profile) return <Problem code={error} />;

  function change(next: Profile) {
    setProfile(next);
    void reload(); // The menu shows the name and the picture too.
  }

  return (
    <section className={styles.section}>
      <h2>{t("title")}</h2>
      <Avatar person={profile} large />
      <PictureForm
        path="me/profile/avatar"
        picture={profile.avatar}
        hint={t("pictureHint")}
        onChange={(avatar) => change({ ...profile, avatar })}
      />
      <Form<Profile>
        submitLabel={t("save")}
        send={(values) => {
          setSaved(false);
          return api("PATCH", "me/profile", values);
        }}
        onDone={(answer) => {
          change(answer);
          setSaved(true);
        }}
      >
        {(errors) => (
          <>
            <Field name="display_name" label={t("name")} defaultValue={profile.display_name} errors={errors} />
            <Field name="bio" label={t("bio")} defaultValue={profile.bio} multiline rows={4} errors={errors} />
          </>
        )}
      </Form>
      {saved && (
        <p role="status" className={styles.good}>
          {t("saved")}
        </p>
      )}
    </section>
  );
}
