import { ArrowLeft } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { isApiError } from "@/shared/api";
import { Button } from "@/shared/ui/Button";
import { Modal } from "@/shared/ui/Modal";

import type { AttemptState, PlayQuestion, QuizPlay } from "../api";
import { useAttempt, useQuiz, useSaveAnswer, useSubmitAttempt } from "../hooks";
import { quizPaths } from "../paths";

const BACK_LINK = "inline-flex min-h-tap items-center gap-2 self-start";

export function QuizPlayPage() {
  const { quizId } = useParams();
  const id = Number(quizId);
  if (!Number.isInteger(id) || id <= 0) return <QuizNotFound />;
  return <QuizLoader quizId={id} />;
}

function QuizNotFound() {
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">QCM introuvable</h1>
      <p>Ce QCM n'existe pas ou n'est plus disponible.</p>
      <Link to="/casiers" className={BACK_LINK}>
        <ArrowLeft aria-hidden="true" className="size-5" />
        Retour à mes casiers
      </Link>
    </div>
  );
}

function QuizLoader({ quizId }: { quizId: number }) {
  const quiz = useQuiz(quizId);
  const attempt = useAttempt(quizId);

  const notFound = [quiz.error, attempt.error].some(
    (error) => isApiError(error) && error.status === 404,
  );
  if (notFound) return <QuizNotFound />;

  if (quiz.isError || attempt.isError) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-2xl font-bold">QCM</h1>
        <div role="alert" className="flex flex-col items-start gap-3">
          <p>Impossible de charger ce QCM.</p>
          <Button
            onClick={() => {
              void quiz.refetch();
              void attempt.refetch();
            }}
          >
            Réessayer
          </Button>
        </div>
      </div>
    );
  }

  if (!quiz.data || !attempt.data) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-2xl font-bold">QCM</h1>
        <p role="status">Chargement du QCM…</p>
      </div>
    );
  }

  return <QuizRunner quiz={quiz.data} attempt={attempt.data} />;
}

function firstUnanswered(
  questions: PlayQuestion[],
  answers: AttemptState["answers"],
) {
  const index = questions.findIndex(
    (question) => !(String(question.id) in answers),
  );
  // Everything answered: back to the last question, ready to finish.
  return index === -1 ? Math.max(questions.length - 1, 0) : index;
}

function QuizRunner({
  quiz,
  attempt,
}: {
  quiz: QuizPlay;
  attempt: AttemptState;
}) {
  const questions = quiz.questions;
  const [index, setIndex] = useState(() =>
    firstUnanswered(questions, attempt.answers),
  );
  const [confirmOpen, setConfirmOpen] = useState(false);
  const save = useSaveAnswer(quiz.id, attempt.id);
  const submit = useSubmitAttempt();
  const navigate = useNavigate();
  const progressId = useId();
  const statementRef = useRef<HTMLHeadingElement>(null);
  const firstRender = useRef(true);

  // A new question is announced: the focus moves to its statement.
  // Not on the first render: the layout already focuses the page title.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    statementRef.current?.focus();
  }, [index]);

  const question = questions[index];
  if (!question) return <QuizNotFound />;

  const total = questions.length;
  const isLast = index === total - 1;
  const selected = attempt.answers[String(question.id)];
  const unanswered = questions.filter(
    (item) => !(String(item.id) in attempt.answers),
  ).length;

  function finish() {
    submit.mutate(attempt.id, {
      onSuccess: () => {
        // replace: the Back button must not bring the student back into a finished quiz.
        void navigate(quizPaths.result(attempt.id), { replace: true });
      },
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Link to={`/casiers/${quiz.lockerId}`} className={BACK_LINK}>
        <ArrowLeft aria-hidden="true" className="size-5" />
        Quitter le QCM
      </Link>

      <h1 className="text-2xl font-bold break-words">{quiz.title}</h1>

      <div className="flex flex-col gap-2">
        <p id={progressId} className="font-semibold">
          Question {index + 1} sur {total}
        </p>
        <progress
          aria-labelledby={progressId}
          value={index + 1}
          max={total}
          className="h-3 w-full accent-primary"
        />
      </div>

      <fieldset key={question.id} className="flex flex-col gap-3">
        <legend className="mb-3">
          <h2
            ref={statementRef}
            tabIndex={-1}
            className="text-lg font-bold break-words"
          >
            {question.statement}
          </h2>
        </legend>
        {question.choices.map((choice) => (
          <label
            key={choice.id}
            className="flex min-h-tap cursor-pointer items-center gap-3 rounded-control border border-line bg-surface p-3 has-[:checked]:border-primary has-[:checked]:font-semibold"
          >
            <input
              type="radio"
              name={`question-${question.id}`}
              className="size-5 shrink-0"
              checked={selected === choice.id}
              onChange={() => {
                save.mutate({ questionId: question.id, choiceId: choice.id });
              }}
            />
            <span className="break-words">{choice.label}</span>
          </label>
        ))}
      </fieldset>

      {save.isError && (
        <p role="alert" className="font-semibold text-danger">
          Ta réponse n'a pas pu être enregistrée. Choisis-la à nouveau.
        </p>
      )}

      <p>
        Tes réponses sont enregistrées au fur et à mesure : tu peux quitter et
        reprendre plus tard.
      </p>

      <div className="flex flex-wrap gap-3">
        <Button
          onClick={() => {
            setIndex(index - 1);
          }}
          disabled={index === 0}
        >
          Question précédente
        </Button>
        {isLast ? (
          <Button
            onClick={() => {
              if (unanswered > 0) setConfirmOpen(true);
              else finish();
            }}
            isLoading={submit.isPending}
          >
            Terminer le QCM
          </Button>
        ) : (
          <Button
            onClick={() => {
              setIndex(index + 1);
            }}
          >
            Question suivante
          </Button>
        )}
      </div>

      {submit.isError && (
        <p role="alert" className="font-semibold text-danger">
          Le QCM n'a pas pu être validé. Réessaie.
        </p>
      )}

      <Modal
        open={confirmOpen}
        onClose={() => {
          setConfirmOpen(false);
        }}
        title="Terminer le QCM ?"
        description={
          unanswered === 1
            ? "1 question est sans réponse : elle sera comptée fausse."
            : `${unanswered} questions sont sans réponse : elles seront comptées fausses.`
        }
        footer={
          <>
            <Button
              onClick={() => {
                setConfirmOpen(false);
              }}
            >
              Continuer le QCM
            </Button>
            <Button onClick={finish} isLoading={submit.isPending}>
              Terminer quand même
            </Button>
          </>
        }
      >
        <p>Une fois terminé, tu ne pourras plus modifier tes réponses.</p>
      </Modal>
    </div>
  );
}
