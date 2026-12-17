from email.message import Message
import unittest

from tiktok14_buffer_quota import RateLimited, require_publish_quota


class QuotaTests(unittest.TestCase):
    def headers(self, day=10, month=10, credits=0):
        headers = Message()
        headers['RateLimit'] = '"15m"; r=100; t=180'
        headers['RateLimit'] = f'"24h"; r={day}; t=240, "30d"; r={month}; t=777777'
        headers['Buffer-RateLimit-Credits'] = str(credits)
        return headers

    def test_publish_reserves_free_calls_in_each_window(self):
        require_publish_quota(self.headers(day=3, month=3))
        with self.assertRaises(RateLimited) as error:
            require_publish_quota(self.headers(day=2, month=2))
        self.assertEqual(error.exception.reason, 'buffer_quota_low')
        self.assertEqual(error.exception.seconds, 777777)

    def test_purchased_credits_do_not_raise_publish_budget(self):
        with self.assertRaises(RateLimited) as error:
            require_publish_quota(self.headers(day=10, month=11, credits=9))
        self.assertEqual(error.exception.seconds, 777777)

    def test_missing_or_conflicting_window_stops_publish(self):
        headers = self.headers()
        headers['RateLimit'] = '"15m"; r=100; t=180'
        for sample in (Message(), headers):
            with self.assertRaises(RateLimited) as error:
                require_publish_quota(sample)
            self.assertEqual(error.exception.reason, 'buffer_quota_unknown')

    def test_429_uses_server_reset(self):
        headers = Message()
        headers['Retry-After'] = '1800000'
        self.assertEqual(RateLimited.from_headers(headers).seconds, 1800000)
