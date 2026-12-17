"""Buffer plan headroom and its server-directed retry time."""
import re

WINDOWS = {'15m', '24h', '30d'}
MINIMUM_FREE_REQUESTS = 3
WINDOW_PATTERN = re.compile(r'"(15m|24h|30d)"\s*;\s*r=(\d{1,10})\s*;\s*t=(\d{1,10})')


class RateLimited(Exception):
    def __init__(self, seconds, reason='buffer_http_429'):
        self.seconds = max(60, seconds)
        self.reason = reason
        super().__init__(reason)

    @classmethod
    def from_headers(cls, headers):
        raw = headers.get('Retry-After', '')
        return cls(int(raw) if re.fullmatch(r'\d{1,10}', raw) else 3600)


def require_publish_quota(headers):
    """Leave room in every free request window for sending and confirmation."""
    windows = {}
    credits = headers.get('Buffer-RateLimit-Credits', '0')
    if not re.fullmatch(r'-?\d{1,10}', credits):
        raise RateLimited(3600, 'buffer_quota_unknown')
    credits = max(0, int(credits))
    for header in headers.get_all('RateLimit', []):
        for value in header.split(','):
            match = WINDOW_PATTERN.fullmatch(value.strip())
            if not match or match[1] in windows:
                raise RateLimited(3600, 'buffer_quota_unknown')
            window, remaining, reset = match.groups()
            windows[window] = (int(remaining) - (0 if window == '15m' else credits), int(reset))
    if windows.keys() != WINDOWS:
        raise RateLimited(3600, 'buffer_quota_unknown')
    wait = [reset for remaining, reset in windows.values() if remaining < MINIMUM_FREE_REQUESTS]
    if wait:
        raise RateLimited(max(wait), 'buffer_quota_low')
