import { type Page } from '@playwright/test';

/** Network lifecycle qualification stays loopback-only. Missing external art
 * remains a rendering limitation, never permission to contact a live service. */
export async function blockExternalBrowserRequests(page: Page): Promise<void> {
  // A RegExp is matched in Playwright's driver. A function matcher or catch-all
  // route sends even permitted unload/keepalive traffic back through test code.
  await page
    .context()
    .route(
      /^https?:\/\/(?!(?:[^/?#]*@)?(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?(?:[/?#]|$))/i,
      (route) => route.abort('blockedbyclient'),
    );
}
