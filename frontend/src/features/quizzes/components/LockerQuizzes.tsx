import { ListChecks } from "lucide-react";
import { Link } from "react-router";

import type { Course } from "@/features/lockers/api";
import { Button } from "@/shared/ui/Button";

import {
  questionCountLabel,
  quizActionLabel,
  quizStatusLabel,
} from "../format";
import { useLockerQuizzes } from "../hooks";
import { quizPaths } from "../paths";
import { GenerateQuizButton } from "./GenerateQuizButton";

const ACTION =
  "inline-flex min-h-tap items-center rounded-control px-4 font-semibold";

type Props = { lockerId: number; courses: Course[] };

export function LockerQuizzes({ lockerId, courses }: Props) {
  const quizzes = useLockerQuizzes(lockerId);
  const readyCourses = courses.filter(
    (course) => course.analysisStatus === "ready",
  );

  return (
    <section aria-labelledby="quizzes-title" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="quizzes-title" className="text-lg font-bold">
          QCM
        </h2>
        {readyCourses.length > 0 && (
          <GenerateQuizButton lockerId={lockerId} courses={readyCourses} />
        )}
      </div>

      {readyCourses.length === 0 && (
        <p>
          Pour générer un QCM, il faut au moins un cours analysé dans ce casier.
        </p>
      )}

      {quizzes.isPending && <p role="status">Chargement des QCM…</p>}

      {quizzes.isError && (
        <div role="alert" className="flex flex-col items-start gap-3">
          <p>Impossible de charger les QCM.</p>
          <Button
            onClick={() => {
              void quizzes.refetch();
            }}
          >
            Réessayer
          </Button>
        </div>
      )}

      {quizzes.data?.length === 0 && (
        <p>Aucun QCM dans ce casier pour l'instant.</p>
      )}

      {quizzes.data && quizzes.data.length > 0 && (
        <ul className="flex flex-col gap-3">
          {quizzes.data.map((quiz) => (
            <li
              key={quiz.id}
              className="flex flex-col gap-3 rounded-card border border-line bg-surface p-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex min-w-0 items-center gap-3">
                <ListChecks aria-hidden="true" className="size-6 shrink-0" />
                <div className="flex min-w-0 flex-col">
                  <span className="font-bold break-words">{quiz.title}</span>
                  <span>
                    {questionCountLabel(quiz.questionCount)} ·{" "}
                    {quizStatusLabel(quiz)}
                  </span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link to={quizPaths.play(quiz.id)} className={ACTION}>
                  {quizActionLabel(quiz)}{" "}
                  <span className="sr-only">{quiz.title}</span>
                </Link>
                {quiz.lastAttempt && (
                  <Link
                    to={quizPaths.result(quiz.lastAttempt.id)}
                    className={ACTION}
                  >
                    Voir la correction{" "}
                    <span className="sr-only">de {quiz.title}</span>
                  </Link>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
