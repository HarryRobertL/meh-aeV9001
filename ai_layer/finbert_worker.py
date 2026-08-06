"""In-process FinBERT singleton — weights load exactly once at bootstrap."""

from __future__ import annotations

import queue
import threading
from concurrent.futures import Future
from typing import List, Optional

from utils.logger import log_event


class FinBertWorker:
    _instance: Optional["FinBertWorker"] = None
    _instance_lock = threading.Lock()

    def __init__(self) -> None:
        self._model = None
        self._tokenizer = None
        self._bootstrapped = False
        self._bootstrap_lock = threading.Lock()
        self._infer_queue: queue.Queue = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    @classmethod
    def get(cls) -> "FinBertWorker":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = FinBertWorker()
            return cls._instance

    @classmethod
    def reset_for_tests(cls) -> "FinBertWorker":
        with cls._instance_lock:
            if cls._instance is not None:
                cls._instance.shutdown()
            cls._instance = FinBertWorker()
            return cls._instance

    @property
    def is_ready(self) -> bool:
        return self._bootstrapped

    def bootstrap(self, model_name: str = "yiyanghkust/finbert-tone") -> "FinBertWorker":
        with self._bootstrap_lock:
            if self._bootstrapped:
                return self
            try:
                self._load_model(model_name)
                self._bootstrapped = True
                self._ensure_worker()
                log_event("FINBERT_READY", "FinBERT singleton ready")
            except Exception as exc:
                # Allow engine to run without torch in CI — predict returns 0.0
                log_event("FINBERT_LOAD_ERROR", str(exc))
                self._tokenizer = None
                self._model = None
                self._bootstrapped = True
                self._ensure_worker()
            return self

    def _load_model(self, model_name: str) -> None:
        from transformers import BertForSequenceClassification, BertTokenizer

        log_event("FINBERT_LOAD", f"Loading {model_name} once")
        self._tokenizer = BertTokenizer.from_pretrained(model_name)
        self._model = BertForSequenceClassification.from_pretrained(model_name)
        self._model.eval()

    def _ensure_worker(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            return
        self._stop.clear()
        self._worker_thread = threading.Thread(
            target=self._worker_loop, name="finbert-infer", daemon=True
        )
        self._worker_thread.start()

    def _worker_loop(self) -> None:
        while not self._stop.is_set():
            try:
                item = self._infer_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if item is None:
                break
            texts, fut = item
            try:
                fut.set_result(self._predict_sync(texts))
            except Exception as exc:
                fut.set_exception(exc)

    def _predict_sync(self, texts: List[str]) -> float:
        if not texts:
            return 0.0
        if self._model is None or self._tokenizer is None:
            return 0.0
        import torch
        from torch.nn.functional import softmax

        sentiments = []
        for text in texts:
            inputs = self._tokenizer(text, return_tensors="pt", truncation=True, padding=True)
            with torch.no_grad():
                outputs = self._model(**inputs)
            probs = softmax(outputs.logits, dim=-1)
            pos = probs[0][2].item()
            neg = probs[0][0].item()
            sentiments.append(pos - neg)
        return round(sum(sentiments) / len(sentiments), 3)

    def predict(self, texts: List[str]) -> float:
        if not self._bootstrapped:
            self.bootstrap()
        return self._predict_sync(texts)

    def predict_async(self, texts: List[str], timeout: float = 30.0) -> float:
        if not self._bootstrapped:
            self.bootstrap()
        fut: Future = Future()
        self._infer_queue.put((texts, fut))
        return fut.result(timeout=timeout)

    def shutdown(self) -> None:
        self._stop.set()
        self._infer_queue.put(None)
        if self._worker_thread:
            self._worker_thread.join(timeout=2.0)
