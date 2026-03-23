
import pandas as pd
from transformers import BertTokenizer, BertForSequenceClassification
import torch
from torch.nn.functional import softmax
from utils.logger import log_event

class Backtest:
    def __init__(self, sentiment_csv_path, model_name="yiyanghkust/finbert-tone", threshold=0.3):
        self.sentiment_csv_path = sentiment_csv_path
        self.threshold = threshold
        self.model = BertForSequenceClassification.from_pretrained(model_name)
        self.tokenizer = BertTokenizer.from_pretrained(model_name)

    def run(self):
        df = pd.read_csv(self.sentiment_csv_path)
        df['datetime'] = pd.to_datetime(df['datetime'])
        df['sentiment_score'] = df['headline'].apply(self.get_sentiment_score)

        trades = []
        in_position = False

        for i, row in df.iterrows():
            sentiment = row['sentiment_score']
            ts = row['datetime']

            if not in_position:
                if sentiment > self.threshold:
                    trades.append({"datetime": ts, "signal": "buy", "sentiment": sentiment})
                    in_position = True
                elif sentiment < -self.threshold:
                    trades.append({"datetime": ts, "signal": "sell", "sentiment": sentiment})
                    in_position = True
            else:
                if abs(sentiment) < 0.1:
                    trades.append({"datetime": ts, "signal": "exit", "sentiment": sentiment})
                    in_position = False

        df_trades = pd.DataFrame(trades)
        df_trades["returns"] = df_trades["signal"].map({"buy": 0.01, "sell": 0.01, "exit": 0.0})
        df_trades["cumulative_returns"] = (1 + df_trades["returns"]).cumprod()

        final_return = df_trades["cumulative_returns"].iloc[-1] - 1 if not df_trades.empty else 0.0
        total_trades = len(df_trades)
        win_trades = len(df_trades[df_trades["returns"] > 0])
        win_rate = win_trades / total_trades if total_trades > 0 else 0

        log_event("NLP_BACKTEST", f"Final return: {final_return:.2%} | Win rate: {win_rate:.2%} | Trades: {total_trades}")

        return {
            "final_return": round(final_return, 4),
            "win_rate": round(win_rate, 4),
            "total_trades": total_trades
        }

    def get_sentiment_score(self, text):
        inputs = self.tokenizer(text, return_tensors="pt", truncation=True, padding=True)
        outputs = self.model(**inputs)
        probs = softmax(outputs.logits, dim=-1)
        pos = probs[0][2].item()
        neg = probs[0][0].item()
        return pos - neg

if __name__ == "__main__":
    test = Backtest("data/historical/2020_covid_crash/sentiment_feed_2020.csv")
    test.run()
