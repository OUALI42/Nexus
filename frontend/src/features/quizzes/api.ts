import { z } from "zod";

import { api } from "@/shared/api";

const quizSummarySchema = z
  .object({
    id: z.number(),
    title: z.string(),
    question_count: z.number(),
    in_progress: z.boolean(),
    last_attempt: z
      .object({ id: z.number(), score: z.number(), max_score: z.number() })
      .nullable(),
    created_at: z.string(),
  })
  .transform((quiz) => ({
    id: quiz.id,
    title: quiz.title,
    questionCount: quiz.question_count,
    inProgress: quiz.in_progress,
    lastAttempt: quiz.last_attempt && {
      id: quiz.last_attempt.id,
      score: quiz.last_attempt.score,
      maxScore: quiz.last_attempt.max_score,
    },
    createdAt: quiz.created_at,
  }));

export type QuizSummary = z.output<typeof quizSummarySchema>;

export function fetchLockerQuizzes(
  lockerId: number,
  signal?: AbortSignal,
): Promise<QuizSummary[]> {
  return api.get(
    `/lockers/${lockerId}/quizzes/`,
    z.array(quizSummarySchema),
    signal,
  );
}
