import { SUITES_COURSE } from "./lockers";

export const JOB_ID = "8a1d0f6e-5b2c-4e3a-9f1d-2c7b6a5e4d3c";

export const READY_COURSE = { ...SUITES_COURSE, analysis_status: "ready" };

export const FAILED_COURSE = {
  ...SUITES_COURSE,
  analysis_status: "failed",
  analysis_error:
    "Ce PDF semble être une image scannée : le texte ne peut pas être lu.",
};

const JOB = {
  id: JOB_ID,
  kind: "sheet_generation",
  error: "",
  sheet_id: null,
  quiz_id: null,
  created_at: "2026-12-01T10:00:00Z",
  finished_at: null,
};

export const QUEUED_JOB = { ...JOB, status: "queued" };

export const SUCCEEDED_JOB = {
  ...JOB,
  status: "succeeded",
  sheet_id: 12,
  finished_at: "2026-12-01T10:00:20Z",
};

export const FAILED_JOB = {
  ...JOB,
  status: "failed",
  error: "Le service d'IA est momentanément indisponible. Réessaie plus tard.",
  finished_at: "2026-12-01T10:00:20Z",
};

export const QUOTA = {
  limit: 3,
  used: 1,
  remaining: 2,
  external_processing: false,
};
