from services.search_service import SearchService
from datetime import datetime
import threading
import time

UPDATES_CACHE_SECONDS = 30 * 60

# Shared by every BankingDataService instance: {category: (fetched_at, updates)}
_updates_cache = {}
_cache_lock = threading.Lock()


class BankingDataService:
    def __init__(self):
        self.search_service = SearchService()
        
        self.banks_list = [
            "State Bank of India (SBI)",
            "HDFC Bank",
            "ICICI Bank",
            "Axis Bank",
            "Punjab National Bank (PNB)",
            "Bank of Baroda",
            "Canara Bank",
            "Union Bank of India",
            "Bank of India",
            "IndusInd Bank",
            "Kotak Mahindra Bank",
            "Yes Bank",
            "IDBI Bank",
            "Central Bank of India",
            "Indian Bank"
        ]
    
    def get_banks_list(self):
        """Return list of supported banks"""
        return self.banks_list
    
    def fetch_latest_updates(self, category="all", limit=20):
        """Latest banking news, cached for 30 minutes so each visit doesn't run 5 web searches."""
        with _cache_lock:
            cached = _updates_cache.get(category)
        if cached and time.time() - cached[0] < UPDATES_CACHE_SECONDS:
            return cached[1][:limit]

        updates = self._fetch_updates(category)
        if updates:
            with _cache_lock:
                _updates_cache[category] = (time.time(), updates)
        elif cached:
            return cached[1][:limit]  # search failed: older news beats an empty page
        return updates[:limit]

    def _fetch_updates(self, category):
        try:
            updates = []
            categories_to_fetch = [category] if category != "all" else [
                "loans", "rbi", "farmers", "insurance", "general"
            ]
            seen = set()
            for cat in categories_to_fetch:
                for result in self.search_service.get_latest_banking_updates(cat):
                    title = result.get('title', '')
                    if not title or title in seen:
                        continue
                    seen.add(title)
                    updates.append({
                        'title': title,
                        'description': result.get('snippet', ''),
                        'category': cat,
                        'source': result.get('link', ''),
                        'url': result.get('link', ''),
                        'created_at': datetime.utcnow().isoformat()
                    })
            return updates
        except Exception as e:
            print(f"Error fetching latest updates: {e}")
            return []

    def search_bank_locations(self, query, bank_name=None):
        """Search for bank branches and ATMs"""
        try:
            if bank_name:
                search_query = f"{bank_name} branches ATMs near {query}"
            else:
                search_query = f"bank branches ATMs near {query}"
            
            results = self.search_service.search_web(search_query)
            return results
            
        except Exception as e:
            print(f"Error searching bank locations: {e}")
            return []
    
    def get_bank_specific_info(self, bank_name, info_type):
        """Get specific information about a bank"""
        query_map = {
            'interest_rates': f"{bank_name} interest rates 2025",
            'loan_eligibility': f"{bank_name} loan eligibility criteria",
            'account_types': f"{bank_name} account types and features",
            'credit_cards': f"{bank_name} credit cards benefits",
            'customer_care': f"{bank_name} customer care contact number"
        }
        
        query = query_map.get(info_type, f"{bank_name} {info_type}")
        return self.search_service.search_web(query)
