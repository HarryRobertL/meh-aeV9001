# ai_layer

AI / allocator components for the ArbitraX engine.

## FinBERT singleton

`finbert_worker.FinBertWorker` loads `yiyanghkust/finbert-tone` **once** during engine bootstrap.

```python
from ai_layer.finbert_worker import FinBertWorker

worker = FinBertWorker.get()
worker.bootstrap()  # no-op if already loaded
score = worker.predict(["Bitcoin rallies on ETF news"])
```

Inference can also run via `predict_async` on a dedicated worker thread so the engine loop never reloads weights.

## Patricia

`patricia.Patricia` selects which live strategies to run each cycle.
