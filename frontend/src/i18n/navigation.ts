import { createNavigation } from "next-intl/navigation";
import { routing } from "./routing";

// Use this Link instead of next/link: it keeps the reader's site language.
export const { Link, usePathname } = createNavigation(routing);
