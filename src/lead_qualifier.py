#!/usr/bin/env python3
"""
AI Lead Qualifier — reference implementation.

Usage:
    python src/lead_qualifier.py "acme.com"
    python src/lead_qualifier.py "Acme Corp"

Requires ANTHROPIC_API_KEY in the environment. See README.md for the
full workflow this implements.
"""

import json
import os
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

REPO_ROOT = Path(__file__).resolve().parent.parent
SYSTEM_PROMPT = (REPO_ROOT / "prompts" / "system_prompt.md").read_text()
ICP_PROFILE = json.loads((REPO_ROOT / "config" / "icp_profile.json").read_text())

MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5")
PAGES_TO_TRY = ["", "/about", "/about-us", "/pricing"]
MAX_CHARS_PER_PAGE = 3000
MAX_TOTAL_CHARS = 8000
MIN_EVIDENCE_CHARS = 200  # below this, evidence is treated as too thin to assess
REQUEST_TIMEOUT_SECS = 8
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LeadQualifierBot/1.0)"}


def insufficient_data_response(reason: str) -> dict:
    return {
        "company_summary": {
            "what_they_do": None,
            "industry": None,
            "business_model": "unknown",
        },
        "icp_fit": {
            "verdict": "Unknown",
            "matched_criteria": [],
            "unmatched_criteria": [],
            "unassessable_criteria": ["all criteria — insufficient evidence"],
        },
        "deal_potential": {
            "estimate": "Unknown",
            "reasoning": "Not assessed due to insufficient evidence.",
            "signals_used": [],
        },
        "recommended_next_action": "Request more information",
        "confidence": {
            "overall": "Low",
            "rationale": reason,
        },
        "missing_data": [reason],
        "insufficient_data": True,
    }


def looks_like_url(text: str) -> bool:
    text = text.strip()
    return bool(re.match(r"^(https?://)?[\w.-]+\.[a-zA-Z]{2,}(/.*)?$", text)) and " " not in text


def normalize_url(text: str) -> str:
    text = text.strip()
    if not text.startswith("http"):
        text = "https://" + text
    return text


def resolve_company_url(company_input: str) -> str | None:
    """Best-effort resolution of a bare company name to a website.

    If this can't confidently find a site, it returns None rather than
    guessing at a domain — the caller then returns insufficient_data.
    """
    if looks_like_url(company_input):
        return normalize_url(company_input)

    try:
        resp = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": company_input + " official website"},
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT_SECS,
        )
        resp.raise_for_status()
    except requests.RequestException:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    for link in soup.select("a.result__a"):
        href = link.get("href", "")
        match = re.search(r"uddg=([^&]+)", href)
        candidate = requests.utils.unquote(match.group(1)) if match else href
        if candidate.startswith("http"):
            return candidate
    return None


def fetch_evidence(base_url: str) -> str | None:
    """Scrape a small, capped set of pages. Returns None if the site is
    unreachable or the combined text is too thin to qualify against."""
    collected = []
    total_len = 0

    for path in PAGES_TO_TRY:
        if total_len >= MAX_TOTAL_CHARS:
            break
        url = base_url.rstrip("/") + path
        try:
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT_SECS)
        except requests.RequestException:
            continue
        if resp.status_code != 200:
            continue

        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        text = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
        if not text:
            continue

        text = text[:MAX_CHARS_PER_PAGE]
        collected.append(f"--- {url} ---\n{text}")
        total_len += len(text)

    if not collected:
        return None

    evidence = "\n\n".join(collected)
    if len(evidence) < MIN_EVIDENCE_CHARS:
        return None
    return evidence


def call_claude(company_input: str, evidence: str) -> dict:
    import anthropic

    client = anthropic.Anthropic()
    user_message = (
        f"ICP definition:\n{json.dumps(ICP_PROFILE, indent=2)}\n\n"
        f"Company being qualified (as given by the user): {company_input}\n\n"
        f"Evidence collected from the company's website:\n{evidence}"
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )
    raw_text = response.content[0].text

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        return insufficient_data_response(
            "Model response was not valid JSON; treating as insufficient data rather than guessing."
        )


def qualify(company_input: str) -> dict:
    url = resolve_company_url(company_input)
    if url is None:
        return insufficient_data_response(
            f"Could not resolve a website for '{company_input}'."
        )

    evidence = fetch_evidence(url)
    if evidence is None:
        return insufficient_data_response(
            f"Website at '{url}' was unreachable or its content was too thin to assess."
        )

    return call_claude(company_input, evidence)


def main():
    if len(sys.argv) != 2:
        print("Usage: python src/lead_qualifier.py \"<company name or website>\"")
        sys.exit(1)

    result = qualify(sys.argv[1])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
