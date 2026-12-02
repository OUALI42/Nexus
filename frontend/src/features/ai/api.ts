import { z } from "zod";

import { api } from "@/shared/api";

const aiJobSchema = z
  .object({
    id: z.string(),
    kind: z.string(),
    status: z.string(),
    error: z.string(),
    sheet_id: z.number().nullable(),
    created_at: z.string(),
    finished_at: z.string().nullable(),
  })
  .transform((job) => ({
    id: job.id,
    kind: job.kind,
    status: job.status,
    error: job.error,
    sheetId: job.sheet_id,
    createdAt: job.created_at,
    finishedAt: job.finished_at,
  }));

export type AIJob = z.output<typeof aiJobSchema>;

const quotaSchema = z
  .object({
    limit: z.number(),
    used: z.number(),
    remaining: z.number(),
    external_processing: z.boolean(),
  })
  .transform((quota) => ({
    limit: quota.limit,
    used: quota.used,
    remaining: quota.remaining,
    externalProcessing: quota.external_processing,
  }));

export type SheetQuota = z.output<typeof quotaSchema>;

export function startSheetGeneration(courseId: number): Promise<AIJob> {
  return api.post(
    `/courses/${courseId}/sheet-generations/`,
    undefined,
    aiJobSchema,
  );
}

export function fetchAIJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<AIJob> {
  return api.get(`/ai/jobs/${jobId}/`, aiJobSchema, signal);
}

export function fetchSheetQuota(signal?: AbortSignal): Promise<SheetQuota> {
  return api.get("/ai/quota/", quotaSchema, signal);
}
