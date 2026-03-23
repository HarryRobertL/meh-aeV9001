
import pandas as pd
from utils.logger import log_event

class Backtest:
    def __init__(self, csv_path, grid_size=7, spacing_pct=0.006, trend_pause=True):
        self.csv_path = csv_path
        self.grid_size = grid_size
        self.spacing_pct = spacing_pct
        self.trend_pause = trend_pause
        self.df = pd.read_csv(csv_path)
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'], unit='ms') if 'timestamp' in self.df else pd.to_datetime(self.df['datetime'])

    def run(self):
        df = self.df.copy()
        trades = []
        position = None

        for i in range(20, len(df)):
            recent = df.iloc[i - 20:i]
            curr_price = df.iloc[i]["close"]

            if self.trend_pause:
                ema_fast = recent["close"].ewm(span=5).mean().iloc[-1]
                ema_slow = recent["close"].ewm(span=20).mean().iloc[-1]
                if ema_fast > ema_slow:
                    continue

            spacing = curr_price * self.spacing_pct
            levels = [curr_price + spacing * j for j in range(-self.grid_size // 2, self.grid_size // 2 + 1)]

            for level in levels:
                if abs(curr_price - level) < (spacing / 2):
                    direction = "buy" if curr_price < level else "sell"
                    trades.append({
                        "timestamp": df.iloc[i]["timestamp"],
                        "price": curr_price,
                        "side": direction
                    })
                    break

        df_trades = pd.DataFrame(trades)
        df_trades["returns"] = 0.0
        for i in range(1, len(df_trades)):
            if df_trades.at[i - 1, "side"] != df_trades.at[i, "side"]:
                entry = df_trades.at[i - 1, "price"]
                exit_price = df_trades.at[i, "price"]
                direction = 1 if df_trades.at[i - 1, "side"] == "buy" else -1
                df_trades.at[i, "returns"] = direction * (exit_price - entry) / entry

        df_trades["cumulative_returns"] = (1 + df_trades["returns"]).cumprod()
        final_return = df_trades["cumulative_returns"].iloc[-1] - 1
        win_trades = df_trades[df_trades["returns"] > 0]["returns"].count()
        loss_trades = df_trades[df_trades["returns"] < 0]["returns"].count()
        total_trades = win_trades + loss_trades
        win_rate = win_trades / total_trades if total_trades > 0 else 0

        log_event("GRID_BACKTEST", f"Final return: {final_return:.2%} | Win rate: {win_rate:.2%} | Trades: {total_trades}")

        return {
            "final_return": round(final_return, 4),
            "win_rate": round(win_rate, 4),
            "total_trades": total_trades
        }

if __name__ == "__main__":
    test = Backtest("data/historical/2020_covid_crash/SOL_USDT_2020.csv")
    test.run()
