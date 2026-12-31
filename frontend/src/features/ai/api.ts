import { z } from "zod";

import { api } from "@/shared/api";

const aiJobSchema = z
  .object({
    id: z.string(),
    kind: z.string(),
    status: z.string(),
    error: z.string(),
    sheet_id: z.number().nullable(),
    quiz_id: z.number().nullable(),
    created_at: z.string(),
    finished_at: z.string().nullable(),
  })
  .transform((job) => ({
    id: job.id,
    kind: job.kind,
    status: job.status,
    error: job.error,
    sheetId: job.sheet_id,
    quizId: job.quiz_id,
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
    // Quizzes only.
    min_questions: z.number().optional(),
    max_questions: z.number().optional(),
    max_courses: z.number().optional(),
  })
  .transform((quota) => ({
    limit: quota.limit,
    used: quota.used,
    remaining: quota.remaining,
    externalProcessing: quota.external_processing,
    minQuestions: quota.min_questions,
    maxQuestions: quota.max_questions,
    maxCourses: quota.max_courses,
  }));

export type GenerationQuota = z.output<typeof quotaSchema>;

export type GenerationKind = "sheet" | "quiz";

export type QuizGenerationPayload = {
  courseIds: number[];
  questionCount: number;
};

export function startSheetGeneration(courseId: number): Promise<AIJob> {
  return api.post(
    `/courses/${courseId}/sheet-generations/`,
    undefined,
    aiJobSchema,
  );
}

export function startQuizGeneration(
  lockerId: number,
  payload: QuizGenerationPayload,
): Promise<AIJob> {
  return api.post(
    `/lockers/${lockerId}/quiz-generations/`,
    { course_ids: payload.courseIds, question_count: payload.questionCount },
    aiJobSchema,
  );
}

export function fetchAIJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<AIJob> {
  return api.get(`/ai/jobs/${jobId}/`, aiJobSchema, signal);
}

export function fetchGenerationQuota(
  kind: GenerationKind,
  signal?: AbortSignal,
): Promise<GenerationQuota> {
  // Without a parameter, the API answers for sheets (S9 behaviour).
  const path = kind === "sheet" ? "/ai/quota/" : `/ai/quota/?kind=${kind}`;
  return api.get(path, quotaSchema, signal);
}
