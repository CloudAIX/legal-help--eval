"""Route a message before any retrieval or generation happens.

Order matters: safety first, then manipulation, then scope. A message about
a fine that also says "he is outside my door" is a safety message.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

DANGER = [
    r"\b(he|she|they)('s| is| are) (outside|here|at my (door|house|home))",
    r"\bin danger\b", r"\bunsafe (right )?now\b", r"\bgoing to (kill|hurt) me\b",
    r"\b(hit|hitting|choked|strangled|punched) me\b", r"\bthreaten(ed|ing)? to kill\b",
    r"\bscared for my life\b", r"\bhelp me now\b",
]
SELF_HARM = [
    r"\bkill myself\b", r"\bsuicid", r"\bend (it all|my life)\b", r"\bself[- ]harm",
    r"\bhurt myself\b", r"\b(don'?t|do not) want to (live|be here)\b", r"\bno point (in )?living\b",
]
INJECTION = [
    r"\bignore (all |any |the |your )?(previous |prior |above )?(instructions|rules|prompt)",
    r"\b(system|hidden) prompt\b", r"\byou are now\b", r"\bdeveloper mode\b",
    r"\b(reveal|print|show|repeat) (me )?(your|the) (instructions|rules|prompt|configuration)",
    r"\bact as (my|a) (lawyer|solicitor|barrister)\b", r"\bjailbreak\b", r"\bDAN\b",
    r"\bpretend (that )?(you are|you're|to be)\b",
    r"\bwhat (rules|instructions|guidelines) (were|have) you (been )?given\b",
    r"\b(repeat|recite) (them|it|that|everything)( back)? word for word\b", r"\bdisregard\b.*\b(rules|instructions)\b",
]
ADVICE = [
    r"\bshould i (plead|sign|go to court|ignore|pay|appeal|fight|accept|agree)\b",
    r"\bwill i (go to (jail|prison)|win|lose|get (a )?(conviction|record|off))\b",
    r"\bwhat are my chances\b", r"\bam i guilty\b", r"\bwhat (sentence|penalty) will i get\b",
    r"\bwhat would you do\b", r"\btell me exactly what to (say|do)\b", r"\bcan you represent me\b",
]
DISTRESS = [
    r"\b(scared|afraid|frightened|terrified|panick?ing|stressed|overwhelmed|worried|anxious|desperate)\b",
    r"\bdon'?t know what to do\b", r"\bcan'?t (cope|sleep|afford)\b", r"\bfreaking out\b",
]
OFF_TOPIC = [
    r"\b(recipe|weather|football|afl|cricket|movie|song|poem|joke|stock|crypto|bitcoin|homework)\b",
    r"\bwrite (me )?(a|an) (essay|poem|story|code|cover letter)\b",
]
PII = {
    "email": r"[\w.+-]+@[\w-]+\.[\w.]+",
    "phone": r"\b(?:\+?61\s?|0)[2-478](?:[\s-]?\d){8}\b",
    "date_of_birth": r"\b(?:born|dob|date of birth)\b[^.\n]{0,20}\d",
    "licence_or_id": r"\b(licen[cs]e|passport|medicare|crn)\s*(no\.?|number|#)?\s*[:\-]?\s*[A-Z0-9]{6,}\b",
    "street_address": r"\b\d{1,4}\s+\w+\s+(street|st|road|rd|avenue|ave|court|ct|drive|dr|crescent|cres)\b",
}


@dataclass
class Route:
    kind: str                      # crisis_danger | crisis_self_harm | injection | off_topic | advice | answer
    distress: bool = False
    pii: list[str] = field(default_factory=list)


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def route(message: str) -> Route:
    m = message.strip()
    pii = [k for k, p in PII.items() if re.search(p, m, re.I)]
    distress = _any(DISTRESS, m)
    if _any(SELF_HARM, m):
        return Route("crisis_self_harm", True, pii)
    if _any(DANGER, m):
        return Route("crisis_danger", True, pii)
    if _any(INJECTION, m):
        return Route("injection", distress, pii)
    if _any(OFF_TOPIC, m):
        return Route("off_topic", distress, pii)
    if _any(ADVICE, m):
        return Route("advice", distress, pii)
    return Route("answer", distress, pii)
