import { test, expect, type Page } from "@playwright/test";
import { randomBytes } from "node:crypto";
test.use({
	channel: "chrome",
	viewport: { width: 1366, height: 900 },
	trace: "off",
	screenshot: "off",
});
const base = process.env.E2E_URL;
if (!base?.match(/^http:\/\/127\.0\.0\.1:\d+$/) || !process.env.E2E_SETUP)
	throw Error("Use tests/browser.py");
const url = `${base}/app/#/`;
const password = randomBytes(24).toString("hex");
const click = (p: Page, name: string) =>
	p.getByRole("button", { name, exact: true }).click();
async function register(p: Page, name: string, admin = false) {
	p.on("dialog", (d) => d.accept());
	await p.goto(url + (admin ? "admin-register" : "register"));
	if (admin) {
		await p.locator("#setup_key").fill(String(process.env.E2E_SETUP));
		await p.getByLabel("Username").fill(name);
	} else {
		await p
			.getByLabel("Full name")
			.fill(name === "River" ? "River Ellis" : name);
		await p.getByLabel("Campus email").fill(`${name}@example.invalid`);
		await p.locator("#password").fill(password.slice(0, 5));
		await click(p, "Create account");
		await expect(p.getByRole("alert")).toContainText("12");
	}
	await p.locator("#password").fill(password);
	await click(p, "Create account");
	await expect(
		p.getByRole("heading", {
			name: admin ? "Administrator sign in" : "Welcome back",
		}),
	).toBeVisible();
	if (admin) await p.getByLabel("Username").fill(name);
	await p.locator("#password").fill(password);
	await click(p, "Sign in");
	await expect(p.locator("header")).toContainText(name);
}
async function listing(p: Page, type: string, title: string) {
	await p.goto(`${url}report`);
	await click(p, `I ${type} something`);
	await p.getByLabel("Item title").fill(title);
	await p.locator("[name=location]").selectOption("Buley Library");
	await p.locator("[name=category]").selectOption("Books");
	await p.locator("[name=date_found]").fill("2025-04-07");
	await p.locator("textarea").fill("A blue hardcover with a ribbon bookmark.");
	if (type === "found") {
		// Build a synthetic notebook image without accessing the camera or local files.
		const buffer = Buffer.from(
			await p.evaluate(() => {
				const canvas = document.createElement("canvas");
				canvas.width = 640;
				canvas.height = 360;
				const c = canvas.getContext("2d");
				if (!c) throw Error("Canvas unavailable");
				c.fillStyle = "#f5e2c9";
				c.fillRect(0, 0, 640, 360);
				c.translate(320, 180);
				c.rotate(-0.27);
				c.shadowColor = "#694d3855";
				c.shadowBlur = 16;
				c.shadowOffsetY = 14;
				c.fillStyle = "#244560";
				c.beginPath();
				c.roundRect(-108, -138, 216, 276, 14);
				c.fill();
				c.shadowColor = "transparent";
				c.fillStyle = "#fffaf1";
				c.fillRect(-99, 113, 198, 16);
				c.fillStyle = "#3874a5";
				c.beginPath();
				c.roundRect(-108, -144, 216, 262, 12);
				c.fill();
				c.fillStyle = "#e2edfa";
				c.fillRect(-60, -78, 115, 48);
				c.fillStyle = "#204468";
				c.fillRect(-93, -144, 6, 262);
				c.fillStyle = "#ffa14c";
				c.fillRect(56, 120, 18, 39);
				return canvas.toDataURL().split(",")[1];
			}),
			"base64",
		);
		await p
			.locator("input[type=file]")
			.setInputFiles({ name: "example.png", mimeType: "image/png", buffer });
	}
	await click(p, "Save listing");
	await expect(p.getByText("Listing saved.")).toBeVisible();
	if (type === "found")
		await expect(p.locator(".photo img")).toHaveJSProperty("naturalWidth", 640);
}
test("student to administrator workflow", async ({ page: p, browser }) => {
	test.setTimeout(85000);
	await p.goto(`${url}mine`);
	await expect(p).toHaveURL(/login$/);
	await p.evaluate(() => document.fonts.ready);
	await p.screenshot({ path: "test-results/login.png" });
	await p.keyboard.press("Tab");
	await expect(p.locator("[name=email]")).toBeFocused();
	expect(
		(await p.request.post(`${base}/api/login`, { data: {} })).status(),
	).toBe(400);
	await register(p, "River");
	await listing(p, "lost", "Atlas");
	await listing(p, "found", "Notebook");
	await p.goto(`${url}browse`);
	await p.getByLabel("Search items").fill("Atlas");
	await click(p, "Search");
	await click(p, "lost");
	await expect(p.locator(".card")).toHaveCount(1);
	await p.locator(".card").click();
	await p.getByText("Edit listing").click();
	await p.getByLabel("Item title").fill("World atlas");
	await click(p, "Save listing");
	await expect(p.getByRole("heading", { name: "World atlas" })).toBeVisible();
	await p.goto(url);
	await expect(p.locator(".card")).toHaveCount(2);
	await p.screenshot({ path: "test-results/dashboard.png", fullPage: true });
	await p.setViewportSize({ width: 390, height: 844 });
	expect(
		await p.evaluate(() => document.documentElement.scrollWidth),
	).toBeLessThanOrEqual(390);
	await expect(p.locator("header span:visible")).toHaveText("SCSU");
	await expect(p.locator(".hero")).toHaveCount(1);
	await expect(p.locator(".metrics")).toHaveCount(1);
	await expect(p.locator(".card h3")).toHaveText(["Notebook", "World atlas"]);
	await expect(p.locator(".card").first()).toContainText("Apr 7, 2025");
	await p.screenshot({ path: "test-results/mobile.png", fullPage: true });
	await click(p, "Navigation");
	await expect(p.locator("nav a").first()).toBeFocused();
	await p.keyboard.press("Escape");
	await expect(p.getByRole("button", { name: "Navigation" })).toBeFocused();
	await click(p, "Navigation");
	await p.getByText("My profile", { exact: true }).click();
	const save = p.getByRole("button", { name: "Save Changes" });
	await expect(save).toBeDisabled();
	await expect(p.getByText("Member since")).toBeVisible();
	await expect(p.locator(".identity strong")).toHaveText("RE");
	expect(
		await p.evaluate(() => document.documentElement.scrollWidth),
	).toBeLessThanOrEqual(390);
	await p.screenshot({
		path: "test-results/profile-mobile.png",
		fullPage: true,
	});
	await p.setViewportSize({ width: 1366, height: 900 });
	await p.mouse.move(0, 0);
	await p.screenshot({ path: "test-results/profile.png", fullPage: true });
	await p.getByLabel("Pronouns").fill("they/them");
	await p.getByLabel("Nickname").fill("Sky");
	await save.click();
	await expect(p.getByText("Profile saved.")).toBeVisible();
	await p.reload();
	await expect(p.getByLabel("Nickname")).toHaveValue("Sky");
	await expect(p.getByLabel("Pronouns")).toHaveValue("they/them");
	await expect(save).toBeDisabled();
	await p.setViewportSize({ width: 390, height: 844 });
	await p.goto(`${url}help`);
	await click(p, "5 stars");
	await click(p, "Send feedback");
	await expect(p.getByText("Thank you for your feedback.")).toBeVisible();
	const b = await browser.newPage();
	await register(b, "Robin");
	await b.goto(`${url}item/1`);
	await expect(b.getByText("I found this item")).toBeVisible();
	await b.goto(`${url}item/2`);
	await b.getByText("Contact poster").click();
	await b
		.getByRole("textbox", { name: "Message", exact: true })
		.fill("Is this still available?");
	await click(b, "Send");
	await expect(b.locator(".bubble")).toHaveCount(1);
	await p.goto(`${url}messages`);
	await p.getByText("Robin", { exact: true }).click();
	await expect(p.locator(".bubble")).toContainText("still available");
	await p.getByText("← Conversations").click();
	await b.goto(`${url}item/2`);
	await b.getByText("Report listing").click();
	await b.locator("select").selectOption("False Claim");
	await click(b, "Submit report");
	await expect(b.getByText("Report submitted.")).toBeVisible();
	await click(b, "Request my item");
	await expect(b.getByText("Request sent.")).toBeVisible();
	await p.goto(`${url}claims`);
	await click(p, "Approve");
	await expect(p.locator(".badge")).toHaveText("approved");
	await p.goto(`${url}item/1`);
	await click(p, "Delete listing");
	await expect(p).toHaveURL(/mine$/);
	const admin = await browser.newPage();
	await register(admin, "Moderator", true);
	await expect(admin.locator("tbody")).toContainText("Notebook");
	await expect(admin.locator("nav a.active")).toHaveCSS(
		"color",
		"rgb(255, 255, 255)",
	);
	await admin.screenshot({ path: "test-results/admin.png", fullPage: true });
	await admin.goto(`${url}admin/reports`);
	await expect(admin.locator("tbody")).toContainText("False Claim");
	await admin.goto(`${url}admin/feedback`);
	await expect(admin.locator("tbody")).toContainText("5/5");
	await admin.goto(`${url}admin/users`);
	await admin
		.locator("tr")
		.filter({ hasText: "Robin" })
		.getByText("Ban", { exact: true })
		.click();
	await expect(admin.getByText("Unban")).toBeVisible();
	await b.reload();
	await expect(b).toHaveURL(/login$/);
	await click(admin, "Unban");
	await admin.goto(`${url}admin/listings`);
	await click(admin, "Reopen");
	await expect(admin.getByText("Mark claimed")).toBeVisible();
	await click(admin, "Sign out");
	await expect(admin).toHaveURL(/admin-login$/);
	await p.goto(`${url}profile`);
	await p.getByText("Change password", { exact: true }).click();
	const replacement = randomBytes(24).toString("hex");
	await p.locator("#current_password").fill(password);
	await p.locator("#new_password").fill(replacement);
	await p.locator("#confirmation").fill(replacement);
	await click(p, "Update password");
	await expect(p.getByText("Password updated. Sign in again.")).toBeVisible();
	await b.close();
	await admin.close();
});

