import { expect, test } from "@playwright/test";

test("create, review, render, and download a selected short", async ({ page }) => {
  let rendered = false;

  await page.route("**/api/v1/auth/me", (route) =>
    route.fulfill({ json: { id: "local-user", username: "studio_owner" } }),
  );
  await page.route("**/api/v1/system/check", (route) =>
    route.fulfill({
      json: {
        status: "ready",
        checks: {
          storage: { bytes: 0, objects: 0 },
          disk: { used_bytes: 0, total_bytes: 1_000_000 },
        },
      },
    }),
  );
  await page.route("**/api/v1/settings", (route) =>
    route.fulfill({
      json: {
        default_quality: 1080,
        default_niche: "creator education",
        caption_style: "word_highlight",
        caption_font: "DejaVu Sans",
        caption_color: "#FFFFFF",
        caption_position: "bottom",
        brand_kit: {},
        provider_keys: {},
      },
    }),
  );
  await page.route("**/api/v1/videos/metadata", (route) =>
    route.fulfill({
      json: {
        url: "https://www.youtube.com/watch?v=abcdefghijk",
        video_id: "abcdefghijk",
        title: "Sample creator interview",
        channel: "ClipForge sample",
        duration_seconds: 600,
        thumbnail_url: null,
        formats: [
          {
            format_id: "18",
            width: 1280,
            height: 720,
            extension: "mp4",
            fps: 30,
            dynamic_range: "SDR",
            hdr: false,
            has_audio: true,
          },
        ],
        available_heights: [720],
        max_height: 720,
        hdr_available: false,
      },
    }),
  );
  await page.route("**/api/v1/jobs", async (route) => {
    if (route.request().method() === "POST") {
      await route.fulfill({ status: 202, json: { id: "job-demo" } });
      return;
    }
    await route.continue();
  });
  await page.route("**/api/v1/jobs/job-demo", (route) =>
    route.fulfill({
      json: {
        id: "job-demo",
        title: "Sample creator interview",
        channel: "ClipForge sample",
        duration_seconds: 600,
        options: { aspect_ratio: "9:16" },
        status: rendered ? "ready" : "suggestions",
        progress: rendered ? 100 : 72,
        eta_seconds: null,
        error_code: null,
        error_message: null,
        created_at: "2026-12-10T00:00:00Z",
      },
    }),
  );
  await page.route("**/api/v1/jobs/job-demo/clips", (route) =>
    route.fulfill({
      json: [
        {
          id: "clip-demo",
          rank: 1,
          start_seconds: 30,
          end_seconds: 60,
          source_start_seconds: 30,
          source_end_seconds: 60,
          score: 87,
          reason: "A clear setup and useful payoff make this moment self-contained.",
          hook_line: "Here is the small change that helped most.",
          topic: "Creator workflow",
          selected: true,
          preview_url: null,
          rendered_url: rendered ? "/api/v1/clips/clip-demo/download" : null,
          metadata_json: {},
        },
      ],
    }),
  );
  await page.route("**/api/v1/jobs/job-demo/events", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/v1/jobs/job-demo/render", async (route) => {
    rendered = true;
    await route.fulfill({ status: 202, json: { id: "job-demo", status: "rendering" } });
  });
  await page.route("**/api/v1/jobs/job-demo/download.zip", (route) =>
    route.fulfill({
      status: 200,
      headers: {
        "content-type": "application/zip",
        "content-disposition": 'attachment; filename="clipforge-demo.zip"',
      },
      body: Buffer.from("PK\\u0003\\u0004sample"),
    }),
  );

  await page.goto("/create");
  await page.getByLabel("YouTube video link").fill("https://youtu.be/abcdefghijk");
  await page.getByRole("button", { name: "Fetch video details" }).click();
  await expect(page.getByText("Sample creator interview")).toBeVisible();
  await page.getByLabel("I own this video or have permission to use it").check();
  await page.getByRole("button", { name: "Analyze this video" }).click();
  await expect(page).toHaveURL(/\/jobs\/job-demo$/);
  await expect(page.getByRole("heading", { name: "Choose your moments" })).toBeVisible();
  await expect(page.getByText("Here is the small change that helped most.")).toBeVisible();
  await page.getByRole("button", { name: "Generate 1 clips" }).click();
  await expect(page.getByText("Your clips are ready")).toBeVisible();

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download all ZIP" }).click();
  const completedDownload = await download;
  expect(completedDownload.suggestedFilename()).toBe("clipforge-demo.zip");
});
