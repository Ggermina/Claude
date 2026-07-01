# Sample outputs

These illustrate the two ends of the confidence spectrum. They are
hand-written examples (not live API calls) to show what the contract
looks like in practice — see `README.md` for how to generate real ones.

## Case 1 — clear evidence, high confidence

Input: `"stripe.com"` (illustrative — evidence text abbreviated)

```json
{
  "company_summary": {
    "what_they_do": "Provides payment processing and financial infrastructure APIs for online businesses.",
    "industry": "Fintech / Payments infrastructure",
    "business_model": "B2B"
  },
  "icp_fit": {
    "verdict": "Fit",
    "matched_criteria": [
      "Industry: Fintech",
      "Sells to other businesses, not consumers",
      "Site shows active growth (recent product announcements, open roles)"
    ],
    "unmatched_criteria": [],
    "unassessable_criteria": [
      "Exact employee headcount not stated on scraped pages"
    ]
  },
  "deal_potential": {
    "estimate": "$50k-250k+ ACV",
    "reasoning": "Published enterprise/'Contact Sales' pricing tier and named large customer logos indicate mid-to-large deal sizes.",
    "signals_used": ["Enterprise pricing tier present", "Named enterprise customer logos"]
  },
  "recommended_next_action": "Fast-track to AE",
  "confidence": {
    "overall": "High",
    "rationale": "Homepage and pricing page directly state product, target customer, and pricing tiers relevant to every ICP criterion."
  },
  "missing_data": ["Exact employee headcount"],
  "insufficient_data": false
}
```

## Case 2 — thin or unreachable site, insufficient data

Input: `"a small local bakery with no real website"`

```json
{
  "company_summary": {
    "what_they_do": null,
    "industry": null,
    "business_model": "unknown"
  },
  "icp_fit": {
    "verdict": "Unknown",
    "matched_criteria": [],
    "unmatched_criteria": [],
    "unassessable_criteria": ["all criteria — insufficient evidence"]
  },
  "deal_potential": {
    "estimate": "Unknown",
    "reasoning": "Not assessed due to insufficient evidence.",
    "signals_used": []
  },
  "recommended_next_action": "Request more information",
  "confidence": {
    "overall": "Low",
    "rationale": "Could not resolve a website for 'a small local bakery with no real website'."
  },
  "missing_data": ["Could not resolve a website for 'a small local bakery with no real website'."],
  "insufficient_data": true
}
```

Note this second case never reaches the LLM at all — the code
short-circuits at the URL-resolution step (see `qualify()` in
`src/lead_qualifier.py`), so "never guess" holds even if the prompt were
somehow bypassed.
