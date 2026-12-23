import { NextRequest } from "next/server";
import createMiddleware from "next-intl/middleware";
import { routing } from "./i18n/routing";

const handleLanguage = createMiddleware(routing);

export default function proxy(request: NextRequest) {
  // Many people in Uzbekistan have a browser in Russian or English. We ignore the
  // browser language, so a first visit opens in Uzbek. A saved choice still wins.
  const headers = new Headers(request.headers);
  headers.delete("accept-language");
  return handleLanguage(new NextRequest(request, { headers }));
}

export const config = {
  // Every page, but not files such as /favicon.ico or Next.js internals.
  matcher: "/((?!api|_next|_vercel|.*\\..*).*)",
};
