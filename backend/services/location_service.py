import requests
import time
from typing import List, Dict, Optional
import traceback


class LocationService:
    def __init__(self):
        self.nominatim_url = "https://nominatim.openstreetmap.org/search"
        self.overpass_url = "https://overpass-api.de/api/interpreter"
        self.headers = {"User-Agent": "BankingChatbot/1.0"}
        print("✓ LocationService initialized")
    
    def geocode_location(self, location: str) -> Optional[Dict]:
        """Convert location string to coordinates"""
        try:
            print(f"[GEOCODE] Searching for: {location}")
            time.sleep(1)  # Rate limiting for Nominatim
            
            params = {
                "q": location,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": 1
            }
            
            response = requests.get(
                self.nominatim_url, 
                params=params, 
                headers=self.headers,
                timeout=10
            )
            
            print(f"[GEOCODE] Response status: {response.status_code}")
            
            if response.status_code != 200:
                print(f"[GEOCODE] Error: Status {response.status_code}")
                print(f"[GEOCODE] Response: {response.text[:200]}")
                return None
            
            data = response.json()
            print(f"[GEOCODE] Results found: {len(data)}")
            
            if not data:
                print("[GEOCODE] No results found")
                return None
            
            result = {
                "lat": float(data[0]["lat"]),
                "lon": float(data[0]["lon"]),
                "display_name": data[0].get("display_name", location)
            }
            
            print(f"[GEOCODE] Success: lat={result['lat']}, lon={result['lon']}")
            return result
            
        except requests.exceptions.Timeout:
            print("[GEOCODE] Request timeout")
            return None
        except requests.exceptions.RequestException as e:
            print(f"[GEOCODE] Request error: {e}")
            return None
        except Exception as e:
            print(f"[GEOCODE] Unexpected error: {e}")
            traceback.print_exc()
            return None
    
    def find_banks_atms(self, lat: float, lon: float, radius: int = 5000, limit: int = 10) -> Optional[List[Dict]]:
        """Find banks and ATMs near coordinates.

        Uses Nominatim (free, no key, reliable) first and falls back to the
        public Overpass API. Returns None only if every source failed, and []
        when the search worked but nothing is within the radius.
        """
        print(f"[BANKS] Searching near lat={lat}, lon={lon}, radius={radius}m")

        places = self._search_nominatim(lat, lon, radius)
        if places is None:
            print("[BANKS] Nominatim failed, falling back to Overpass")
            places = self._search_overpass(lat, lon, radius)
        if places is None:
            return None

        # De-duplicate (same OSM object can match both queries), filter to radius, sort.
        seen, results = set(), []
        for p in places:
            key = (round(p["lat"], 6), round(p["lon"], 6), p["type"])
            if key in seen:
                continue
            seen.add(key)
            p["distance_km"] = round(self._calculate_distance(lat, lon, p["lat"], p["lon"]), 2)
            if p["distance_km"] <= radius / 1000:
                results.append(p)

        results.sort(key=lambda x: x["distance_km"])
        print(f"[BANKS] Returning {min(len(results), limit)} of {len(results)} results")
        return results[:limit]

    def _search_nominatim(self, lat: float, lon: float, radius: int) -> Optional[List[Dict]]:
        """Search banks and ATMs with Nominatim inside a bounding box around the point."""
        from math import cos, radians

        dlat = radius / 111_000
        dlon = radius / (111_000 * max(cos(radians(lat)), 0.01))
        viewbox = f"{lon - dlon},{lat + dlat},{lon + dlon},{lat - dlat}"

        places = []
        try:
            for i, amenity in enumerate(("bank", "atm")):
                if i:
                    time.sleep(1)  # Nominatim usage policy: max 1 request/second
                response = requests.get(
                    self.nominatim_url,
                    params={
                        "q": amenity,
                        "format": "jsonv2",
                        "viewbox": viewbox,
                        "bounded": 1,
                        "limit": 40,
                        "addressdetails": 1,
                        "extratags": 1,
                    },
                    headers=self.headers,
                    timeout=15,
                )
                print(f"[BANKS] Nominatim '{amenity}' status: {response.status_code}")
                if response.status_code != 200:
                    return None

                for item in response.json():
                    if item.get("category") != "amenity" or item.get("type") not in ("bank", "atm"):
                        continue
                    extra = item.get("extratags") or {}
                    places.append({
                        "name": item.get("name") or "Unnamed Facility",
                        "type": item["type"].upper(),
                        "brand": extra.get("brand", ""),
                        "lat": float(item["lat"]),
                        "lon": float(item["lon"]),
                        "address": self._format_nominatim_address(item),
                        "phone": extra.get("phone", "") or extra.get("contact:phone", ""),
                        "opening_hours": extra.get("opening_hours", ""),
                    })
            print(f"[BANKS] Nominatim found {len(places)} places")
            return places
        except Exception as e:
            print(f"[BANKS] Nominatim error: {e}")
            return None

    def _parse_coordinates(self, text: str) -> Optional[Dict]:
        """Return coords if text is 'lat, lon', else None."""
        import re
        m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", text)
        if not m:
            return None
        lat, lon = float(m.group(1)), float(m.group(2))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None
        return {"lat": lat, "lon": lon, "display_name": f"{lat:.6f}, {lon:.6f}"}

    def _format_nominatim_address(self, item: Dict) -> str:
        addr = item.get("address") or {}
        parts = [
            addr.get("house_number"),
            addr.get("road"),
            addr.get("suburb") or addr.get("neighbourhood"),
            addr.get("city") or addr.get("town") or addr.get("village") or addr.get("county"),
            addr.get("state"),
            addr.get("postcode"),
        ]
        parts = [p for p in parts if p]
        return ", ".join(parts) if parts else "Address not available"

    def _search_overpass(self, lat: float, lon: float, radius: int) -> Optional[List[Dict]]:
        """Fallback: query the public Overpass API (often overloaded)."""
        overpass_query = f"""
        [out:json][timeout:15];
        (
          node["amenity"="bank"](around:{radius},{lat},{lon});
          node["amenity"="atm"](around:{radius},{lat},{lon});
        );
        out body;
        """
        try:
            response = requests.post(
                self.overpass_url,
                data={"data": overpass_query},
                headers=self.headers,
                timeout=15,
            )
            print(f"[BANKS] Overpass status: {response.status_code}")
            if response.status_code != 200:
                print(f"[BANKS] Overpass response: {response.text[:200]}")
                return None

            places = []
            for element in response.json().get("elements", []):
                tags = element.get("tags", {})
                if element.get("lat") is None or element.get("lon") is None:
                    continue
                places.append({
                    "name": tags.get("name", "Unnamed Facility"),
                    "type": tags.get("amenity", "unknown").upper(),
                    "brand": tags.get("brand", ""),
                    "lat": element["lat"],
                    "lon": element["lon"],
                    "address": self._format_address(tags),
                    "phone": tags.get("phone", ""),
                    "opening_hours": tags.get("opening_hours", ""),
                })
            print(f"[BANKS] Overpass found {len(places)} places")
            return places
        except Exception as e:
            print(f"[BANKS] Overpass error: {e}")
            return None
    
    def _format_address(self, tags: Dict) -> str:
        """Format address from OSM tags"""
        parts = [
            tags.get("addr:housenumber", ""),
            tags.get("addr:street", ""),
            tags.get("addr:suburb", ""),
            tags.get("addr:city", ""),
            tags.get("addr:state", ""),
            tags.get("addr:postcode", "")
        ]
        
        # Filter out empty parts and join
        address_parts = [p.strip() for p in parts if p and p.strip()]
        
        if not address_parts:
            return "Address not available"
        
        return ", ".join(address_parts)
    
    def _calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance in kilometers using Haversine formula"""
        try:
            from math import radians, sin, cos, sqrt, atan2
            
            R = 6371  # Earth's radius in km
            
            lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
            
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            
            distance = R * c
            
            return distance
            
        except Exception as e:
            print(f"[DISTANCE] Calculation error: {e}")
            return 0.0
    
    def search_by_location(self, location: str, limit: int = 10) -> Dict:
        """Main method: Search banks/ATMs by location string"""
        try:
            print(f"[SEARCH] Starting search for: {location}")
            
            if not location or not location.strip():
                return {
                    "success": False,
                    "error": "Location cannot be empty",
                    "results": []
                }
            
            # "lat, lon" input (e.g. from "Current Location") needs no geocoding
            coords = self._parse_coordinates(location.strip()) or self.geocode_location(location.strip())
            
            if not coords:
                return {
                    "success": False,
                    "error": "Location not found. Please try a different location or be more specific.",
                    "results": []
                }
            
            print(f"[SEARCH] Geocoding successful, searching for banks...")
            
            # Find banks/ATMs: start small (Nominatim caps results per query, so a
            # small area keeps the nearest ones in dense cities), widen if too few.
            banks = None
            for radius in (2000, 5000, 15000):
                found = self.find_banks_atms(coords["lat"], coords["lon"], radius=radius, limit=limit)
                if found is None:
                    break
                banks = found
                if len(banks) >= limit or (radius >= 5000 and banks):
                    break
                time.sleep(1)  # Nominatim usage policy

            if banks is None:
                return {
                    "success": False,
                    "error": "The map service is busy right now. Please try again in a moment.",
                    "results": []
                }

            if not banks:
                return {
                    "success": True,
                    "error": "No banks or ATMs found within 15km of this location. Try a different area.",
                    "results": [],
                    "location": coords["display_name"],
                    "coordinates": {"lat": coords["lat"], "lon": coords["lon"]},
                    "count": 0
                }
            
            print(f"[SEARCH] Search complete: {len(banks)} results")
            
            return {
                "success": True,
                "location": coords["display_name"],
                "coordinates": {"lat": coords["lat"], "lon": coords["lon"]},
                "results": banks,
                "count": len(banks)
            }
            
        except Exception as e:
            print(f"[SEARCH] Error: {e}")
            traceback.print_exc()
            return {
                "success": False,
                "error": f"Search failed: {str(e)}",
                "results": []
            }


# Test function
if __name__ == "__main__":
    service = LocationService()
    
    # Test locations
    test_locations = [
        "Mumbai, India",
        "Bangalore, MG Road",
        "Delhi, Connaught Place"
    ]
    
    for location in test_locations:
        print("\n" + "="*60)
        print(f"Testing: {location}")
        print("="*60)
        
        result = service.search_by_location(location, limit=20)
        
        if result['success']:
            print(f"✓ Found {result['count']} results")
            for idx, bank in enumerate(result['results'][:3], 1):
                print(f"{idx}. {bank['name']} ({bank['type']}) - {bank['distance_km']} km")
        else:
            print(f"✗ Error: {result['error']}")
