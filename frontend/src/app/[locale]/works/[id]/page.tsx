import { pageTitle } from "@/components/account/AccountPage";
import { EditionManager } from "@/components/works/EditionManager";

export const generateMetadata = () => pageTitle("Works");

export default async function Page({ params }: PageProps<"/[locale]/works/[id]">) {
  return <EditionManager id={(await params).id} />;
}
