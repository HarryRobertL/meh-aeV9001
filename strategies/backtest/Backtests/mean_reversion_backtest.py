
import pandas as pd
from utils.logger import log_event

class Backtest:
    def __init__(self, csv_path, lookback=20, threshold=1.5):
        self.csv_path = csv_path
        self.lookback = lookback
        self.threshold = threshold
        self.df = pd.read_csv(csv_path)
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'], unit='ms') if 'timestamp' in self.df else pd.to_datetime(self.df['datetime'])

    def run(self):
        df = self.df.copy()
        df['mean'] = df['close'].rolling(window=self.lookback).mean()
        df['std'] = df['close'].rolling(window=self.lookback).std()
        df['zscore'] = (df['close'] - df['mean']) / (df['std'] + 1e-6)

        df['position'] = 0
        df['entry_price'] = 0.0
        in_trade = False

        for i in range(1, len(df)):
            z = df.at[i, 'zscore']
            if not in_trade:
                if z > self.threshold:
                    df.at[i, 'position'] = -1
                    df.at[i, 'entry_price'] = df.at[i, 'close']
                    in_trade = True
                elif z < -self.threshold:
                    df.at[i, 'position'] = 1
                    df.at[i, 'entry_price'] = df.at[i, 'close']
                    in_trade = True
            else:
                df.at[i, 'position'] = df.at[i - 1, 'position']
                df.at[i, 'entry_price'] = df.at[i - 1, 'entry_price']
                if df.at[i, 'position'] == 1 and z >= 0:
                    df.at[i, 'position'] = 0
                    in_trade = False
                elif df.at[i, 'position'] == -1 and z <= 0:
                    df.at[i, 'position'] = 0
                    in_trade = False

        df['returns'] = 0.0
        for i in range(1, len(df)):
            if df.at[i - 1, 'position'] != 0 and df.at[i, 'position'] == 0:
                entry = df.at[i - 1, 'entry_price']
                exit_price = df.at[i]['close']
                direction = df.at[i - 1, 'position']
                df.at[i, 'returns'] = direction * (exit_price - entry) / entry

        df['cumulative_returns'] = (1 + df['returns']).cumprod()
        final_return = df['cumulative_returns'].iloc[-1] - 1
        win_trades = df[df['returns'] > 0]['returns'].count()
        loss_trades = df[df['returns'] < 0]['returns'].count()
        total_trades = win_trades + loss_trades
        win_rate = win_trades / total_trades if total_trades > 0 else 0

        log_event("MEANREV_BACKTEST", f"Final return: {final_return:.2%} | Win rate: {win_rate:.2%} | Trades: {total_trades}")

        return {
            "final_return": round(final_return, 4),
            "win_rate": round(win_rate, 4),
            "total_trades": total_trades
        }

if __name__ == "__main__":
    test = Backtest("data/historical/2020_covid_crash/ETH_USDT_2020.csv")
    test.run()
