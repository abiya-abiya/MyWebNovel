import { notFound } from "next/navigation";

// Sends unknown addresses to our translated "not found" page.
export default function UnknownPage() {
  notFound();
}
