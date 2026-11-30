import { render, screen } from "@testing-library/react";
import { test, expect } from "vitest";
import { EnergySphere, sphereAppearance } from "./energy-sphere";

test.each([[null, "neutral"], [0, "low"], [39.9, "low"], [40, "moderate"], [69.9, "moderate"], [70, "bright"], [100, "bright"], [NaN, "neutral"]] as const)("presentation mapping %s => %s", (value, appearance) => {
  expect(sphereAppearance(value)).toBe(appearance);
});
test("hybrid includes glass, inner light and outer halo together", () => {
  const { container } = render(<EnergySphere value={81} />);
  expect(container.querySelector(".sphere-glass")).not.toBeNull();
  expect(container.querySelectorAll(".inner-particle-drift")).toHaveLength(3);
  expect(container.querySelectorAll(".halo-orbit")).toHaveLength(2);
  expect(screen.getByTestId("energy-sphere")).toHaveAttribute("data-appearance", "bright");
});
test("missing score stays neutral and does not render an invented number", () => {
  render(<EnergySphere value={null} />);
  expect(screen.getByRole("img")).toHaveAccessibleName(/недоступний/);
  expect(screen.getByTestId("energy-sphere")).toHaveAttribute("data-appearance", "neutral");
});
test("low score paints muted red while a zero remains a valid available presentation input", () => {
  render(<EnergySphere value={0} />);
  const sphere = screen.getByTestId("energy-sphere");
  expect(sphere).toHaveAttribute("data-appearance", "low");
  expect(sphere.style.getPropertyValue("--light-rgb")).toBe("215,121,113");
});
