import { useQueryClient } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import type { Course } from "@/features/lockers/api";
import { sheetKeys } from "@/features/sheets/hooks";
import { sheetPaths } from "@/features/sheets/paths";
import { isApiError } from "@/shared/api";
import { Button } from "@/shared/ui/Button";
import { Modal } from "@/shared/ui/Modal";
import { useToast } from "@/shared/ui/toast/useToast";

import {
  isFinished,
  useAIJob,
  useSheetQuota,
  useStartSheetGeneration,
} from "../hooks";

function remainingLabel(remaining: number, limit: number): string {
  if (remaining === 0) {
    return `Tu as utilisé tes ${limit} générations d'aujourd'hui. Le compteur se réinitialise à minuit.`;
  }
  const word = remaining === 1 ? "génération" : "générations";
  return `Il te reste ${remaining} ${word} aujourd'hui (sur ${limit}).`;
}

export function GenerateSheetButton({ course }: { course: Course }) {
  const [open, setOpen] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  const quota = useSheetQuota(open);
  const start = useStartSheetGeneration();
  const job = useAIJob(jobId);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();

  const status = job.data?.status;
  const sheetId = job.data?.sheetId ?? null;
  // Each finished job is handled once, even if the dialog is reopened later.
  const handledJob = useRef<string | null>(null);

  // React to the end of the job (an external event, polled from the server).
  useEffect(() => {
    if (
      status !== "succeeded" ||
      sheetId === null ||
      handledJob.current === jobId
    )
      return;
    handledJob.current = jobId;
    void queryClient.invalidateQueries({ queryKey: sheetKeys.all });
    toast.success("Ta fiche a été générée.");
    if (open) void navigate(sheetPaths.read(sheetId));
  }, [status, sheetId, jobId, open, navigate, queryClient, toast]);

  function close() {
    setOpen(false);
    setStartError(null);
    // A finished job is forgotten; a running one keeps being followed.
    if (isFinished(job.data)) setJobId(null);
  }

  function generate() {
    setStartError(null);
    start.mutate(course.id, {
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
    });
  }

  const running = jobId !== null && !isFinished(job.data);
  const failed = status === "failed";
  const remaining = quota.data?.remaining ?? 0;

  let footer;
  if (jobId === null) {
    footer = (
      <>
        <Button onClick={close}>Annuler</Button>
        <Button
          onClick={generate}
          isLoading={start.isPending}
          disabled={!quota.data || remaining === 0}
        >
          Générer la fiche
        </Button>
      </>
    );
  } else {
    footer = <Button onClick={close}>Fermer</Button>;
  }

  return (
    <>
      <Button
        onClick={() => {
          setOpen(true);
        }}
      >
        <Sparkles aria-hidden="true" className="size-5" />
        Générer une fiche{" "}
        <span className="sr-only">à partir de {course.title}</span>
      </Button>

      <Modal
        open={open}
        onClose={close}
        title="Générer une fiche avec l'IA"
        description={`À partir du cours « ${course.title} ».`}
        footer={footer}
      >
        <div className="flex flex-col gap-3">
          {jobId === null && (
            <>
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
                  <p>
                    {quota.data.externalProcessing
                      ? "Le contenu de ce cours sera envoyé à Mistral AI (hébergé en Europe) pour générer la fiche."
                      : "Le contenu de ce cours est analysé par un modèle d'IA installé sur nos serveurs : il n'est envoyé à aucun service extérieur."}
                  </p>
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
              {running &&
                "Génération en cours… Cela peut prendre quelques minutes. Tu peux fermer cette fenêtre : la fiche apparaîtra dans le casier."}
              {status === "succeeded" && "Ta fiche est prête."}
            </p>
          )}

          {failed && (
            <p role="alert" className="font-semibold text-danger">
              {job.data?.error}
            </p>
          )}
        </div>
      </Modal>
    </>
  );
}
