import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  createLocker,
  fetchLocker,
  fetchLockerChoices,
  fetchLockers,
  fetchCourses,
  uploadCourse,
} from "./api";

export const lockerKeys = {
  all: ["lockers"] as const,
  list: () => [...lockerKeys.all, "list"] as const,
  detail: (id: number) => [...lockerKeys.all, "detail", id] as const,
  choices: () => [...lockerKeys.all, "choices"] as const,
  courses: (lockerId: number) =>
    [...lockerKeys.all, "courses", lockerId] as const,
};

export function useLockers() {
  return useQuery({
    queryKey: lockerKeys.list(),
    queryFn: ({ signal }) => fetchLockers(signal),
  });
}

export function useLocker(id: number) {
  return useQuery({
    queryKey: lockerKeys.detail(id),
    queryFn: ({ signal }) => fetchLocker(id, signal),
  });
}

export function useLockerChoices() {
  return useQuery({
    queryKey: lockerKeys.choices(),
    queryFn: ({ signal }) => fetchLockerChoices(signal),
    // The palette and icon list only change with a deployment.
    staleTime: Infinity,
  });
}

export function useCreateLocker() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: createLocker,
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: lockerKeys.all }),
  });
}

const COURSE_POLL_INTERVAL_MS = 3000;
const ANALYSING = new Set(["pending", "processing"]);

export function useCourses(lockerId: number) {
  return useQuery({
    queryKey: lockerKeys.courses(lockerId),
    queryFn: ({ signal }) => fetchCourses(lockerId, signal),
    // Refreshes while a course is being analysed, then stops on its own.
    refetchInterval: (query) =>
      query.state.data?.some((course) => ANALYSING.has(course.analysisStatus))
        ? COURSE_POLL_INTERVAL_MS
        : false,
  });
}

export function useUploadCourse(lockerId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadCourse(lockerId, file),
    // Refreshes the course list and every course count.
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: lockerKeys.all }),
  });
}
