import { useQuery } from "@tanstack/react-query";

import { fetchLockerQuizzes } from "./api";

export const quizKeys = {
  all: ["quizzes"] as const,
  locker: (lockerId: number) => [...quizKeys.all, "locker", lockerId] as const,
};

export function useLockerQuizzes(lockerId: number) {
  return useQuery({
    queryKey: quizKeys.locker(lockerId),
    queryFn: ({ signal }) => fetchLockerQuizzes(lockerId, signal),
  });
}
