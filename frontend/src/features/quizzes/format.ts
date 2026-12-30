import type { QuizSummary } from "./api";

// Used only until the quota (which carries the server's limits) is loaded;
// the "Générer le QCM" button stays disabled in the meantime anyway.
export const FALLBACK_LIMITS = {
  minQuestions: 3,
  maxQuestions: 10,
  maxCourses: 5,
};
export const DEFAULT_QUESTION_COUNT = 5;

export function questionCountOptions(min: number, max: number): number[] {
  return Array.from({ length: max - min + 1 }, (_, index) => min + index);
}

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
