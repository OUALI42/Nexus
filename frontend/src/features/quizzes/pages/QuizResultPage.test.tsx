import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { expectNoAxeViolations } from "@/test/axe";
import { clearCsrfCookie, jsonResponse, mockFetch } from "@/test/mockFetch";
import { NEW_ATTEMPT, RESULT } from "@/test/quizzes";
import { renderApp } from "@/test/renderApp";
import { authenticatedSession } from "@/test/sessions";

afterEach(() => {
  vi.unstubAllGlobals();
  clearCsrfCookie();
});

function mockAttempt(attempt: unknown = RESULT) {
  return mockFetch({
    "/auth/session/": () => jsonResponse(authenticatedSession()),
    "/attempts/31/": () => jsonResponse(attempt),
  });
}

function question(name: RegExp) {
  return screen.getByRole("article", { name });
}

describe("Quiz correction", () => {
  it("gives the score in number and percentage", async () => {
    mockAttempt();
    renderApp("/qcm/tentatives/31");

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Correction : QCM Suites",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Score : 1 sur 3 (33 % de bonnes réponses)"),
    ).toBeInTheDocument();
  });

  it("shows, for each question, the verdict in words, both answers and the explanation", async () => {
    mockAttempt();
    renderApp("/qcm/tentatives/31");

    const first = await screen.findByRole("article", { name: /^Question 1/ });
    expect(within(first).getByText("Juste")).toBeInTheDocument();

    const second = question(/^Question 2/);
    expect(within(second).getByText("Faux")).toBeInTheDocument();
    expect(
      within(second).getByText(/Ta réponse : Proposition 2/),
    ).toBeInTheDocument();
    expect(within(second).getByText(/Bonne réponse :/)).toHaveTextContent(
      "Bonne réponse : Proposition 1",
    );
    expect(within(second).getByText("Explication 2.")).toBeInTheDocument();

    const third = question(/^Question 3/);
    expect(within(third).getByText("Sans réponse")).toBeInTheDocument();
    expect(within(third).getByText(/Ta réponse : aucune/)).toBeInTheDocument();
  });

  it("links each question to its course, at the right page", async () => {
    mockAttempt();
    renderApp("/qcm/tentatives/31");

    const link = await screen.findByRole("link", {
      name: "Voir dans le cours : Suites numériques, page 2 (nouvel onglet)",
    });
    expect(link).toHaveAttribute("href", "/api/v1/courses/7/file/#page=2");
    expect(link).toHaveAttribute("target", "_blank");
    expect(
      within(question(/^Question 2/)).queryByRole("link"),
    ).not.toBeInTheDocument();
  });

  it("offers to try again or go back to the locker", async () => {
    mockAttempt();
    renderApp("/qcm/tentatives/31");

    expect(
      await screen.findByRole("link", { name: "Refaire ce QCM" }),
    ).toHaveAttribute("href", "/qcm/4");
    expect(
      screen.getAllByRole("link", { name: "Retour au casier" })[0],
    ).toHaveAttribute("href", "/casiers/1");
  });

  it("shows no correction for an attempt still in progress", async () => {
    mockAttempt(NEW_ATTEMPT);
    renderApp("/qcm/tentatives/31");

    expect(
      await screen.findByText(/Ce QCM n'est pas encore terminé/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Reprendre le QCM" }),
    ).toHaveAttribute("href", "/qcm/4");
    expect(screen.queryByText(/Score/)).not.toBeInTheDocument();
  });

  it("says the correction cannot be found, whatever the reason", async () => {
    mockFetch({
      "/auth/session/": () => jsonResponse(authenticatedSession()),
      "/attempts/99/": () =>
        jsonResponse(
          { error: { code: "not_found", message: "Introuvable." } },
          404,
        ),
    });
    renderApp("/qcm/tentatives/99");

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "Correction introuvable",
      }),
    ).toBeInTheDocument();
  });

  it("has no WCAG A/AA violations", async () => {
    mockAttempt();
    renderApp("/qcm/tentatives/31");
    await screen.findByRole("article", { name: /^Question 1/ });

    await expectNoAxeViolations(document.body);
  });
});
