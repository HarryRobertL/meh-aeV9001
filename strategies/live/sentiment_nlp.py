
import datetime
import pandas as pd
import yfinance as yf
import requests
from transformers import BertTokenizer, BertForSequenceClassification
from torch.nn.functional import softmax
import torch
from utils.logger import log_event

class Strategy:
    def __init__(self, exchange_client, wallet_id, user_profile):
        self.client = exchange_client
        self.wallet_id = wallet_id
        self.user_profile = user_profile
        self.symbol = "BTC/USDT"
        self.asset_keywords = ["bitcoin", "crypto", "btc"]
        self.twitter_bearer_token = "YOUR_TWITTER_BEARER_TOKEN"
        self.model = BertForSequenceClassification.from_pretrained("yiyanghkust/finbert-tone")
        self.tokenizer = BertTokenizer.from_pretrained("yiyanghkust/finbert-tone")

    def run(self):
        sentiment_score = self.analyze_sentiment()
        price_data = self.client.fetch_ticker(self.symbol)
        current_price = price_data["last"]

        log_event("SENTIMENT_SCORE", f"Asset sentiment: {sentiment_score:.3f}")

        if sentiment_score > 0.3:
            return self.create_trade("buy", current_price, sentiment_score)
        elif sentiment_score < -0.3:
            return self.create_trade("sell", current_price, sentiment_score)

        return {"signal": "hold", "sentiment": sentiment_score, "price": current_price, "exposure": 0.0}

    def analyze_sentiment(self):
        headlines = self.get_recent_tweets() + self.get_news_headlines()
        if not headlines:
            return 0.0

        sentiments = []
        for text in headlines:
            inputs = self.tokenizer(text, return_tensors="pt", truncation=True, padding=True)
            outputs = self.model(**inputs)
            probs = softmax(outputs.logits, dim=-1)
            pos = probs[0][2].item()
            neg = probs[0][0].item()
            sentiments.append(pos - neg)

        avg_sentiment = sum(sentiments) / len(sentiments)
        return round(avg_sentiment, 3)

    def get_recent_tweets(self):
        headers = {
            "Authorization": f"Bearer {self.twitter_bearer_token}"
        }
        query = " OR ".join(self.asset_keywords)
        url = f"https://api.twitter.com/2/tweets/search/recent?query={query}&max_results=10&tweet.fields=text"

        try:
            response = requests.get(url, headers=headers)
            tweets = response.json().get("data", [])
            return [tweet["text"] for tweet in tweets]
        except Exception as e:
            log_event("TWITTER_API_ERROR", str(e))
            return []

    def get_news_headlines(self):
        try:
            data = yf.Ticker("BTC-USD").news
            headlines = [article["title"] for article in data if "title" in article][:10]
            return headlines
        except Exception as e:
            log_event("NEWS_API_ERROR", str(e))
            return []

    def create_trade(self, side, price, sentiment_score):
        trade = {
            "side": side,
            "symbol": self.symbol,
            "price": price,
            "amount": 0.01,
            "strategy": "sentiment_nlp",
            "wallet": self.wallet_id,
            "sentiment_score": sentiment_score,
            "exposure": 0.01
        }
        log_event("TRADE_SIGNAL", f"{trade}")
        return trade
