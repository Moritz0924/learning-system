import { expect, test } from "@playwright/test";


test("invitation registration sends the fragment token without leaving it in the address bar", async ({ page }) => {
  await page.route("**/api/auth/refresh", route => route.fulfill({ status: 401, json: { detail: { code: "auth.invalid_refresh_token" } } }));
  await page.route("**/api/auth/registration-policy", route => route.fulfill({ json: { public_registration_enabled: false } }));
  let submitted: Record<string, string> | undefined;
  await page.route("**/api/auth/register", route => {
    submitted = route.request().postDataJSON();
    return route.fulfill({
      status: 201,
      json: {
        access_token: "test-access-token",
        user: { id: "invited-user", email: "invited@example.com", display_name: "Invited", role: "learner", status: "active" },
      },
    });
  });

  await page.goto("/register#invite=one-time-token");
  await expect(page).toHaveURL(/\/register$/);
  await expect(page.getByTestId("register-submit")).toBeEnabled();
  await page.getByTestId("register-name").fill("Invited");
  await page.getByTestId("register-email").fill("invited@example.com");
  await page.getByTestId("register-password").fill("correct horse battery staple");
  await page.getByTestId("register-submit").click();
  await expect.poll(() => submitted?.invite_token).toBe("one-time-token");
});


test("an invitation activates an already open registration page", async ({ page }) => {
  await page.route("**/api/auth/refresh", route => route.fulfill({ status: 401, json: { detail: { code: "auth.invalid_refresh_token" } } }));
  await page.route("**/api/auth/registration-policy", route => route.fulfill({ json: { public_registration_enabled: false } }));
  await page.goto("/register");
  await expect(page.getByRole("status")).toBeVisible();
  await expect(page.getByTestId("register-submit")).toBeDisabled();

  await page.goto("/register#invite=one-time-token");

  await expect(page).toHaveURL(/\/register$/);
  await expect(page.getByTestId("register-submit")).toBeEnabled();
});


test("closed registration hides the public sign-up link", async ({ page }) => {
  await page.route("**/api/auth/refresh", route => route.fulfill({ status: 401, json: { detail: { code: "auth.invalid_refresh_token" } } }));
  await page.route("**/api/auth/registration-policy", route => route.fulfill({ json: { public_registration_enabled: false } }));
  await page.goto("/login");
  await expect(page.locator('a[href="/register"]')).toHaveCount(0);
});
