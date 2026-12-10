# Channel agents

Agent definitions and schemas live in `apps/api/app/services/agents.py` and `apps/api/app/schemas/agents.py`. Each run is persisted with its request, validated result, status, and ordered tool steps. Inputs are owner scoped; provider credentials are loaded by the LLM client from encrypted per-user settings or environment configuration. Provider responses are parsed as JSON, validated by the agent's Pydantic model, and retried once. Invalid responses or an unavailable provider use the local deterministic fallback. Local fallback content is identified in the run log.

| Agent | Input | Output | Side effects |
|---|---|---|---|
| Channel strategist | Niche, goal, optional channel stats | 12 monthly goals, weekly themes, measurable KPIs | Persisted agent run |
| Daily planner | Niche, topic, cadence, optional history | Seven dated format/title/hook/outline suggestions with a suggested time | User can run it on demand; Celery beat creates the daily plan at 06:00 Asia/Karachi |
| Script and story | Topic and creative brief | Speakable narration plus scene-by-scene visual prompts | Persisted storyboard |
| AI video producer | Topic and brief | Validated storyboard, then a Celery video task | Scene cards, generated speech, background bed, captions, assembled MP4, private stored output |
| SEO advisor | Topic and audience | Keyword directions, title options, description, hashtags, thumbnail concepts, A/B titles | Persisted recommendations |
| Analytics advisor | Imported YouTube Studio CSV rows | Evidence-limited summary, patterns, metrics, experiments | CSV rows are owner-scoped and persisted |
| Repurposing planner | Source brief and niche | Seven day mixed-format plan | Persisted recommendations |

The AI video path uses configured image and TTS providers when available. Its local fallback produces original graphic cards, espeak-ng narration, a generated music bed, and FFmpeg-burned captions. Fallback audio and imagery are intentionally simple and should be reviewed before publication. OAuth upload scheduling and external notifications are not enabled in this release; the interface provides copy-ready manual publishing content.

When adding an agent, define a request and bounded output model, a provider-neutral system prompt, deterministic fallback that validates through the same output model, redacted tool-step records, owner-scoped persistence, API error behavior, UI review, and tests for both provider failure and valid output. Never persist provider secrets in input or tool logs.
