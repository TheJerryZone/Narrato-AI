import { useEffect } from "react";
/** Ask before links, studio switches, Back or closing the tab drop a draft. */
export function useUnsavedGuard(dirty: boolean, message: string) {
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    function leave(e: MouseEvent) {
      if (
        e.target instanceof Element &&
        e.target.closest(
          'a[href], [aria-label="Switch studio"] [role="option"]',
        ) &&
        !e.ctrlKey &&
        !e.metaKey &&
        !confirm(message)
      ) {
        e.preventDefault();
        e.stopPropagation();
      }
    }
    const navigation = (window as Window & { navigation?: EventTarget })
      .navigation;
    let confirmed = false;
    const address = window.location.href;
    function traverse(e: Event) {
      const event = e as Event & {
        navigationType: string;
        destination: { sameDocument: boolean; url: string };
      };
      if (
        event.navigationType !== "traverse" ||
        !event.destination.sameDocument ||
        !event.cancelable ||
        event.destination.url === address
      )
        return;
      confirmed = confirm(message);
      if (!confirmed) event.preventDefault();
    }
    function fallback(e: PopStateEvent) {
      if (
        window.location.href !== address &&
        !confirmed &&
        !confirm(message)
      ) {
        e.stopImmediatePropagation();
        window.history.pushState(null, "", address);
      }
      confirmed = false;
    }
    navigation?.addEventListener("navigate", traverse);
    window.addEventListener("popstate", fallback, true);
    window.addEventListener("beforeunload", warn);
    document.addEventListener("click", leave, true);
    return () => {
      navigation?.removeEventListener("navigate", traverse);
      window.removeEventListener("popstate", fallback, true);
      window.removeEventListener("beforeunload", warn);
      document.removeEventListener("click", leave, true);
    };
  }, [dirty, message]);
}
