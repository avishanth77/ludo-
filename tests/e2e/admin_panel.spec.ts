import { expect, test } from '@playwright/test';

test.describe('LODU Admin Panel E2E', () => {
  test('renders admin login screen with validation', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /LODU Admin Console/i })).toBeVisible();
    await expect(page.getByLabel(/Email/i)).toBeVisible();
    await expect(page.getByLabel(/Password/i)).toBeVisible();
    await expect(page.getByRole('button', { name: /Sign In/i })).toBeVisible();
  });

  test('login -> dashboard KPIs -> dice control center workflow', async ({ page }) => {
    const email = process.env.SEED_ADMIN_EMAIL;
    const password = process.env.SEED_ADMIN_PASSWORD;
    test.skip(!email || !password, 'Set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD to run live login E2E.');

    await page.goto('/');
    await page.getByLabel(/Email/i).fill(email!);
    await page.getByLabel(/Password/i).fill(password!);
    await page.getByRole('button', { name: /Sign In/i }).click();

    await expect(page.getByRole('heading', { name: /Dashboard Overview/i })).toBeVisible();
    await expect(page.getByText(/Total Players/i)).toBeVisible();
    await expect(page.getByText(/Controlled Rooms/i)).toBeVisible();

    await page.getByRole('link', { name: /Dice Control/i }).click();
    await expect(page.getByRole('heading', { name: /Select Player/i })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Next Dice Result/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /Send Dice Command/i })).toBeVisible();
  });
});