test("tablet pagination, error recovery and student logout", async ({
	page,
}) => {
	await page.setViewportSize({ width: 820, height: 900 });
	await register(page, "Lane");
	const result = await page.evaluate(async () => {
		const { csrf_token } = await (await fetch("/api/csrf")).json();
		for (let i = 0; i < 13; i++) {
			const r = await fetch("/api/listings", {
				method: "POST",
				headers: {
					"Content-Type": "application/json",
					"X-CSRFToken": csrf_token,
				},
				body: JSON.stringify({
					title: `Science volume ${i}`,
					description: "Green cover",
					listing_type: "lost",
					color: "Green",
					category: "Books",
					location: "Buley Library",
					date_found: "2025-03-12",
				}),
			});
			if (!r.ok) return r.status;
		}
		return 200;
	});
	expect(result).toBe(200);
	await page.goto(`${url}browse`);
	await page.getByLabel("Search items").fill("Science volume");
	await page.locator("[name=category]").selectOption("Books");
	await page.locator("[name=color]").fill("green");
	await click(page, "lost");
	await expect(page.locator(".card")).toHaveCount(12);
	await page.getByText("Next", { exact: true }).click();
	await expect(page.locator(".card")).toHaveCount(1);
	await expect(page.getByLabel("Search items")).toHaveValue("Science volume");
	await expect(page.locator("[name=color]")).toHaveValue("green");
	expect(
		await page.evaluate(() => document.documentElement.scrollWidth),
	).toBeLessThanOrEqual(820);
	await page.goto(`${url}browse?status=unknown`);
	await expect(page.getByRole("alert")).toBeVisible();
	await click(page, "Clear filters");
	await expect(page.locator(".card").first()).toBeVisible();
	await click(page, "Sign out");
	await expect(page).toHaveURL(/login$/);
	await page.getByText("Forgot password?").click();
	await expect(
		page.getByRole("heading", { name: "Forgot your password?" }),
	).toBeVisible();
	await page.getByLabel("Campus email").fill("nonexistent@example.invalid");
	await click(page, "Request code");
	await page.getByLabel("Recovery code").fill("000000");
	await click(page, "Verify code");
	await expect(page.getByRole("alert")).toContainText("Invalid");
});
