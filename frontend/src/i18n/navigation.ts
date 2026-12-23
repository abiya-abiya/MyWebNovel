import { createNavigation } from "next-intl/navigation";
import { routing } from "./routing";

// Use these instead of next/link and next/navigation: they keep the reader's site language.
export const { Link, redirect, usePathname, useRouter } = createNavigation(routing);
