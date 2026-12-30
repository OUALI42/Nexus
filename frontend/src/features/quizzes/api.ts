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

const quizPlaySchema = z
  .object({
    id: z.number(),
    locker_id: z.number(),
    title: z.string(),
    questions: z.array(
      z.object({
        id: z.number(),
        position: z.number(),
        statement: z.string(),
        choices: z.array(z.object({ id: z.number(), label: z.string() })),
      }),
    ),
  })
  .transform(({ locker_id, ...quiz }) => ({ ...quiz, lockerId: locker_id }));

export type QuizPlay = z.output<typeof quizPlaySchema>;
export type PlayQuestion = QuizPlay["questions"][number];

const attemptStateSchema = z
  .object({
    id: z.number(),
    quiz_id: z.number(),
    question_count: z.number(),
    // {question id: chosen choice id}
    answers: z.record(z.string(), z.number()),
    started_at: z.string(),
    finished_at: z.string().nullable(),
  })
  .transform((attempt) => ({
    id: attempt.id,
    quizId: attempt.quiz_id,
    questionCount: attempt.question_count,
    answers: attempt.answers,
    startedAt: attempt.started_at,
    finishedAt: attempt.finished_at,
  }));

export type AttemptState = z.output<typeof attemptStateSchema>;

// The full results arrive at step 7: only the id is needed to get there.
const submittedSchema = z.object({ id: z.number() });

export function fetchQuiz(
  quizId: number,
  signal?: AbortSignal,
): Promise<QuizPlay> {
  return api.get(`/quizzes/${quizId}/`, quizPlaySchema, signal);
}

export function startAttempt(quizId: number): Promise<AttemptState> {
  return api.post(
    `/quizzes/${quizId}/attempts/`,
    undefined,
    attemptStateSchema,
  );
}

export function saveAnswer(
  attemptId: number,
  questionId: number,
  choiceId: number,
): Promise<AttemptState> {
  return api.put(
    `/attempts/${attemptId}/answers/${questionId}/`,
    { choice_id: choiceId },
    attemptStateSchema,
  );
}

export function submitAttempt(attemptId: number): Promise<{ id: number }> {
  return api.post(`/attempts/${attemptId}/submit/`, undefined, submittedSchema);
}
