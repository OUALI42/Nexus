import { FAILED_JOB, QUEUED_JOB, READY_COURSE, SUCCEEDED_JOB } from "./ai";

export const NEW_QUIZ = {
  id: 4,
  title: "QCM Suites",
  question_count: 5,
  in_progress: false,
  last_attempt: null,
  created_at: "2026-12-29T10:00:00Z",
};

export const QUIZ_IN_PROGRESS = {
  ...NEW_QUIZ,
  id: 5,
  title: "QCM Séries",
  in_progress: true,
};

export const FINISHED_QUIZ = {
  ...NEW_QUIZ,
  id: 6,
  title: "QCM Limites",
  question_count: 10,
  last_attempt: { id: 31, score: 7, max_score: 10 },
};

export const SECOND_READY_COURSE = {
  ...READY_COURSE,
  id: 8,
  title: "Séries numériques",
};

export const QUIZ_JOB_QUEUED = { ...QUEUED_JOB, kind: "quiz_generation" };

export const QUIZ_JOB_SUCCEEDED = {
  ...SUCCEEDED_JOB,
  kind: "quiz_generation",
  sheet_id: null,
  quiz_id: 4,
};

export const QUIZ_JOB_FAILED = {
  ...FAILED_JOB,
  kind: "quiz_generation",
  error: "L'IA n'a pas réussi à produire un QCM valide. Réessaie.",
};

function questionFixture(id: number, firstChoiceId: number) {
  return {
    id,
    position: id - 100,
    statement: `Question ${id - 100} ?`,
    choices: [0, 1, 2, 3].map((offset) => ({
      id: firstChoiceId + offset,
      label: `Proposition ${offset + 1}`,
    })),
  };
}

export const QUIZ_PLAY = {
  id: 4,
  locker_id: 1,
  title: "QCM Suites",
  questions: [
    questionFixture(101, 1000),
    questionFixture(102, 2000),
    questionFixture(103, 3000),
  ],
};

export const NEW_ATTEMPT = {
  id: 31,
  quiz_id: 4,
  question_count: 3,
  answers: {},
  started_at: "2026-12-30T10:00:00Z",
  finished_at: null,
};
