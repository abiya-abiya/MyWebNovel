import { AccountPage, pageTitle } from "@/components/account/AccountPage";
import { Library } from "@/components/community/Library";

export const generateMetadata = () => pageTitle("Library");

export default function Page() {
  return (
    <AccountPage name="Library">
      <Library />
    </AccountPage>
  );
}
