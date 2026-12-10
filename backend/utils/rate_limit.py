"""Small in-memory rate limiter (sliding window).

Good enough for a single gunicorn process like the Render free plan. Limits are
kept per process and reset when the server restarts.
"""
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

_hits = defaultdict(deque)
_lock = threading.Lock()
enabled = True  # tests can switch this off


def client_ip():
    """The caller's IP: the first address in X-Forwarded-For when behind a proxy (Render)."""
    forwarded = request.headers.get('X-Forwarded-For', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr or 'unknown'


def _identity():
    try:
        verify_jwt_in_request(optional=True)
        user = get_jwt_identity()
    except Exception:
        user = None
    return f'user:{user}' if user else f'ip:{client_ip()}'


def _check(key, limit, window):
    """Record a hit; return seconds to wait if the limit is exceeded, else 0."""
    now = time.time()
    with _lock:
        hits = _hits[key]
        while hits and hits[0] <= now - window:
            hits.popleft()
        if len(hits) >= limit:
            return int(hits[0] + window - now) + 1
        hits.append(now)
        return 0


def rate_limit(name, limits, by='identity'):
    """Decorate a route with limits like [(20, 60), (300, 86400)] = 20/min and 300/day.

    by='identity' keys on the signed-in user (or IP if none); by='ip' always on IP.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not enabled or request.method == 'OPTIONS':
                return fn(*args, **kwargs)
            who = client_ip() if by == 'ip' else _identity()
            for limit, window in limits:
                wait = _check(f'{name}:{who}:{window}', limit, window)
                if wait:
                    response = jsonify({
                        'error': "You're sending requests too quickly. Please wait a moment and try again.",
                        'retry_after': wait,
                    })
                    response.status_code = 429
                    response.headers['Retry-After'] = str(wait)
                    return response
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def reset():
    with _lock:
        _hits.clear()
