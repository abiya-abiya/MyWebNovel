import { Link } from "@/i18n/navigation";
import type { Person } from "@/lib/api";

/** Names with a comma between them. Each name opens the person's page. */
export function People({ people }: { people: Person[] }) {
  return people.map((person, index) => (
    <span key={person.slug}>
      {index > 0 && ", "}
      <Link href={`/profiles/${person.slug}`}>{person.display_name}</Link>
    </span>
  ));
}
