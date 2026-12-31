import { useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ProcessingNotice } from "@/features/ai/components/ProcessingNotice";
import { remainingLabel } from "@/features/ai/format";
import {
  isFinished,
  useAIJob,
  useGenerationQuota,
  useStartQuizGeneration,
} from "@/features/ai/hooks";
import type { Course } from "@/features/lockers/api";
import { isApiError } from "@/shared/api";
import { Button } from "@/shared/ui/Button";
import { Modal } from "@/shared/ui/Modal";
import { useToast } from "@/shared/ui/toast/useToast";

import {
  DEFAULT_QUESTION_COUNT,
  FALLBACK_LIMITS,
  questionCountOptions,
} from "../format";
import { quizKeys } from "../hooks";
import { quizPaths } from "../paths";

type Props = { lockerId: number; courses: Course[] };

export function GenerateQuizButton({ lockerId, courses }: Props) {
  const [open, setOpen] = useState(false);
  // A single course is chosen for the student; with several, they choose.
  const [selected, setSelected] = useState<number[]>(() =>
    courses.length === 1 ? courses.map((course) => course.id) : [],
  );
  const [questionCount, setQuestionCount] = useState(DEFAULT_QUESTION_COUNT);
  const [jobId, setJobId] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  const quota = useGenerationQuota("quiz", open);
  const start = useStartQuizGeneration(lockerId);
  const job = useAIJob(jobId);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  const hintId = useId();
  const countId = useId();

  const status = job.data?.status;
  const quizId = job.data?.quizId ?? null;
  const handledJob = useRef<string | null>(null);

  // React to the end of the job (polled from the server).
  useEffect(() => {
    if (!isFinished(job.data) || handledJob.current === jobId) return;
    handledJob.current = jobId;
    if (status === "succeeded" && quizId !== null) {
      void queryClient.invalidateQueries({ queryKey: quizKeys.all });
      toast.success("Ton QCM est prêt.");
      if (open) void navigate(quizPaths.play(quizId));
    } else if (status === "failed" && !open) {
      // Dialog closed: without this toast, the failure would go unnoticed.
      toast.error(job.data?.error ?? "La génération du QCM a échoué.");
    }
  }, [job.data, status, quizId, jobId, open, navigate, queryClient, toast]);

  function toggle(courseId: number) {
    setSelected((current) =>
      current.includes(courseId)
        ? current.filter((id) => id !== courseId)
        : [...current, courseId],
    );
  }

  function close() {
    setOpen(false);
    setStartError(null);
    if (isFinished(job.data)) setJobId(null);
  }

  function generate() {
    setStartError(null);
    start.mutate(
      { courseIds: selected, questionCount: count },
      {
        onSuccess: (created) => {
          setJobId(created.id);
        },
        onError: (error) => {
          setStartError(
            isApiError(error)
              ? error.message
              : "Une erreur inattendue est survenue.",
          );
        },
      },
    );
  }

  const running = jobId !== null && !isFinished(job.data);
  const remaining = quota.data?.remaining ?? 0;
  const minQuestions = quota.data?.minQuestions ?? FALLBACK_LIMITS.minQuestions;
  const maxQuestions = quota.data?.maxQuestions ?? FALLBACK_LIMITS.maxQuestions;
  const maxCourses = quota.data?.maxCourses ?? FALLBACK_LIMITS.maxCourses;
  // The default (5) may be above a lower server limit.
  const count = Math.min(Math.max(questionCount, minQuestions), maxQuestions);
  const full = selected.length >= maxCourses;

  const footer =
    jobId === null ? (
      <>
        <Button onClick={close}>Annuler</Button>
        <Button
          onClick={generate}
          isLoading={start.isPending}
          disabled={!quota.data || remaining === 0 || selected.length === 0}
        >
          Générer le QCM
        </Button>
      </>
    ) : (
      <Button onClick={close}>Fermer</Button>
    );

  return (
    <>
      <Button
        onClick={() => {
          setOpen(true);
        }}
      >
        <Sparkles aria-hidden="true" className="size-5" />
        Générer un QCM
      </Button>

      <Modal
        open={open}
        onClose={close}
        title="Générer un QCM avec l'IA"
        description="Choisis les cours et le nombre de questions."
        footer={footer}
      >
        <div className="flex flex-col gap-4">
          {jobId === null && (
            <>
              <fieldset
                className="flex flex-col gap-1"
                aria-describedby={hintId}
              >
                <legend className="font-semibold">Cours à utiliser</legend>
                <p id={hintId}>{maxCourses} cours au maximum.</p>
                {courses.map((course) => {
                  const checked = selected.includes(course.id);
                  return (
                    <label
                      key={course.id}
                      className="flex min-h-tap items-center gap-3"
                    >
                      <input
                        type="checkbox"
                        className="size-5 shrink-0"
                        checked={checked}
                        disabled={!checked && full}
                        onChange={() => {
                          toggle(course.id);
                        }}
                      />
                      <span className="break-words">{course.title}</span>
                    </label>
                  );
                })}
              </fieldset>

              <div className="flex flex-col gap-1">
                <label htmlFor={countId} className="font-semibold">
                  Nombre de questions
                </label>
                <select
                  id={countId}
                  value={count}
                  onChange={(event) => {
                    setQuestionCount(Number(event.target.value));
                  }}
                  className="min-h-tap rounded-control border border-line bg-surface px-3"
                >
                  {questionCountOptions(minQuestions, maxQuestions).map(
                    (option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ),
                  )}
                </select>
              </div>

              {quota.isPending && (
                <p role="status">Vérification de ton quota…</p>
              )}
              {quota.isError && (
                <p role="alert" className="font-semibold text-danger">
                  Impossible de vérifier ton quota pour le moment. Réessaie dans
                  quelques instants.
                </p>
              )}
              {quota.data && (
                <>
                  <ProcessingNotice
                    external={quota.data.externalProcessing}
                    subject={selected.length > 1 ? "ces cours" : "ce cours"}
                    result="le QCM"
                  />
                  <p>{remainingLabel(remaining, quota.data.limit)}</p>
                </>
              )}
              <p>
                <Link to="/confidentialite" className="underline">
                  En savoir plus sur l'utilisation de tes données
                </Link>
              </p>
              {startError && (
                <p role="alert" className="font-semibold text-danger">
                  {startError}
                </p>
              )}
            </>
          )}

          {/* Always rendered while a job exists, so the progress is announced. */}
          {jobId !== null && (
            <p role="status">
              {running && (
                <span>
                  Génération en cours… Cela peut prendre quelques minutes. Tu
                  peux fermer cette fenêtre : le QCM apparaîtra dans le casier.
                </span>
              )}
              {status === "succeeded" && <span>Ton QCM est prêt.</span>}
            </p>
          )}

          {status === "failed" && (
            <p role="alert" className="font-semibold text-danger">
              {job.data?.error}
            </p>
          )}
        </div>
      </Modal>
    </>
  );
}
