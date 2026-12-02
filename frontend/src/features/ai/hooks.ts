import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  fetchAIJob,
  fetchSheetQuota,
  startSheetGeneration,
  type AIJob,
} from "./api";

const JOB_POLL_INTERVAL_MS = 2000;

export const aiKeys = {
  all: ["ai"] as const,
  quota: () => [...aiKeys.all, "quota"] as const,
  job: (jobId: string) => [...aiKeys.all, "job", jobId] as const,
};

export function isFinished(job: AIJob | undefined): boolean {
  return job?.status === "succeeded" || job?.status === "failed";
}

export function useSheetQuota(enabled: boolean) {
  return useQuery({
    queryKey: aiKeys.quota(),
    queryFn: ({ signal }) => fetchSheetQuota(signal),
    enabled,
  });
}

export function useStartSheetGeneration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: startSheetGeneration,
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: aiKeys.quota() }),
  });
}

export function useAIJob(jobId: string | null) {
  return useQuery({
    queryKey: aiKeys.job(jobId ?? ""),
    queryFn: ({ signal }) => fetchAIJob(jobId ?? "", signal),
    enabled: jobId !== null,
    // Asks again every 2 s while the job runs, then stops.
    refetchInterval: (query) =>
      isFinished(query.state.data) ? false : JOB_POLL_INTERVAL_MS,
  });
}
