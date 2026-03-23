
import pandas as pd
from utils.logger import log_event

class Backtest:
    def __init__(self, path_base, path_quote, path_cross, threshold=0.004):
        self.path_base = path_base
        self.path_quote = path_quote
        self.path_cross = path_cross
        self.threshold = threshold

    def run(self):
        df_base = pd.read_csv(self.path_base)
        df_quote = pd.read_csv(self.path_quote)
        df_cross = pd.read_csv(self.path_cross)

        for df in [df_base, df_quote, df_cross]:
            if 'timestamp' in df:
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            else:
                df['timestamp'] = pd.to_datetime(df['datetime'])

        # Align all three datasets on timestamp
        merged = df_base[['timestamp', 'close']].rename(columns={'close': 'base'})             .merge(df_quote[['timestamp', 'close']].rename(columns={'close': 'quote'}), on='timestamp')             .merge(df_cross[['timestamp', 'close']].rename(columns={'close': 'cross'}), on='timestamp')

        trades = []

        for _, row in merged.iterrows():
            implied = row['base'] / row['quote']
            actual = row['cross']
            spread = (actual - implied) / implied

            if abs(spread) > self.threshold:
                direction = "long_cross" if spread > 0 else "short_cross"
                trades.append({
                    "timestamp": row['timestamp'],
                    "spread": spread,
                    "side": direction,
                    "price_actual": actual,
                    "price_implied": implied
                })

        df_trades = pd.DataFrame(trades)
        df_trades["returns"] = df_trades["spread"]
        df_trades["cumulative_returns"] = (1 + df_trades["returns"]).cumprod()
        final_return = df_trades["cumulative_returns"].iloc[-1] - 1 if not df_trades.empty else 0.0
        win_trades = df_trades[df_trades["returns"] > 0]["returns"].count()
        loss_trades = df_trades[df_trades["returns"] < 0]["returns"].count()
        total_trades = win_trades + loss_trades
        win_rate = win_trades / total_trades if total_trades > 0 else 0

        log_event("TRI_ARB_BACKTEST", f"Final return: {final_return:.2%} | Win rate: {win_rate:.2%} | Trades: {total_trades}")

        return {
            "final_return": round(final_return, 4),
            "win_rate": round(win_rate, 4),
            "total_trades": total_trades
        }

if __name__ == "__main__":
    test = Backtest(
        path_base="data/historical/2020_covid_crash/BTC_USDT_2020.csv",
        path_quote="data/historical/2020_covid_crash/ETH_USDT_2020.csv",
        path_cross="data/historical/2020_covid_crash/BTC_ETH_2020.csv"
    )
    test.run()
