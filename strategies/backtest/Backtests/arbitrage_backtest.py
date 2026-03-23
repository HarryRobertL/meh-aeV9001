
import pandas as pd
from utils.logger import log_event

class Backtest:
    def __init__(self, cex_csv_path, dex_csv_path, threshold=0.003):
        self.cex_path = cex_csv_path
        self.dex_path = dex_csv_path
        self.threshold = threshold

    def run(self):
        df_cex = pd.read_csv(self.cex_path)
        df_dex = pd.read_csv(self.dex_path)

        # Align timestamps
        for df in [df_cex, df_dex]:
            if 'timestamp' in df:
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            else:
                df['timestamp'] = pd.to_datetime(df['datetime'])

        df_cex = df_cex[["timestamp", "close"]].rename(columns={"close": "cex_price"})
        df_dex = df_dex[["timestamp", "close"]].rename(columns={"close": "dex_price"})

        merged = df_cex.merge(df_dex, on="timestamp", how="inner")

        trades = []

        for _, row in merged.iterrows():
            cex_price = row["cex_price"]
            dex_price = row["dex_price"]
            spread = (dex_price - cex_price) / cex_price

            if abs(spread) > self.threshold:
                direction = "buy_cex_sell_dex" if spread > 0 else "buy_dex_sell_cex"
                trades.append({
                    "timestamp": row["timestamp"],
                    "cex_price": cex_price,
                    "dex_price": dex_price,
                    "spread": spread,
                    "side": direction
                })

        df_trades = pd.DataFrame(trades)
        df_trades["returns"] = df_trades["spread"]
        df_trades["cumulative_returns"] = (1 + df_trades["returns"]).cumprod()

        final_return = df_trades["cumulative_returns"].iloc[-1] - 1 if not df_trades.empty else 0.0
        win_trades = df_trades[df_trades["returns"] > 0]["returns"].count()
        loss_trades = df_trades[df_trades["returns"] < 0]["returns"].count()
        total_trades = win_trades + loss_trades
        win_rate = win_trades / total_trades if total_trades > 0 else 0

        log_event("ARBI_BACKTEST", f"Final return: {final_return:.2%} | Win rate: {win_rate:.2%} | Trades: {total_trades}")

        return {
            "final_return": round(final_return, 4),
            "win_rate": round(win_rate, 4),
            "total_trades": total_trades
        }

if __name__ == "__main__":
    test = Backtest(
        cex_csv_path="data/historical/2020_covid_crash/BTC_USDT_BINANCE.csv",
        dex_csv_path="data/historical/2020_covid_crash/BTC_USDT_DEX.csv"
    )
    test.run()
