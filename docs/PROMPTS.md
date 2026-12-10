# LLM prompts

LLM prompts are maintained in the provider-neutral services layer and must request structured JSON validated by Pydantic schemas. No provider response is trusted as executable input. Candidate clips must be self-contained, use in-bounds timestamps, explain their rationale, and avoid claims about virality guarantees.

## Candidate analysis

Identify self-contained moments with a clear opening, a coherent payoff, and a natural ending. Return a JSON array with `start`, `end`, `virality_score` (0–100), `reason`, `hook_line`, and `topic`. Do not alter transcript wording. Snap boundaries to sentence ends and stay within the source duration.
