
import pandas as pd
import numpy as np
from utils.logger import log_event

class Backtest:
    def __init__(self, performance_csv_path, sharpe_min=1.2, drawdown_max=0.15):
        self.csv_path = performance_csv_path
        self.sharpe_min = sharpe_min
        self.drawdown_max = drawdown_max
        self.df = pd.read_csv(performance_csv_path)

    def run(self):
        df = self.df.copy()
        df['timestamp'] = pd.to_datetime(df['timestamp'])

        strategies = df['strategy'].unique()
        decisions = []

        for strategy in strategies:
            strat_df = df[df['strategy'] == strategy].copy()
            strat_df.sort_values('timestamp', inplace=True)

            strat_df['returns'] = strat_df['pnl'].pct_change().fillna(0)
            sharpe = np.mean(strat_df["returns"]) / (np.std(strat_df["returns"]) + 1e-6)
            cumulative = strat_df["returns"].cumsum()
            drawdown = self.calculate_max_drawdown(cumulative)

            if sharpe > self.sharpe_min and drawdown < self.drawdown_max:
                weight = min(1.0, sharpe / 2)
                decisions.append({
                    "strategy": strategy,
                    "weight": round(weight, 2),
                    "sharpe": round(sharpe, 2),
                    "drawdown": round(drawdown, 3)
                })

        df_result = pd.DataFrame(decisions)
        df_result["allocation"] = df_result["weight"]
        total_weight = df_result["weight"].sum()
        df_result["normalized"] = df_result["weight"] / total_weight if total_weight else 0

        log_event("QUANT_SWITCH_BACKTEST", f"Selected strategies: {df_result.to_dict(orient='records')}")

        return {
            "total_selected": len(df_result),
            "strategies": df_result.to_dict(orient="records")
        }

    def calculate_max_drawdown(self, cumulative_returns):
        peak = cumulative_returns.cummax()
        drawdown = (cumulative_returns - peak)
        return abs(drawdown.min())

if __name__ == "__main__":
    test = Backtest("data/historical/2020_covid_crash/strategy_performance_logs_2020.csv")
    test.run()
