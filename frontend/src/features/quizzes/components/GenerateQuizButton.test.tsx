import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { JOB_ID, QUOTA, READY_COURSE } from "@/test/ai";
import { expectNoAxeViolations } from "@/test/axe";
import { MATHS_LOCKER } from "@/test/lockers";
import { clearCsrfCookie, jsonResponse, mockFetch } from "@/test/mockFetch";
import {
  NEW_ATTEMPT,
  QUIZ_JOB_FAILED,
  QUIZ_JOB_QUEUED,
  QUIZ_JOB_SUCCEEDED,
  QUIZ_PLAY,
  SECOND_READY_COURSE,
} from "@/test/quizzes";
import { renderApp } from "@/test/renderApp";
import { authenticatedSession } from "@/test/sessions";

afterEach(() => {
  vi.unstubAllGlobals();
  clearCsrfCookie();
});

type Options = {
  courses?: unknown[];
  quota?: unknown;
  job?: unknown;
};

function mockQuizGeneration({
  courses = [READY_COURSE, SECOND_READY_COURSE],
  quota = QUOTA,
  job = QUIZ_JOB_SUCCEEDED,
}: Options = {}) {
  return mockFetch({
    "/auth/session/": () => jsonResponse(authenticatedSession()),
    "/lockers/1/": () => jsonResponse(MATHS_LOCKER),
    "/lockers/1/courses/": () => jsonResponse(courses),
    "/lockers/1/sheets/": () => jsonResponse([]),
    "/lockers/1/quizzes/": () => jsonResponse([]),
    "/ai/quota/?kind=quiz": () => jsonResponse(quota),
    "/lockers/1/quiz-generations/": () => jsonResponse(QUIZ_JOB_QUEUED, 202),
    [`/ai/jobs/${JOB_ID}/`]: () => jsonResponse(job),
    "/quizzes/4/": () => jsonResponse(QUIZ_PLAY),
    "/quizzes/4/attempts/": () => jsonResponse(NEW_ATTEMPT, 201),
  });
}

async function openDialog(user: ReturnType<typeof userEvent.setup>) {
  renderApp("/casiers/1");
  await user.click(
    await screen.findByRole("button", { name: "Générer un QCM" }),
  );
  return screen.getByRole("dialog", { name: "Générer un QCM avec l'IA" });
}

describe("Quiz generation", () => {
  it("sends the chosen courses and number of questions, then opens the quiz", async () => {
    const user = userEvent.setup();
    const fetchMock = mockQuizGeneration();

    const dialog = await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");
    expect(dialog).toHaveTextContent("n'est envoyé à aucun service extérieur");

    await user.click(
      screen.getByRole("checkbox", { name: "Suites numériques" }),
    );
    await user.click(
      screen.getByRole("checkbox", { name: "Séries numériques" }),
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Nombre de questions" }),
      "8",
    );
    await user.click(screen.getByRole("button", { name: "Générer le QCM" }));

    expect(
      await screen.findByRole(
        "heading",
        { level: 1, name: "QCM Suites" },
        // Same long path as the sheet generation test: see its comment.
        { timeout: 8000 },
      ),
    ).toBeInTheDocument();
    const [, init] =
      fetchMock.mock.calls.find(([, options]) => options?.method === "POST") ??
      [];
    const body = init?.body;
    if (typeof body !== "string") {
      throw new Error("The quiz request was not sent as JSON");
    }
    expect(JSON.parse(body)).toEqual({
      course_ids: [7, 8],
      question_count: 8,
    });
  });

  it("waits for at least one course before generating", async () => {
    const user = userEvent.setup();
    mockQuizGeneration();

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");

    expect(
      screen.getByRole("button", { name: "Générer le QCM" }),
    ).toBeDisabled();
  });

  it("chooses the course for the student when there is only one", async () => {
    const user = userEvent.setup();
    mockQuizGeneration({ courses: [READY_COURSE] });

    await openDialog(user);

    expect(
      screen.getByRole("checkbox", { name: "Suites numériques" }),
    ).toBeChecked();
  });

  it("limits the choice to five courses", async () => {
    const user = userEvent.setup();
    const courses = Array.from({ length: 6 }, (_, index) => ({
      ...READY_COURSE,
      id: 20 + index,
      title: `Cours ${index + 1}`,
    }));
    mockQuizGeneration({ courses });

    await openDialog(user);
    for (let index = 1; index <= 5; index += 1) {
      await user.click(
        screen.getByRole("checkbox", { name: `Cours ${index}` }),
      );
    }

    expect(screen.getByRole("checkbox", { name: "Cours 6" })).toBeDisabled();
  });

  it("explains a failed generation", async () => {
    const user = userEvent.setup();
    mockQuizGeneration({ courses: [READY_COURSE], job: QUIZ_JOB_FAILED });

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");
    await user.click(screen.getByRole("button", { name: "Générer le QCM" }));

    expect(
      await screen.findByText(
        "L'IA n'a pas réussi à produire un QCM valide. Réessaie.",
      ),
    ).toHaveAttribute("role", "alert");
  });

  it("does not offer a quiz when no course is analysed", async () => {
    mockQuizGeneration({ courses: [] });
    renderApp("/casiers/1");

    expect(
      await screen.findByText(/il faut au moins un cours analysé/),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Générer un QCM" }),
    ).not.toBeInTheDocument();
  });

  it("warns about a failure even when the dialog was closed", async () => {
    const user = userEvent.setup();
    let polls = 0;
    mockFetch({
      "/auth/session/": () => jsonResponse(authenticatedSession()),
      "/lockers/1/": () => jsonResponse(MATHS_LOCKER),
      "/lockers/1/courses/": () => jsonResponse([READY_COURSE]),
      "/lockers/1/sheets/": () => jsonResponse([]),
      "/lockers/1/quizzes/": () => jsonResponse([]),
      "/ai/quota/?kind=quiz": () => jsonResponse(QUOTA),
      "/lockers/1/quiz-generations/": () => jsonResponse(QUIZ_JOB_QUEUED, 202),
      // Still running at the first poll, failed at the next one.
      [`/ai/jobs/${JOB_ID}/`]: () => {
        polls += 1;
        return jsonResponse(polls === 1 ? QUIZ_JOB_QUEUED : QUIZ_JOB_FAILED);
      },
    });

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");
    await user.click(screen.getByRole("button", { name: "Générer le QCM" }));
    // Wait until the generation is running, then close the dialog with Escape.
    await screen.findByText(/Génération en cours/);
    await user.keyboard("{Escape}");

    expect(
      await screen.findByText(
        "L'IA n'a pas réussi à produire un QCM valide. Réessaie.",
        {},
        { timeout: 5000 },
      ),
    ).toBeInTheDocument();
  });

  it("offers only the number of questions allowed by the server", async () => {
    const user = userEvent.setup();
    mockQuizGeneration({
      quota: { ...QUOTA, min_questions: 3, max_questions: 6, max_courses: 5 },
    });

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");
    const select = screen.getByRole("combobox", {
      name: "Nombre de questions",
    });

    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["3", "4", "5", "6"]);
  });

  it("has no WCAG A/AA violations with the dialog open", async () => {
    const user = userEvent.setup();
    mockQuizGeneration();

    await openDialog(user);
    await screen.findByText("Il te reste 2 générations aujourd'hui (sur 3).");

    await expectNoAxeViolations(document.body);
  });
});
