"""FinBERT singleton bootstrap must load weights at most once."""

import unittest
from unittest.mock import MagicMock, patch

from ai_layer.finbert_worker import FinBertWorker


class TestFinBertWorkerSingleton(unittest.TestCase):
    def tearDown(self):
        FinBertWorker.reset_for_tests()

    def test_same_instance(self):
        a = FinBertWorker.get()
        b = FinBertWorker.get()
        self.assertIs(a, b)

    def test_bootstrap_loads_once(self):
        worker = FinBertWorker.reset_for_tests()
        load = MagicMock()
        with patch.object(FinBertWorker, "_load_model", load):
            worker.bootstrap()
            worker.bootstrap()
            self.assertEqual(load.call_count, 1)
            self.assertTrue(worker.is_ready)

    def test_predict_without_model_returns_zero(self):
        worker = FinBertWorker.reset_for_tests()
        with patch.object(FinBertWorker, "_load_model", side_effect=ImportError("no torch")):
            worker.bootstrap()
        self.assertEqual(worker.predict(["hello"]), 0.0)


if __name__ == "__main__":
    unittest.main()
