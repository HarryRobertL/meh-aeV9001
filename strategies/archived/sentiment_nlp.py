"""ARCHIVED — not on the live execution path. Class is ArchivedStrategy (inert to Executor)."""

import os
import requests
import yfinance as yf
from utils.logger import log_event
from strategies.live.base import BaseStrategy
from ai_layer.finbert_worker import FinBertWorker


class ArchivedStrategy(BaseStrategy):
    symbol = "BTC/USD"

    def __init__(self, bus, wallet_id, user_profile=None, **deps):
        super().__init__(bus, wallet_id, user_profile, **deps)
        self.asset_keywords = ["bitcoin", "crypto", "btc"]
        self.twitter_bearer_token = os.getenv("TWITTER_BEARER_TOKEN", "")
        self._finbert = FinBertWorker.get()

    def run(self):
        sentiment_score = self.analyze_sentiment()
        quote = self.quote(self.symbol)
        if quote is None:
            return self.hold_warming()
        current_price = (quote.bid + quote.ask) / 2.0

        log_event("SENTIMENT_SCORE", f"Asset sentiment: {sentiment_score:.3f}")

        if sentiment_score > 0.3:
            return self.create_trade("buy", current_price, sentiment_score)
        if sentiment_score < -0.3:
            return self.create_trade("sell", current_price, sentiment_score)

        return {
            "signal": "hold",
            "sentiment": sentiment_score,
            "price": current_price,
            "exposure": 0.0,
        }

    def analyze_sentiment(self):
        headlines = self.get_recent_tweets() + self.get_news_headlines()
        if not headlines:
            return 0.0
        return self._finbert.predict(headlines)

    def get_recent_tweets(self):
        if not self.twitter_bearer_token:
            return []
        headers = {"Authorization": f"Bearer {self.twitter_bearer_token}"}
        query = " OR ".join(self.asset_keywords)
        url = (
            f"https://api.twitter.com/2/tweets/search/recent"
            f"?query={query}&max_results=10&tweet.fields=text"
        )
        try:
            response = requests.get(url, headers=headers, timeout=10)
            tweets = response.json().get("data", [])
            return [tweet["text"] for tweet in tweets]
        except Exception as e:
            log_event("TWITTER_API_ERROR", str(e))
            return []

    def get_news_headlines(self):
        try:
            data = yf.Ticker("BTC-USD").news or []
            return [article["title"] for article in data if "title" in article][:10]
        except Exception as e:
            log_event("NEWS_API_ERROR", str(e))
            return []

    def create_trade(self, side, price, sentiment_score):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": 0.002,
            "strategy": "sentiment_nlp",
            "wallet": self.wallet_id,
            "sentiment_score": sentiment_score,
            "exposure": 0.002,
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
