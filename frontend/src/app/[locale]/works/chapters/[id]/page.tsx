import { pageTitle } from "@/components/account/AccountPage";
import { ChapterEditor } from "@/components/works/ChapterEditor";

export const generateMetadata = () => pageTitle("Works");

export default async function Page({ params }: PageProps<"/[locale]/works/chapters/[id]">) {
  return <ChapterEditor id={(await params).id} />;
}
