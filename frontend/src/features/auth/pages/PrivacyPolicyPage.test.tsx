import { screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { expectNoAxeViolations } from "@/test/axe";
import { renderApp } from "@/test/renderApp";

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve(
        new Response(JSON.stringify({ version: "2026-12" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    ),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Privacy policy page", () => {
  it("is public and shows the current version from the API", async () => {
    renderApp("/confidentialite");

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "Politique de confidentialité",
      }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Version 2026-12")).toBeInTheDocument();
  });

  it("explains how the AI uses the courses", async () => {
    renderApp("/confidentialite");
    // Wait for the policy request to settle, so the test ends cleanly.
    await screen.findByText("Version 2026-12");

    expect(
      screen.getByRole("heading", {
        level: 2,
        name: "Fiches générées par l'IA",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/n'est envoyé à aucun service extérieur/),
    ).toBeInTheDocument();
    expect(screen.getByText(/peut contenir des erreurs/)).toBeInTheDocument();
  });

  it("has no WCAG A/AA violations", async () => {
    renderApp("/confidentialite");
    await screen.findByText("Version 2026-12");

    await expectNoAxeViolations(document.body);
  });
});
