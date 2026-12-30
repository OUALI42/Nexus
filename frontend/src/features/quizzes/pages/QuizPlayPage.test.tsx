import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { expectNoAxeViolations } from "@/test/axe";
import { clearCsrfCookie, jsonResponse, mockFetch } from "@/test/mockFetch";
import { NEW_ATTEMPT, QUIZ_PLAY, RESULT } from "@/test/quizzes";
import { renderApp } from "@/test/renderApp";
import { authenticatedSession } from "@/test/sessions";

afterEach(() => {
  vi.unstubAllGlobals();
  clearCsrfCookie();
});

function jsonBody(init?: RequestInit): unknown {
  const body = init?.body;
  if (typeof body !== "string") {
    throw new Error("The request was not sent as JSON");
  }
  return JSON.parse(body);
}

type Answers = Record<string, number>;

function mockQuiz({ answers = {} }: { answers?: Answers } = {}) {
  let saved: Answers = { ...answers };
  const answerRoute = (questionId: number) => (init?: RequestInit) => {
    const { choice_id } = jsonBody(init) as { choice_id: number };
    saved = { ...saved, [String(questionId)]: choice_id };
    return jsonResponse({ ...NEW_ATTEMPT, answers: saved });
  };
  return mockFetch({
    "/auth/session/": () => jsonResponse(authenticatedSession()),
    "/quizzes/4/": () => jsonResponse(QUIZ_PLAY),
    "/quizzes/4/attempts/": () =>
      jsonResponse({ ...NEW_ATTEMPT, answers: saved }),
    "/attempts/31/answers/101/": answerRoute(101),
    "/attempts/31/answers/102/": answerRoute(102),
    "/attempts/31/answers/103/": answerRoute(103),
    "/attempts/31/submit/": () => jsonResponse({ id: 31 }),
    "/attempts/31/": () => jsonResponse(RESULT),
  });
}

function putCalls(fetchMock: ReturnType<typeof mockFetch>) {
  return fetchMock.mock.calls.filter(([, init]) => init?.method === "PUT");
}

describe("Playing a quiz", () => {
  it("shows one question at a time with its progress in words", async () => {
    mockQuiz();
    renderApp("/qcm/4");

    expect(
      await screen.findByRole("heading", { level: 1, name: "QCM Suites" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("progressbar", { name: "Question 1 sur 3" }),
    ).toBeInTheDocument();
    const group = screen.getByRole("group", { name: "Question 1 ?" });
    // Only inside the question: the sidebar has its own radios (theme choice).
    expect(within(group).getAllByRole("radio")).toHaveLength(4);
    expect(screen.queryByText("Question 2 ?")).not.toBeInTheDocument();
  });

  it("saves each answer at once and moves to the next question", async () => {
    const user = userEvent.setup();
    const fetchMock = mockQuiz();
    renderApp("/qcm/4");

    await user.click(
      await screen.findByRole("radio", { name: "Proposition 2" }),
    );
    expect(screen.getByRole("radio", { name: "Proposition 2" })).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Question suivante" }));

    expect(
      await screen.findByRole("heading", { level: 2, name: "Question 2 ?" }),
    ).toHaveFocus();
    expect(
      screen.getByRole("progressbar", { name: "Question 2 sur 3" }),
    ).toBeInTheDocument();
    const [put] = putCalls(fetchMock);
    expect(jsonBody(put?.[1])).toEqual({ choice_id: 1001 });
  });

  it("resumes at the first question without an answer", async () => {
    mockQuiz({ answers: { "101": 1000 } });
    renderApp("/qcm/4");

    expect(
      await screen.findByRole("progressbar", { name: "Question 2 sur 3" }),
    ).toBeInTheDocument();
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "Question précédente" }));
    expect(screen.getByRole("radio", { name: "Proposition 1" })).toBeChecked();
  });

  it("asks before finishing with unanswered questions, then shows the correction", async () => {
    const user = userEvent.setup();
    mockQuiz({ answers: { "101": 1000, "102": 2000 } });
    renderApp("/qcm/4");

    await user.click(
      await screen.findByRole("button", { name: "Terminer le QCM" }),
    );
    expect(
      screen.getByRole("dialog", { name: "Terminer le QCM ?" }),
    ).toHaveAccessibleDescription(
      "1 question est sans réponse : elle sera comptée fausse.",
    );
    await user.click(
      screen.getByRole("button", { name: "Terminer quand même" }),
    );

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Correction : QCM Suites",
      }),
    ).toBeInTheDocument();
  });

  it("says the quiz cannot be found, whatever the reason", async () => {
    mockFetch({
      "/auth/session/": () => jsonResponse(authenticatedSession()),
      "/quizzes/99/": () =>
        jsonResponse(
          { error: { code: "not_found", message: "Introuvable." } },
          404,
        ),
      "/quizzes/99/attempts/": () =>
        jsonResponse(
          { error: { code: "not_found", message: "Introuvable." } },
          404,
        ),
    });
    renderApp("/qcm/99");

    expect(
      await screen.findByRole("heading", { level: 1, name: "QCM introuvable" }),
    ).toBeInTheDocument();
  });

  it("has no WCAG A/AA violations", async () => {
    mockQuiz();
    renderApp("/qcm/4");
    await screen.findByRole("group", { name: "Question 1 ?" });

    await expectNoAxeViolations(document.body);
  });
});
