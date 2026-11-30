import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { DevelopmentLabel } from "./development-label";
test("always labels fictional data", () => {
  render(<DevelopmentLabel />);
  expect(screen.getByText("SYNTHETIC DATA — DEVELOPMENT MODE")).toBeVisible();
});
