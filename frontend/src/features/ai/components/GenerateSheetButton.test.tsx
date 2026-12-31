import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  FAILED_COURSE,
  FAILED_JOB,
  JOB_ID,
  QUEUED_JOB,
  QUOTA,
  READY_COURSE,
  SUCCEEDED_JOB,
} from "@/test/ai";
import { expectNoAxeViolations } from "@/test/axe";
import { MATHS_LOCKER } from "@/test/lockers";
import { clearCsrfCookie, jsonResponse, mockFetch } from "@/test/mockFetch";
import { renderApp } from "@/test/renderApp";
import { authenticatedSession } from "@/test/sessions";
import { SUITES_SHEET_DETAIL } from "@/test/sheets";

afterEach(() => {
  vi.unstubAllGlobals();
  clearCsrfCookie();
});

type Options = {
  courses?: unknown[];
  quota?: unknown;
  quotaResponse?: () => Response;
  start?: () => Response;
  job?: unknown;
};

function mockGeneration({
  courses = [READY_COURSE],
  quota = QUOTA,
  quotaResponse = () => jsonResponse(quota),
  start = () => jsonResponse(QUEUED_JOB, 202),
  job = SUCCEEDED_JOB,
}: Options = {}) {
  return mockFetch({
    "/auth/session/": () => jsonResponse(authenticatedSession()),
    "/lockers/1/": () => jsonResponse(MATHS_LOCKER),
    "/lockers/1/courses/": () => jsonResponse(courses),
    "/lockers/1/sheets/": () => jsonResponse([]),
    "/ai/quota/": quotaResponse,
    "/courses/7/sheet-generations/": start,
    [`/ai/jobs/${JOB_ID}/`]: () => jsonResponse(job),
    "/sheets/12/": () => jsonResponse(SUITES_SHEET_DETAIL),
    "/lockers/1/quizzes/": () => jsonResponse([]),
  });
}

async function openDialog(user: ReturnType<typeof userEvent.setup>) {
  renderApp("/casiers/1");
  await user.click(
    await screen.findByRole("button", {
      name: "Générer une fiche à partir de Suites numériques",
    }),
  );
  return screen.getByRole("dialog", { name: "Générer une fiche avec l'IA" });
}

describe("Sheet generation", () => {
  it("explains what is sent to the AI, then opens the generated sheet", async () => {
    const user = userEvent.setup();
    const fetchMock = mockGeneration();

    const dialog = await openDialog(user);
    expect(dialog).toHaveTextContent("n'est envoyé à aucun service extérieur");
    expect(
      await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3)."),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Générer la fiche" }));

    expect(
      await screen.findByRole(
        "heading",
        { level: 1, name: "Suites numériques : l'essentiel" },
        // The longest path of the suite (dialog, quota, job, navigation, sheet):
        // the default 1 s is not enough on a loaded machine or in CI.
        { timeout: 8000 },
      ),
    ).toBeInTheDocument();
    const starts = fetchMock.mock.calls.filter(
      ([, init]) => init?.method === "POST",
    );
    expect(starts).toHaveLength(1);
  });

  it("shows why a course could not be analysed, without a generate button", async () => {
    mockGeneration({ courses: [FAILED_COURSE] });
    renderApp("/casiers/1");

    expect(
      await screen.findByText(
        "Ce PDF semble être une image scannée : le texte ne peut pas être lu.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Générer une fiche/ }),
    ).not.toBeInTheDocument();
  });

  it("disables the generation once the daily quota is used", async () => {
    const user = userEvent.setup();
    mockGeneration({ quota: { ...QUOTA, used: 3, remaining: 0 } });

    await openDialog(user);

    expect(
      await screen.findByText(/Tu as utilisé tes 3 générations/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Générer la fiche" }),
    ).toBeDisabled();
  });

  it("shows the API refusal when the generation cannot start", async () => {
    const user = userEvent.setup();
    mockGeneration({
      start: () =>
        jsonResponse(
          {
            error: {
              code: "ai_quota_exceeded",
              message: "Tu as atteint ta limite de 3 fiches générées par jour.",
            },
          },
          429,
        ),
    });

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");
    await user.click(screen.getByRole("button", { name: "Générer la fiche" }));

    // The toast region is also a role="alert": look for the message itself.
    expect(
      await screen.findByText(
        "Tu as atteint ta limite de 3 fiches générées par jour.",
      ),
    ).toHaveAttribute("role", "alert");
  });

  it("explains a failed generation", async () => {
    const user = userEvent.setup();
    mockGeneration({ job: FAILED_JOB });

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");
    await user.click(screen.getByRole("button", { name: "Générer la fiche" }));

    expect(
      await screen.findByText(
        "Le service d'IA est momentanément indisponible. Réessaie plus tard.",
      ),
    ).toBeInTheDocument();
  });

  it("says when the course is sent to an external AI provider", async () => {
    const user = userEvent.setup();
    mockGeneration({ quota: { ...QUOTA, external_processing: true } });

    const dialog = await openDialog(user);

    expect(
      await screen.findByText(/sera envoyé à Mistral AI/),
    ).toBeInTheDocument();
    expect(dialog).not.toHaveTextContent(
      "n'est envoyé à aucun service extérieur",
    );
  });

  it("explains when the quota cannot be checked and blocks the generation", async () => {
    const user = userEvent.setup();
    mockGeneration({
      quotaResponse: () =>
        jsonResponse(
          { error: { code: "server_error", message: "Erreur serveur." } },
          500,
        ),
    });

    await openDialog(user);

    expect(
      await screen.findByText(/Impossible de vérifier ton quota/),
    ).toHaveAttribute("role", "alert");
    expect(
      screen.getByRole("button", { name: "Générer la fiche" }),
    ).toBeDisabled();
  });

  it("has no WCAG A/AA violations with the dialog open", async () => {
    const user = userEvent.setup();
    mockGeneration();

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");

    await expectNoAxeViolations(document.body);
  });
});
