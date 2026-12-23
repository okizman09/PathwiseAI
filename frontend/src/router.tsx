import { QueryClient } from "@tanstack/react-query";
import { createRouter } from "@tanstack/react-router";
import { routeTree } from "./routeTree.gen";

export const getRouter = () => {
  // The API client owns retry/wait policy for cold starts (K3): GETs retry
  // within a ~90s budget there, so React Query must not multiply attempts.
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: 0 } },
  });

  const router = createRouter({
    routeTree,
    context: { queryClient },
    scrollRestoration: true,
    defaultPreloadStaleTime: 0,
  });

  return router;
};
