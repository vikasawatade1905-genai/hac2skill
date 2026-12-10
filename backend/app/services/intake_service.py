"""Natural-language multilingual emergency message intake (Gemini + deterministic fallback)."""

import re
from typing import Dict, List
from pydantic import BaseModel

from app.agents.inventory_agent import compute_requirements
from app.core.gemini_client import propose_json
from app.models.schemas import AgentMode, DisasterType, ParsedEmergencyResponse, SeverityLevel

ZONE_KEYWORDS: Dict[str, tuple[str, List[str]]] = {
    "A": ("Yeshwanthpur", ["yeshwanthpur", "yeshwantpur", "tumkur", "mathikere", "ypr", "यशवंतपुर", "ಯಶವಂತಪುರ"]),
    "B": ("Whitefield", ["whitefield", "itpl", "varthur", "hoodi", "kadugodi", "marathahalli", "व्हाइटफील्ड", "ವೈಟ್‌ಫೀಲ್ಡ್", "ವೈಟ್ಫೀಲ್ಡ್"]),
    "C": ("Electronic City", ["electronic city", "hosur", "bommasandra", "neeladri", "इलेक्ट्रॉनिक सिटी", "ಎಲೆಕ್ಟ್ರಾನಿಕ್ ಸಿಟಿ"]),
    "D": ("Hebbal", ["hebbal", "nagavara", "manyata", "yelahanka", "हेब्बाल", "ಹೆಬ್ಬಾಳ"]),
    "E": ("Central Bengaluru", ["central", "mg road", "cubbon", "shivajinagar", "majestic", "koramangala", "बेंगलुरु", "ಬೆಂಗಳೂರು"]),
    "F": ("HITEC City / Madhapur (Hyderabad)", ["hitec", "madhapur", "jubilee hills", "kondapur", "durgam cheruvu", "माधापुर", "మాదాపూర్", "హైటెక్"]),
    "G": ("Gachibowli (Hyderabad)", ["gachibowli", "financial district", "nanakramguda", "hyderabad", "गच्चीबौली", "हैदराबाद", "గచ్చిబౌలి", "హైదరాబాద్"]),
    "H": ("Secunderabad / Begumpet (Hyderabad)", ["secunderabad", "begumpet", "ameerpet", "parade ground", "सिकंदराबाद", "సికింద్రాబాద్", "బేగంపేట"]),
    "I": ("LB Nagar / Musi East (Hyderabad)", ["lb nagar", "uppal", "musi", "dilsukhnagar", "charminar", "एलबी नगर", "ఉప్పల్", "మూసీ"]),
    "J": ("Shamshabad (Hyderabad)", ["shamshabad", "rajendranagar", "rgia", "airport south", "शमशाबाद", "శంషాబాద్"]),
}

DISASTER_KEYWORDS: Dict[DisasterType, List[str]] = {
    DisasterType.FLOOD: ["flood", "water", "submerged", "rain", "waterlogging", "overflow", "बाढ़", "पानी", "ಪ್ರವಾಹ", "ನೀರು", "వరద", "నీరు"],
    DisasterType.FIRE: ["fire", "smoke", "burn", "blaze", "आग", "ಬೆಂಕಿ", "మంట"],
    DisasterType.EARTHQUAKE: ["earthquake", "tremor", "collapsed", "quake", "भूकंप", "ಭೂಕಂಪ", "భూకంపం"],
    DisasterType.CYCLONE: ["cyclone", "storm", "wind", "gale", "तूफान", "ಚಂಡಮಾರುತ", "తుఫాను"],
    DisasterType.LANDSLIDE: ["landslide", "mudslide", "debris", "भूस्खलन", "ಭೂಕುಸಿತ", "కొండచరియలు"],
}

VULNERABLE_KEYWORDS = {
    "children": ["kid", "kids", "child", "children", "baby", "infant", "बच्चे", "ಮಕ್ಕಳು", "పిల్లలు"],
    "elderly": ["elderly", "old", "senior", "बुजुर्ग", "ವೃದ್ಧರು", "వృద్ధులు"],
    "injured": ["injured", "hurt", "bleeding", "medical", "hospital", "घायल", "ಗಾಯ", "గాయపడిన"],
    "pregnant_women": ["pregnant", "maternity", "गर्भवती", "ಗರ್ಭಿಣಿ", "గర్భిణీ"],
}


class GeminiIntakeSchema(BaseModel):
    title: str
    disaster_type: DisasterType
    zone_code: str
    affected_people: int
    severity: SeverityLevel
    vulnerable_groups: List[str]
    reasoning: str


