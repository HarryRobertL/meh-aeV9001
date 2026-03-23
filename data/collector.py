
import ccxt
import time
from utils.logger import log_event

class DataCollector:
    def __init__(self, exchange_name="binance"):
        if exchange_name not in ccxt.exchanges:
            raise Exception(f"{exchange_name} not supported by ccxt")
        self.client = getattr(ccxt, exchange_name)()
        self.client.enableRateLimit = True

    def get_price(self, symbol="BTC/USDT"):
        try:
            ticker = self.client.fetch_ticker(symbol)
            log_event("MARKET_DATA", f"{symbol} = {ticker['last']}")
            return ticker
        except Exception as e:
            log_event("MARKET_DATA_ERROR", str(e))
            return None

    def run_stream(self, symbol="BTC/USDT", interval=5):
        while True:
            self.get_price(symbol)
            time.sleep(interval)

if __name__ == "__main__":
    dc = DataCollector("binance")
    dc.run_stream("ETH/USDT", interval=10)
