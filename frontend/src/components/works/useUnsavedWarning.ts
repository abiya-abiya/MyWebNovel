import { useEffect } from "react";

/** Asks before the person leaves a page with unsaved text. */
export function useUnsavedWarning(unsaved: boolean, question: string) {
  useEffect(() => {
    if (!unsaved) return;
    // Closing the tab, reloading, or opening another website.
    const onUnload = (event: BeforeUnloadEvent) => event.preventDefault();
    // Links inside the site do not reload the page, so the browser itself asks nothing.
    const onClick = (event: MouseEvent) => {
      const link = event.target instanceof Element && event.target.closest("a[href]");
      const newTab = event.ctrlKey || event.metaKey || event.shiftKey;
      if (link && !newTab && !window.confirm(question)) {
        event.preventDefault();
        event.stopPropagation();
      }
    };
    // The "back" button. Older browsers do not have this event and leave without a question.
    const navigation = "navigation" in window ? (window.navigation as EventTarget) : null;
    const onNavigate = (event: Event) => {
      const isBack = (event as Event & { navigationType: string }).navigationType === "traverse";
      if (isBack && event.cancelable && !window.confirm(question)) event.preventDefault();
    };
    window.addEventListener("beforeunload", onUnload);
    document.addEventListener("click", onClick, true);
    navigation?.addEventListener("navigate", onNavigate);
    return () => {
      window.removeEventListener("beforeunload", onUnload);
      document.removeEventListener("click", onClick, true);
      navigation?.removeEventListener("navigate", onNavigate);
    };
  }, [unsaved, question]);
}
