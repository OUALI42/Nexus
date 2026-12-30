import type { QuizSummary } from "./api";

// Same limits as the API (QUIZ_MAX_COURSES, QUIZ_MIN/MAX_QUESTIONS),
// which checks them anyway.
export const QUIZ_MAX_COURSES = 5;
export const QUESTION_COUNTS = [3, 4, 5, 6, 7, 8, 9, 10];
export const DEFAULT_QUESTION_COUNT = 5;

const number = new Intl.NumberFormat("fr-FR");

export function questionCountLabel(count: number): string {
  return count === 1 ? "1 question" : `${count} questions`;
}

export function scoreLabel(score: number, maxScore: number): string {
  const percentage = maxScore ? Math.round((score * 100) / maxScore) : 0;
  return `${number.format(score)} sur ${maxScore} (${percentage} % de bonnes réponses)`;
}

export function quizStatusLabel(quiz: QuizSummary): string {
  if (quiz.inProgress) return "En cours";
  if (quiz.lastAttempt) {
    return `Dernier score : ${scoreLabel(quiz.lastAttempt.score, quiz.lastAttempt.maxScore)}`;
  }
  return "Pas encore fait";
}

export function quizActionLabel(quiz: QuizSummary): string {
  if (quiz.inProgress) return "Reprendre";
  return quiz.lastAttempt ? "Refaire" : "Commencer";
}
