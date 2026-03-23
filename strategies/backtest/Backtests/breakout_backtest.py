
import pandas as pd
from utils.logger import log_event

class Backtest:
    def __init__(self, csv_path, lookback=20, buffer_pct=0.004):
        self.csv_path = csv_path
        self.lookback = lookback
        self.buffer_pct = buffer_pct
        self.df = pd.read_csv(csv_path)
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'], unit='ms') if 'timestamp' in self.df else pd.to_datetime(self.df['datetime'])

    def run(self):
        df = self.df.copy()
        df['position'] = 0
        df['entry_price'] = 0.0
        in_trade = False

        for i in range(self.lookback + 2, len(df)):
            recent = df.iloc[i - self.lookback:i]
            resistance = recent["high"].max()
            support = recent["low"].min()
            price = df.at[i, "close"]
            upper_trigger = resistance * (1 + self.buffer_pct)
            lower_trigger = support * (1 - self.buffer_pct)

            if not in_trade:
                if price > upper_trigger:
                    df.at[i, "position"] = 1
                    df.at[i, "entry_price"] = price
                    in_trade = True
                elif price < lower_trigger:
                    df.at[i, "position"] = -1
                    df.at[i, "entry_price"] = price
                    in_trade = True
            else:
                df.at[i, "position"] = df.at[i - 1, "position"]
                df.at[i, "entry_price"] = df.at[i - 1, "entry_price"]
                if df.at[i, "position"] == 1 and price < resistance:
                    df.at[i, "position"] = 0
                    in_trade = False
                elif df.at[i, "position"] == -1 and price > support:
                    df.at[i, "position"] = 0
                    in_trade = False

        df["returns"] = 0.0
        for i in range(1, len(df)):
            if df.at[i - 1, "position"] != 0 and df.at[i, "position"] == 0:
                entry = df.at[i - 1, "entry_price"]
                exit_price = df.at[i, "close"]
                direction = df.at[i - 1, "position"]
                df.at[i, "returns"] = direction * (exit_price - entry) / entry

        df["cumulative_returns"] = (1 + df["returns"]).cumprod()
        final_return = df["cumulative_returns"].iloc[-1] - 1
        win_trades = df[df["returns"] > 0]["returns"].count()
        loss_trades = df[df["returns"] < 0]["returns"].count()
        total_trades = win_trades + loss_trades
        win_rate = win_trades / total_trades if total_trades > 0 else 0

        log_event("BREAKOUT_BACKTEST", f"Final return: {final_return:.2%} | Win rate: {win_rate:.2%} | Trades: {total_trades}")

        return {
            "final_return": round(final_return, 4),
            "win_rate": round(win_rate, 4),
            "total_trades": total_trades
        }

if __name__ == "__main__":
    test = Backtest("data/historical/2020_covid_crash/AVAX_USDT_2020.csv")
    test.run()
