# AI Lead Qualifier

A minimal, demo-ready AI lead qualifier for Revenue Operations. Give it a
company name or website; it tells you what the company does, whether it
fits your Ideal Customer Profile (ICP), roughly how big the deal could be,
what to do next, and how confident it actually is — **without guessing**.

## Why it's built this way

The one hard requirement in the brief is "never guess when information is
insufficient." That constraint drives every design decision here:

- The model is only ever shown evidence collected in this run (scraped
  page text), never asked to recall the company from its own training
  data. Training data goes stale and can't be cited or audited.
- If the evidence-gathering step fails (no site found, page unreachable,
  content too thin), the code **short-circuits before calling the LLM**
  and returns a canned "insufficient data" result. This isn't a prompt
  instruction the model could ignore — it's a guarantee enforced in code.
- The output schema forces the model to name what's missing (`missing_data`)
  whenever confidence is below High, so "I don't know" is a structured,
  machine-readable outcome instead of a vague hedge buried in prose.

## Workflow

```
company name or URL
        │
        ▼
1. Resolve URL ──────────────► not found ──► return: insufficient_data (no LLM call)
        │ found
        ▼
2. Collect evidence (homepage, /about, /pricing — best effort, capped)
        │
        ▼
   evidence too thin? ───────► yes ─────────► return: insufficient_data (no LLM call)
        │ no
        ▼
3. Single LLM call (Claude) with:
     - system prompt (rules + JSON schema)      -> prompts/system_prompt.md
     - ICP definition                            -> config/icp_profile.json
     - collected evidence text
        │
        ▼
4. Validate JSON response against schema (code, not the model)
        │
        ▼
5. Output: company_summary, icp_fit, deal_potential,
           recommended_next_action, confidence, missing_data
        │
        ▼
   hand off to CRM / Slack / spreadsheet (downstream automation)
```

Steps 1–2 and 4 are plain code, not LLM calls — they're the guardrails that
make "never guess" enforceable rather than aspirational. Step 3 is the one
LLM call in the whole pipeline (kept to one call for speed and cost, since
this needs to run in well under an hour end-to-end, repeatedly, in
production).

## Files

| File | Purpose |
|---|---|
| `prompts/system_prompt.md` | The qualifier prompt — the core deliverable. Paste into Claude/an agent node as-is. |
| `config/icp_profile.json` | Example ICP definition. Swap this per business without touching the prompt. |
| `src/lead_qualifier.py` | Reference implementation: resolves the company, scrapes evidence, calls Claude, validates output. |
| `examples/sample_outputs.md` | What a high-confidence result and an insufficient-data result look like. |

## Output schema (contract)

```json
{
  "company_summary": {
    "what_they_do": "string, grounded in evidence, or null",
    "industry": "string or null",
    "business_model": "B2B | B2C | B2B2C | unknown"
  },
  "icp_fit": {
    "verdict": "Fit | Partial Fit | No Fit | Unknown",
    "matched_criteria": ["..."],
    "unmatched_criteria": ["..."],
    "unassessable_criteria": ["criteria the evidence couldn't confirm either way"]
  },
  "deal_potential": {
    "estimate": "string range, e.g. '$15k-40k ACV', or 'Unknown'",
    "reasoning": "string citing which evidence drove the estimate",
    "signals_used": ["..."]
  },
  "recommended_next_action": "Fast-track to AE | Add to nurture sequence | Request more information | Disqualify",
  "confidence": {
    "overall": "High | Medium | Low",
    "rationale": "string"
  },
  "missing_data": ["fields the model could not confirm from evidence, empty if none"],
  "insufficient_data": false
}
```

When `insufficient_data` is `true` (set by code before the LLM is even
called, or by the model when evidence contradicts itself), every other
field is minimal/null, `recommended_next_action` is always
`"Request more information"`, and `confidence.overall` is always `"Low"`.

## Running the reference script

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...
python src/lead_qualifier.py "acme.com"
python src/lead_qualifier.py "Acme Corp"
```

## What I'd add next (out of scope for the one-hour build)

- Swap the best-effort DuckDuckGo lookup for a proper search API (or
  Clearbit/Crunchbase enrichment) for firmographic data beyond what a
  company's own site discloses.
- Cache scraped evidence per domain (TTL a few days) to avoid re-scraping
  on repeat qualification runs.
- Batch mode + CRM webhook output (HubSpot/Salesforce custom fields) so
  this drops straight into an existing RevOps pipeline.