def _detect_language(text: str) -> str:
    """Detect Telugu, Kannada, Hindi, or default English script from Unicode ranges."""
    if any("\u0c00" <= ch <= "\u0c7f" for ch in text):
        return "te"
    if any("\u0c80" <= ch <= "\u0cff" for ch in text):
        return "kn"
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"
    return "en"


def _deterministic_parse(raw_text: str) -> ParsedEmergencyResponse:
    """Extract structured disaster fields via keyword/regex rules when Gemini is offline."""
    lower = raw_text.lower()
    lang = _detect_language(raw_text)

    # Zone detection
    zone_code = "B"
    zone_name = "Whitefield"
    for zc, (zname, kws) in ZONE_KEYWORDS.items():
        if any(k in lower or k in raw_text for k in kws):
            zone_code, zone_name = zc, zname
            break

    # Disaster type
    d_type = DisasterType.FLOOD
    for dt, kws in DISASTER_KEYWORDS.items():
        if any(k in lower or k in raw_text for k in kws):
            d_type = dt
            break

    # People count regex
    nums = re.findall(r"\b(\d{1,5})\b", raw_text)
    affected = 250
    for n in nums:
        val = int(n)
        if 5 <= val <= 100000:
            affected = val
            break

    # Vulnerable groups
    vuln = [
        grp for grp, kws in VULNERABLE_KEYWORDS.items() if any(k in lower or k in raw_text for k in kws)
    ]

    # Severity heuristic
    if any(w in lower for w in ["critical", "urgent", "sos", "trapped", "stuck", "dying", "collapsed", "फंसे", "ಸಿಲುಕಿ"]) or affected >= 400:
        sev = SeverityLevel.CRITICAL if affected >= 450 or "trapped" in lower or "stuck" in lower else SeverityLevel.HIGH
    elif affected >= 150 or vuln:
        sev = SeverityLevel.HIGH
    else:
        sev = SeverityLevel.MEDIUM

    needed = compute_requirements(affected)
    if "blanket" in lower or "cold" in lower:
        needed["blankets"] = max(50, int(affected * 0.5))
    if "medicine" in lower or "hospital" in lower or "injured" in lower:
        needed["emergency_medicines"] = max(20, int(affected * 0.15))

    title = f"{d_type.value} SOS — {zone_name} ({affected} people)"
    return ParsedEmergencyResponse(
        title=title,
        disaster_type=d_type,
        zone_code=zone_code,
        zone_name=zone_name,
        affected_people=affected,
        severity=sev,
        vulnerable_groups=vuln,
        items_requested=needed,
        description=raw_text.strip(),
        language_detected=lang,
        confidence=0.88,
        mode=AgentMode.FALLBACK,
        reasoning=f"Deterministic NLP extraction (lang={lang}): matched Zone {zone_code} ({zone_name}), {d_type.value}, ~{affected} people, vulnerable={vuln}.",
    )


async def parse_emergency_message(raw_text: str) -> ParsedEmergencyResponse:
    """Parse messy English/Hindi/Kannada SOS text using Gemini with deterministic fallback."""
    fallback = _deterministic_parse(raw_text)

    proposal = await propose_json(
        prompt=(
            "Extract structured Bengaluru disaster relief data from this SOS message (may be English, Hindi, or Kannada). "
            "Valid zone_code values: A (Yeshwanthpur), B (Whitefield), C (Electronic City), D (Hebbal), E (Central Bengaluru). "
            "Valid disaster_type: Flood, Earthquake, Fire, Cyclone, Landslide, Other. "
            "Valid severity: LOW, MEDIUM, HIGH, CRITICAL.\n"
            f"Message: {raw_text}\n"
            "Return JSON with keys: title, disaster_type, zone_code, affected_people, severity, vulnerable_groups, reasoning."
        ),
        schema_model=GeminiIntakeSchema,
    )
    if not proposal or proposal.get("zone_code") not in ZONE_KEYWORDS:
        return fallback

    zc = proposal["zone_code"]
    zname = ZONE_KEYWORDS[zc][0]
    affected = max(1, min(500000, int(proposal["affected_people"])))
    needed = compute_requirements(affected)

    return ParsedEmergencyResponse(
        title=proposal["title"],
        disaster_type=DisasterType(proposal["disaster_type"]),
        zone_code=zc,
        zone_name=zname,
        affected_people=affected,
        severity=SeverityLevel(proposal["severity"]),
        vulnerable_groups=proposal.get("vulnerable_groups", []),
        items_requested=needed,
        description=raw_text.strip(),
        language_detected=_detect_language(raw_text),
        confidence=0.94,
        mode=AgentMode.AI,
        reasoning=proposal["reasoning"],
    )
