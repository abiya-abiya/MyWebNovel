import { AccountPage, pageTitle } from "@/components/account/AccountPage";
import { NewNovel, NewTranslation } from "@/components/works/NewWorkForm";
import { getGenres, getLanguages } from "@/lib/api";

export const generateMetadata = () => pageTitle("NewWork");

export default async function Page({ searchParams }: PageProps<"/[locale]/works/new">) {
  const [{ novel }, languages, genres] = await Promise.all([searchParams, getLanguages(), getGenres()]);
  return (
    <AccountPage name="NewWork">
      {typeof novel === "string" ? (
        <NewTranslation slug={novel} languages={languages} genres={genres} />
      ) : (
        <NewNovel languages={languages} genres={genres} />
      )}
    </AccountPage>
  );
}
