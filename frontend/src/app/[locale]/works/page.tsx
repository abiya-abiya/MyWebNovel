import { AccountPage, pageTitle } from "@/components/account/AccountPage";
import { MyWorks } from "@/components/works/MyWorks";

export const generateMetadata = () => pageTitle("Works");

export default function Page() {
  return (
    <AccountPage name="Works">
      <MyWorks />
    </AccountPage>
  );
}
