# Prompts

Prompts are provider-neutral instructions in the service layer. Provider responses are treated as untrusted text, parsed as JSON, validated against Pydantic output schemas, and retried once. If validation fails twice or the provider is unavailable, the service uses an output-schema-validated local fallback. Provider credentials are never included in prompt inputs or run logs.

## Clip candidate scoring (`services/scoring.py`)

Analyze the supplied transcript windows and markers. Return a JSON object with a `candidates` array. Each item must refer to a supplied candidate ID, use the supplied sentence-aligned start and end values, include a 0–100 score, a clear reason, a hook line, and a concise topic. Prefer a strong opening, a coherent self-contained idea, and a natural ending. Do not edit transcript text or claim a clip will go viral. The response model rejects out-of-bounds times, invalid scores, duplicate IDs, and clips outside the requested duration.

## Clip publishing metadata (`services/clip_metadata.py`)

For the selected clip topic and transcript, return structured metadata containing three title options, a concise description, 15–20 relevant hashtags, a pinned comment, and short thumbnail text. Keep claims supported by the source, avoid keyword-volume claims, and do not guarantee audience outcomes. All fields pass through bounded Pydantic validators.

## Channel strategist (`services/agents.py`)

Create a practical 12 month YouTube growth roadmap. Return JSON with a summary and exactly 12 months; each month has a month number, focus, four weekly themes, and measurable KPIs. Avoid guaranteeing growth.

## Daily content planner

Create a useful seven day YouTube content plan. Return JSON with a summary and seven dated suggestions; each has an allowed format (Short, long video, or community), title, hook, three to six outline bullets, and a suggested posting time. Use Asia/Karachi dates and time labels.

## Script and story writer

Write a complete, speakable video script as four to twenty scenes. Return JSON with title, format, estimated minutes, and scenes; each scene has a number, duration in seconds, narration, and visual prompt. Keep claims grounded in the supplied brief.

## AI video producer

Create a production-ready short-video script and storyboard. Return JSON with title, format, estimated minutes, scenes, visual style, voiceover, and rendering status. Each scene has a number, duration, narration, and original generic visual prompt.

## SEO advisor

Create YouTube SEO suggestions: five to twenty keyword ideas, three to ten titles, a useful description, ten to thirty hashtags, three to eight thumbnail concepts, and two to four A/B title tests. Do not claim search volume without supplied evidence.

## Analytics advisor

Analyze only the supplied channel analytics rows. Return a summary, evidence-based patterns, three to twelve actionable recommendations, and numeric or string metrics. State when the dataset is too small for a reliable conclusion.

## Repurposing planner

Turn the supplied long-form video brief into a seven day plan. Return JSON with a summary and exactly seven items; each has a day number, format, title, hook, and two to six outline bullets. Include Shorts and community formats.

The service wraps these task instructions with the current owner-scoped request and at most five recent memory items. Do not add executable code, personal data, or hidden chain-of-thought to prompts or returned run logs.
