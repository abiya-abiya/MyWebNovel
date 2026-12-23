import { notFound } from "next/navigation";
import { AccountPage, pageTitle } from "@/components/account/AccountPage";
import { ReportForm } from "@/components/community/ReportForm";

export const generateMetadata = async () => ({ ...(await pageTitle("Report")), robots: { index: false } });

/** The address names one thing to report, for example /report?chapter=12. */
export default async function Page({ searchParams }: PageProps<"/[locale]/report">) {
  const query = await searchParams;
  const target = ["edition", "chapter", "comment", "profile"].find((name) => typeof query[name] === "string");
  if (!target) notFound();
  return (
    <AccountPage name="Report">
      <ReportForm target={target} id={query[target] as string} />
    </AccountPage>
  );
}
