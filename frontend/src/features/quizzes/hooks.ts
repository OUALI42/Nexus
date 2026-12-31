import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  fetchLockerQuizzes,
  fetchQuiz,
  saveAnswer,
  startAttempt,
  submitAttempt,
  type AttemptState,
  fetchAttempt,
} from "./api";

export const quizKeys = {
  all: ["quizzes"] as const,
  locker: (lockerId: number) => [...quizKeys.all, "locker", lockerId] as const,
  detail: (quizId: number) => [...quizKeys.all, "detail", quizId] as const,
  attempt: (quizId: number) => [...quizKeys.all, "attempt", quizId] as const,
  result: (attemptId: number) =>
    [...quizKeys.all, "result", attemptId] as const,
};

export function useLockerQuizzes(lockerId: number) {
  return useQuery({
    queryKey: quizKeys.locker(lockerId),
    queryFn: ({ signal }) => fetchLockerQuizzes(lockerId, signal),
  });
}

export function useQuiz(quizId: number) {
  return useQuery({
    queryKey: quizKeys.detail(quizId),
    queryFn: ({ signal }) => fetchQuiz(quizId, signal),
  });
}

/** Starts the attempt, or resumes the one in progress. A POST in a query is
 * fine here: the API returns the same open attempt however often it is called. */
export function useAttempt(quizId: number) {
  return useQuery({
    queryKey: quizKeys.attempt(quizId),
    queryFn: () => startAttempt(quizId),
    staleTime: Infinity,
    // Forgotten when the page is left: coming back asks the server where we were.
    gcTime: 0,
    refetchOnWindowFocus: false,
    retry: false,
  });
}

type AnswerVariables = { questionId: number; choiceId: number };

export function useSaveAnswer(quizId: number, attemptId: number) {
  const queryClient = useQueryClient();
  const key = quizKeys.attempt(quizId);
  return useMutation({
    mutationFn: ({ questionId, choiceId }: AnswerVariables) =>
      saveAnswer(attemptId, questionId, choiceId),
    // The radio button is checked at once, without waiting for the server…
    onMutate: async ({ questionId, choiceId }) => {
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<AttemptState>(key);
      if (previous) {
        queryClient.setQueryData<AttemptState>(key, {
          ...previous,
          answers: { ...previous.answers, [String(questionId)]: choiceId },
        });
      }
      return { previous };
    },
    // …and unchecked again if it could not be saved.
    onError: (_error, _variables, context) => {
      if (context?.previous) queryClient.setQueryData(key, context.previous);
    },
    onSuccess: (state) => {
      queryClient.setQueryData(key, state);
    },
  });
}

export function useSubmitAttempt() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: submitAttempt,
    // Lists show the new score.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: quizKeys.all }),
  });
}

export function useAttemptResult(attemptId: number) {
  return useQuery({
    queryKey: quizKeys.result(attemptId),
    queryFn: ({ signal }) => fetchAttempt(attemptId, signal),
  });
}
