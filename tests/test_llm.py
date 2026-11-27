import os
import unittest
import urllib.error
from unittest import mock

from gig_radar import llm

MODELS = [{"name": f"models/{n}", "supportedGenerationMethods": ["generateContent"]}
          for n in ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.8-flash-lite", "gemini-3.8-pro"]]


class FallbackTest(unittest.TestCase):
    def setUp(self):
        llm._models = None
        os.environ["GEMINI_API_KEY"] = "test"
        os.environ.pop("GEMINI_MODEL", None)

    def test_orders_flash_newest_first_lite_last(self):
        with mock.patch.object(llm, "_list_models", return_value=MODELS):
            self.assertEqual(llm.models(), ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.8-flash-lite"])

    def test_falls_back_when_model_is_busy(self):
        calls = []

        def fake(model, body):
            calls.append(model)
            if model == "gemini-3.8-flash":
                raise urllib.error.HTTPError("u", 503, "busy", {}, None)
            return {"ok": model}

        with mock.patch.object(llm, "_list_models", return_value=MODELS), \
                mock.patch.object(llm, "_call", side_effect=fake), mock.patch("time.sleep"):
            self.assertEqual(llm.ask_json("s", "p"), {"ok": "gemini-3.5-flash"})
            self.assertEqual(llm.ask_json("s", "p"), {"ok": "gemini-3.5-flash"})
        self.assertEqual(calls, ["gemini-3.8-flash", "gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash"])

    def test_retired_model_skips_straight_to_next(self):
        def fake(model, body):
            if model == "gemini-3.8-flash":
                raise urllib.error.HTTPError("u", 404, "gone", {}, None)
            return {"ok": model}

        with mock.patch.object(llm, "_list_models", return_value=MODELS), \
                mock.patch.object(llm, "_call", side_effect=fake) as c, mock.patch("time.sleep"):
            self.assertEqual(llm.ask_json("s", "p"), {"ok": "gemini-3.5-flash"})
            self.assertEqual(c.call_count, 2)

    def test_timeout_moves_to_next_model(self):
        def fake(model, body):
            if model == "gemini-3.8-flash":
                raise TimeoutError("The read operation timed out")
            return {"ok": model}

        with mock.patch.object(llm, "_list_models", return_value=MODELS), \
                mock.patch.object(llm, "_call", side_effect=fake), mock.patch("time.sleep"):
            self.assertEqual(llm.ask_json("s", "p"), {"ok": "gemini-3.5-flash"})


if __name__ == "__main__":
    unittest.main()
