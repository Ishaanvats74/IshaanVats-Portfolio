import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { FactorCard, ScoreRing, SourceChip } from "../src/components/ui";
import { canPublish } from "../src/components/inspection-workspace";
import type { FactorView, Inspection, ResearchRun } from "../src/lib/types";

describe("ScoreRing", () => {
  it("announces the score and confidence without relying on color", () => {
    render(<ScoreRing score={4.2} confidence="medium" />);
    expect(screen.getByRole("img", { name: "Score 4.2 out of 5, medium confidence" })).toBeVisible();
  });
  it("treats a missing measurement separately from zero", () => {
    const { rerender } = render(<ScoreRing score={null} />);
    expect(screen.getByRole("img", { name: "Not yet scored" })).toBeVisible();
    rerender(<ScoreRing score={0} />);
    expect(screen.getByRole("img", { name: "Score 0.0 out of 5" })).toBeVisible();
  });
});

describe("SourceChip", () => {
  it("labels all four provenance types", () => {
    render(<><SourceChip type="observed" /><SourceChip type="resident_reported" /><SourceChip type="web_researched" url="https://example.org/evidence" date="2026-10-01T00:00:00Z" /><SourceChip type="ai_generated" /></>);
    expect(screen.getByText("Inspector-observed")).toBeVisible();
    expect(screen.getByText("Resident-reported")).toBeVisible();
    expect(screen.getByText("AI-inferred")).toBeVisible();
    expect(screen.getByRole("link", { name: /Web-sourced/ })).toHaveAttribute("href", "https://example.org/evidence");
  });
});

describe("FactorCard", () => {
  const view: FactorView = { inspectorView: { score: 5, provenance: "observed" }, agentView: { score: 2, confidence: "medium", evidence: [] }, finalScore: null, agreementStatus: "conflict", resolutionNote: "", residentAvg: 1 };
  it("makes an unresolved conflict explicit and retains separate source scores", () => {
    render(<FactorCard factorKey="water_supply" view={view} />);
    expect(screen.getByText("Conflict · action needed")).toBeVisible();
    expect(screen.getByText("5.0")).toBeVisible();
    expect(screen.getByText("2.0")).toBeVisible();
  });
  it("shows the resolution note after human judgment", () => {
    render(<FactorCard factorKey="water_supply" view={{ ...view, finalScore: 3, agreementStatus: "resolved", resolutionNote: "Daily schedule confirmed on site." }} />);
    expect(screen.getByText("Conflict resolved")).toBeVisible();
    expect(screen.getByText("Daily schedule confirmed on site.")).toBeVisible();
  });
});

describe("publication gating", () => {
  const inspection = { finalSummary: "Reviewed", aiDraft: null, aiDraftReviewed: false, researchRunId: "run", reconciliation: [],
    visitedAt: "2026-10-31T10:00:00Z", season: "monsoon", timeOfDay: "morning", factors: { water_supply: { score: 4 }, power_backup: { score: 4 }, security: { score: 4 }, cleanliness: { score: 4 } } } as unknown as Inspection;
  const run = { status: "complete" } as ResearchRun;
  it("requires explicit approval and no unresolved conflict", () => {
    expect(canPublish(inspection, run, false)).toBe(false);
    expect(canPublish(inspection, run, true)).toBe(true);
    expect(canPublish({ ...inspection, reconciliation: [{ status: "conflict" }] as Inspection["reconciliation"] }, run, true)).toBe(false);
  });
  it("requires failure acknowledgment, and blocks active research", () => {
    expect(canPublish(inspection, { status: "failed" } as ResearchRun, true, false)).toBe(false);
    expect(canPublish(inspection, { status: "failed" } as ResearchRun, true, true)).toBe(true);
    expect(canPublish(inspection, { status: "running" } as ResearchRun, true, true)).toBe(false);
  });
  it("requires visit context, coverage and AI review", () => {
    expect(canPublish({ ...inspection, visitedAt: null }, run, true)).toBe(false);
    expect(canPublish({ ...inspection, factors: {} }, run, true)).toBe(false);
    expect(canPublish({ ...inspection, aiDraft: {} as Inspection["aiDraft"] }, run, true)).toBe(false);
  });
});
