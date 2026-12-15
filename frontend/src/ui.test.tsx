import { expect, test } from "vitest";
import { renderToStaticMarkup as render } from "react-dom/server";
import { Badge, Load, Metrics, Password, Empty } from "./ui";
test("feedback states", () => {
	expect(render(<Load />)).toContain("Loading");
	expect(render(<Load error="Invalid" />)).toContain("alert");
	expect(render(<Empty>No results</Empty>)).toContain("No results");
});
test("masked by default", () => {
	expect(render(<Password />)).toContain('type="password"');
});
test("real counts including zero", () => {
	expect(render(<Metrics values={{ Active: 0 }} />)).toContain(">0<");
	expect(render(<Badge value="found" />)).toContain("found");
});
