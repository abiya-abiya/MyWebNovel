import { useEffect, useState } from "react";
import { useRouter } from "@/i18n/navigation";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";

/** Loads something that only its owner may see. Guests go to the login page. */
export function useMine<T>(path: string) {
  const { user } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");

  useEffect(() => {
    if (user === null) router.replace("/login");
  }, [user, router]);

  // Only the ID: other changes of the user must not load everything again.
  const userId = user?.id;
  useEffect(() => {
    if (!userId) return;
    let current = true;
    void api<T>("GET", path).then((result) => {
      if (!current) return;
      if (result.ok) setData(result.data);
      else setError(result.error.code);
    });
    return () => {
      current = false;
    };
  }, [userId, path]);

  return { data, setData, error };
}
