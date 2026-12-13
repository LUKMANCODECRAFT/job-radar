import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";
import type { JobFilters, JobPage } from "./types";

// After the person starts a scan, poll quickly for a few seconds so the
// "scanning" state appears without waiting for the next slow poll.
let fastPollUntil = 0;
export const pollFastFor = (ms: number) => {
  fastPollUntil = Date.now() + ms;
};

export const useStats = () =>
  useQuery({
    queryKey: ["stats"],
    queryFn: api.stats,
    refetchInterval: (q) => (q.state.data?.running || Date.now() < fastPollUntil ? 2000 : 30_000),
  });

export const useSettings = () => useQuery({ queryKey: ["settings"], queryFn: api.settings, staleTime: 5 * 60_000 });

export const useKeywords = () => useQuery({ queryKey: ["keywords"], queryFn: api.keywords });

export const useRuns = () => useQuery({ queryKey: ["runs"], queryFn: () => api.runs(6) });

export const useJobs = (filters: JobFilters) =>
  useQuery({
    queryKey: ["jobs", filters],
    queryFn: () => api.jobs(filters),
    placeholderData: keepPreviousData,
  });

export function useScan() {
  return useMutation({
    mutationFn: api.scan,
    onSuccess: () => pollFastFor(10_000),
  });
}

export function useSaveJob() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, saved }: { id: number; saved: boolean }) => api.saveJob(id, saved),
    // Flip the bookmark immediately; roll back by refetching if the request fails.
    onMutate: ({ id, saved }) => {
      qc.setQueriesData<JobPage>({ queryKey: ["jobs"] }, (page) =>
        page ? { ...page, items: page.items.map((j) => (j.id === id ? { ...j, saved } : j)) } : page,
      );
    },
    onError: () => qc.invalidateQueries({ queryKey: ["jobs"] }),
    onSettled: () => qc.invalidateQueries({ queryKey: ["stats"] }),
  });
}

export function useKeywordMutations() {
  const qc = useQueryClient();
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["keywords"] });
    qc.invalidateQueries({ queryKey: ["stats"] });
  };
  return {
    add: useMutation({ mutationFn: api.addKeyword, onSuccess: refresh }),
    toggle: useMutation({
      mutationFn: ({ id, active }: { id: number; active: boolean }) => api.toggleKeyword(id, active),
      onSuccess: refresh,
    }),
    remove: useMutation({ mutationFn: api.deleteKeyword, onSuccess: refresh }),
  };
}

export const useTestAlert = () => useMutation({ mutationFn: api.testAlert });
