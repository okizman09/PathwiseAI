import { useState, useSyncExternalStore } from "react";
import { Loader2, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  clearFailedRequest,
  getServerStatusServerSnapshot,
  getServerStatusSnapshot,
  retryFailedRequest,
  subscribeServerStatus,
} from "@/lib/api";

function useServerStatus() {
  return useSyncExternalStore(
    subscribeServerStatus,
    getServerStatusSnapshot,
    getServerStatusServerSnapshot,
  );
}

/**
 * Non-blocking notices driven by the API client's cold-start state (K3):
 * a "waking up" banner while a request has been waiting over 4s, and a
 * retry prompt when a screen registers a retryable failure — its Retry
 * button re-runs that screen's own submit handler with the same inputs.
 * Rendered fixed below the 72px sticky header so it never covers the
 * header, any sticky action bar, or page content interactions.
 */
export function WakingUpBanner() {
  const { waking, failedRequest } = useServerStatus();
  const [retrying, setRetrying] = useState(false);

  if (!waking && !failedRequest) return null;

  return (
    <div className="pointer-events-none fixed inset-x-0 top-[84px] z-30 flex flex-col items-center gap-2 px-4">
      {waking ? (
        <div
          role="status"
          aria-live="polite"
          className="pointer-events-auto flex w-full max-w-md items-center gap-2.5 rounded-xl border border-border bg-card px-4 py-3 shadow-md"
        >
          <Loader2
            className="size-4 shrink-0 animate-spin text-primary motion-reduce:animate-none"
            aria-hidden="true"
          />
          <p className="text-sm leading-snug text-foreground">
            Waking up the server. The first request after a quiet period can
            take up to a minute.
          </p>
        </div>
      ) : null}
      {failedRequest ? (
        <div
          role="alert"
          className="pointer-events-auto flex w-full max-w-md items-center gap-3 rounded-xl border border-destructive/40 bg-card px-4 py-3 shadow-md"
        >
          <p className="min-w-0 flex-1 text-sm leading-snug text-foreground">
            {failedRequest.message} Your request may not have gone through.
          </p>
          <Button
            size="sm"
            className="shrink-0"
            disabled={retrying}
            onClick={async () => {
              setRetrying(true);
              try {
                await retryFailedRequest(failedRequest.id);
              } finally {
                setRetrying(false);
              }
            }}
          >
            {retrying ? (
              <Loader2
                className="mr-1.5 size-3.5 animate-spin motion-reduce:animate-none"
                aria-hidden="true"
              />
            ) : null}
            Retry
          </Button>
          <button
            type="button"
            aria-label="Dismiss"
            onClick={() => clearFailedRequest(failedRequest.id)}
            className="shrink-0 cursor-pointer rounded-md p-1 text-muted-foreground transition-colors hover:text-foreground"
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>
      ) : null}
    </div>
  );
}
