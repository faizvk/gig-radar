import os
import unittest
import urllib.error
from unittest import mock

from gig_radar import telegram


class SendRetryTest(unittest.TestCase):
    def setUp(self):
        os.environ["TELEGRAM_BOT_TOKEN"] = "t"
        os.environ["TELEGRAM_CHAT_ID"] = "1"

    def test_retries_connection_reset(self):
        ok = mock.MagicMock()
        ok.read.return_value = b"{}"
        side = [urllib.error.URLError(ConnectionResetError(104, "reset")), ok]
        with mock.patch("urllib.request.urlopen", side_effect=side) as u, mock.patch("time.sleep"):
            telegram.send("hello")
        self.assertEqual(u.call_count, 2)

    def test_gives_up_after_retries(self):
        err = urllib.error.URLError(ConnectionResetError(104, "reset"))
        with mock.patch("urllib.request.urlopen", side_effect=[err] * 4), mock.patch("time.sleep"):
            with self.assertRaises(urllib.error.URLError):
                telegram.send("hello")


if __name__ == "__main__":
    unittest.main()
