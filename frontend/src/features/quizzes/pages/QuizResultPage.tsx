import { ArrowLeft, CircleCheck, CircleMinus, CircleX } from "lucide-react";
import { Link, useParams } from "react-router";

import { isApiError } from "@/shared/api";
import { Button } from "@/shared/ui/Button";

import type { AttemptResult, ResultQuestion } from "../api";
import { scoreLabel } from "../format";
import { useAttemptResult } from "../hooks";
import { quizPaths } from "../paths";

const LINK = "inline-flex min-h-tap items-center gap-2 self-start";
const ACTION =
  "inline-flex min-h-tap items-center rounded-control px-4 font-semibold";

export function QuizResultPage() {
  const { attemptId } = useParams();
  const id = Number(attemptId);
  if (!Number.isInteger(id) || id <= 0) return <ResultNotFound />;
  return <ResultLoader attemptId={id} />;
}

function ResultNotFound() {
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">Correction introuvable</h1>
      <p>Cette correction n'existe pas ou n'est plus disponible.</p>
      <Link to="/casiers" className={LINK}>
        <ArrowLeft aria-hidden="true" className="size-5" />
        Retour à mes casiers
      </Link>
    </div>
  );
}

function ResultLoader({ attemptId }: { attemptId: number }) {
  const attempt = useAttemptResult(attemptId);

  if (isApiError(attempt.error) && attempt.error.status === 404) {
    return <ResultNotFound />;
  }
  if (attempt.isError) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-2xl font-bold">Correction du QCM</h1>
        <div role="alert" className="flex flex-col items-start gap-3">
          <p>Impossible de charger la correction.</p>
          <Button
            onClick={() => {
              void attempt.refetch();
            }}
          >
            Réessayer
          </Button>
        </div>
      </div>
    );
  }
  if (!attempt.data) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-2xl font-bold">Correction du QCM</h1>
        <p role="status">Chargement de la correction…</p>
      </div>
    );
  }

  // Not finished yet: the API sends no correction, and neither do we.
  if (!("questions" in attempt.data)) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-2xl font-bold">Correction du QCM</h1>
        <p>
          Ce QCM n'est pas encore terminé : la correction s'affichera quand tu
          l'auras validé.
        </p>
        <Link to={quizPaths.play(attempt.data.quizId)} className={ACTION}>
          Reprendre le QCM
        </Link>
      </div>
    );
  }

  return <Result result={attempt.data} />;
}

function Result({ result }: { result: AttemptResult }) {
  return (
    <div className="flex flex-col gap-6">
      <Link to={`/casiers/${result.lockerId}`} className={LINK}>
        <ArrowLeft aria-hidden="true" className="size-5" />
        Retour au casier
      </Link>

      <h1 className="text-2xl font-bold break-words">
        Correction : {result.quizTitle}
      </h1>

      <p className="text-xl font-bold">
        Score : {scoreLabel(result.score, result.maxScore)}
      </p>

      <ol className="flex flex-col gap-4">
        {result.questions.map((question, index) => (
          <li key={question.id}>
            <QuestionCorrection question={question} number={index + 1} />
          </li>
        ))}
      </ol>

      <div className="flex flex-wrap gap-3">
        <Link to={quizPaths.play(result.quizId)} className={ACTION}>
          Refaire ce QCM
        </Link>
        <Link to={`/casiers/${result.lockerId}`} className={ACTION}>
          Retour au casier
        </Link>
      </div>
    </div>
  );
}

function labelOf(question: ResultQuestion, choiceId: number | null) {
  return question.choices.find((choice) => choice.id === choiceId)?.label;
}

function Verdict({ question }: { question: ResultQuestion }) {
  // Always a word and an icon: never the colour alone.
  if (question.selectedChoiceId === null) {
    return (
      <p className="flex items-center gap-2 font-semibold">
        <CircleMinus aria-hidden="true" className="size-5 shrink-0" />
        Sans réponse
      </p>
    );
  }
  return question.isCorrect ? (
    <p className="flex items-center gap-2 font-semibold">
      <CircleCheck aria-hidden="true" className="size-5 shrink-0" />
      Juste
    </p>
  ) : (
    <p className="flex items-center gap-2 font-semibold text-danger">
      <CircleX aria-hidden="true" className="size-5 shrink-0" />
      Faux
    </p>
  );
}

function QuestionCorrection({
  question,
  number,
}: {
  question: ResultQuestion;
  number: number;
}) {
  const source = question.source;
  return (
    <article
      aria-labelledby={`question-${question.id}`}
      className="flex flex-col gap-2 rounded-card border border-line bg-surface p-4"
    >
      <h2 id={`question-${question.id}`} className="font-bold break-words">
        Question {number} : {question.statement}
      </h2>
      <Verdict question={question} />
      <p>
        Ta réponse : {labelOf(question, question.selectedChoiceId) ?? "aucune"}
      </p>
      <p>
        Bonne réponse :{" "}
        <strong>{labelOf(question, question.correctChoiceId)}</strong>
      </p>
      {question.explanation && <p>{question.explanation}</p>}
      {source && (
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          className={LINK}
        >
          Voir dans le cours : {source.courseTitle}
          {source.page !== null && `, page ${source.page}`}{" "}
          <span className="sr-only">(nouvel onglet)</span>
        </a>
      )}
    </article>
  );
}
