"""Answer "ATM / branch near me" chat questions with real nearby locations."""
import re
from typing import Dict, Optional

from services.location_service import LocationService

_PLACE_WORDS = re.compile(r"\b(atms?|branch(es)?|banks?)\b", re.I)
_NEARBY_WORDS = re.compile(r"\b(near|nearby|nearest|closest|around|locate|find|where|my area|my location)\b", re.I)
# Questions about cards, PINs, loans etc. mention "ATM"/"bank" but aren't location requests
_NOT_LOCATION = re.compile(
    r"\b(card|pin|password|loan|balance|account|statement|withdraw\w*|limit|charges?|fees?|"
    r"complaint|block|lost|stolen|upi|cheque|kyc)\b",
    re.I,
)
# "near Abids", "in Andheri East, Mumbai" (but not "near me" / "in my area")
_PLACE_IN_TEXT = re.compile(
    r"\b(?:near|in|at|around)\s+(?!me\b|my\b|here\b|you\b)([a-z0-9][\w\s,.'-]{1,80})$", re.I
)


def is_location_query(query: str) -> bool:
    if _NOT_LOCATION.search(query) or not _PLACE_WORDS.search(query):
        return False
    if _NEARBY_WORDS.search(query):
        return True
    # "atm in Andheri East" / "SBI branch at Koti"
    return bool(re.search(r"\b(atms?|branch(es)?)\b", query, re.I)
                and _PLACE_IN_TEXT.search(query.strip().rstrip("?.! ")))


def _kind(query: str) -> Optional[str]:
    """'ATM', 'BANK' (branches) or None for both."""
    q = query.lower()
    wants_atm = re.search(r"\batms?\b", q)
    wants_branch = re.search(r"\bbranch(es)?\b", q) or re.search(
        r"\b(atms?\s+(or|and|&)\s+banks?|banks?\s+(or|and|&)\s+atms?)\b", q
    )
    if wants_atm and not wants_branch:
        return "ATM"
    if wants_branch and not wants_atm:
        return "BANK"
    return None


def answer_location_query(location_service: LocationService, query: str,
                          bank_name: Optional[str], coords: Optional[Dict]) -> Dict:
    """Build the chat reply. bank_name None means any bank.

    Returns a dict with answer text and needs_location=True when we have no
    location to search around (the frontend then asks the browser for one).
    """
    kind = _kind(query)
    what = {"ATM": "ATMs", "BANK": "branches"}.get(kind, "branches and ATMs")
    bank_label = bank_name or "bank"

    # 1) A place named in the message wins; 2) else the browser's coordinates.
    place_label, lat, lon = None, None, None
    match = _PLACE_IN_TEXT.search(query.strip().rstrip("?.! "))
    if match:
        place = match.group(1).strip()
        geo = location_service.geocode_location(place)
        if not geo:
            return {
                "answer": f"I couldn't find **{place}** on the map. "
                          f"Please try a different area name, e.g. \"{bank_label} ATM near Abids, Hyderabad\".",
                "needs_location": False,
            }
        lat, lon = geo["lat"], geo["lon"]
        place_label = ", ".join(geo["display_name"].split(", ")[:3])
    elif coords and coords.get("lat") is not None and coords.get("lon") is not None:
        lat, lon = float(coords["lat"]), float(coords["lon"])
        place_label = "you"
    else:
        return {
            "answer": f"📍 To find {bank_label} {what} near you, I need your location. "
                      f"Please allow location access when your browser asks, or tell me the area, "
                      f"e.g. \"{bank_label} ATM near Abids, Hyderabad\".",
            "needs_location": True,
        }

    results, radius = location_service.find_bank_locations(lat, lon, bank_name=bank_name, kind=kind, limit=5)

    if results is None:
        return {
            "answer": "The map service is busy right now. Please try again in a moment.",
            "needs_location": False,
        }

    if not results:
        return {
            "answer": f"I couldn't find any {bank_label} {what} within {radius // 1000} km of {place_label}. "
                      f"Try naming a nearby town or area, e.g. \"{bank_label} ATM near Koti, Hyderabad\", "
                      f"or choose **All Banks (General)** to see every bank.",
            "needs_location": False,
        }

    lines = [f"**Nearest {bank_label} {what} near {place_label}**", ""]
    for i, r in enumerate(results, 1):
        name = r["name"]
        if name in ("Unnamed Facility", "ATM") and bank_name:
            name = f"{bank_name} {'ATM' if r['type'] == 'ATM' else 'branch'}"
        lines.append(f"{i}. **{name}** · {'ATM' if r['type'] == 'ATM' else 'Branch'} · {r['distance_km']} km  ")
        details = []
        if r.get("address") and r["address"] != "Address not available":
            details.append(r["address"])
        if r.get("opening_hours"):
            details.append(f"Hours: {r['opening_hours']}")
        if details:
            lines.append(f"   {' · '.join(details)}  ")
        lines.append(f"   [Get directions]({r['maps_url']})")

    return {"answer": "\n".join(lines), "needs_location": False}
