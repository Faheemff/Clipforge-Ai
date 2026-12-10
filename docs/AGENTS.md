# Channel agents

Each agent run is a persisted record with input, result, status, and ordered tool steps. The API returns a human-readable step log alongside the result. Provider access is selected from environment settings and is never required for local deterministic fallback flows.

- Channel strategist: turns niche, goals, and channel metrics into monthly milestones and weekly themes.
- Daily content planner: proposes a dated post, format, title, hook, outline, and posting window.
- Script and story: produces a structured scene-by-scene script with narration and visual directions.
- Video generation: creates a narrated, captioned video from a script with configured image and speech adapters or local fallback assets.
- SEO: generates keyword directions, title options, descriptions, tags, and thumbnail ideas.
- Analytics: imports YouTube Studio CSV data and ties recommendations to observed metrics.
- Repurposing: expands a source topic into shorts, community posts, and follow-up ideas.

The planner is user-triggered in the local-first release; a daily scheduler is enabled once the deployment is configured to remain running.
