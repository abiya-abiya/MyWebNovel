import type { Face } from "@/lib/api";
import styles from "./Pictures.module.css";

// The name always stands next to the picture, so a screen reader does not need the picture.

/** A round picture. Without one, the first letter of the name. */
export function Avatar({ person, large }: { person: Face; large?: boolean }) {
  const className = large ? `${styles.avatar} ${styles.large}` : styles.avatar;
  if (person.avatar) return <img src={person.avatar} alt="" width={256} height={256} className={className} />;
  return (
    <span aria-hidden="true" className={className}>
      {[...person.display_name][0]?.toUpperCase()}
    </span>
  );
}

export function Cover({ work, large }: { work: { cover: string; title: string }; large?: boolean }) {
  const className = large ? `${styles.cover} ${styles.largeCover}` : styles.cover;
  if (work.cover) return <img src={work.cover} alt="" width={600} height={900} className={className} />;
  return (
    <span aria-hidden="true" className={className}>
      {[...work.title][0]?.toUpperCase()}
    </span>
  );
}
