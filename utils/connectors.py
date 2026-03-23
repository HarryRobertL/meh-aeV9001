
import ccxt
import os
from web3 import Web3
from utils.logger import log_event

def load_user_profile(user_id):
    # Placeholder: normally you’d query a database or config
    return {
        "risk_profile": "moderate",
        "allocation": 0.8,
        "preferences": {
            "preferred_assets": ["ETH/USDT", "BTC/USDT"],
            "excluded_strategies": []
        }
    }

def load_wallet(wallet_id):
    # Simulate wallet loading logic
    wallet = {
        "id": wallet_id,
        "type": "cex",
        "exchange": "binance",
        "apiKey": os.getenv("BINANCE_API_KEY"),
        "secret": os.getenv("BINANCE_SECRET")
    }
    return wallet

def load_exchange_client(wallet_id):
    wallet = load_wallet(wallet_id)

    if wallet["type"] == "cex":
        try:
            exchange_class = getattr(ccxt, wallet["exchange"])
            exchange = exchange_class({
                "apiKey": wallet["apiKey"],
                "secret": wallet["secret"],
                "enableRateLimit": True,
            })
            log_event("EXCHANGE_CONNECTED", f"{wallet['exchange']} loaded for wallet {wallet_id}")
            return exchange
        except Exception as e:
            log_event("EXCHANGE_FAIL", str(e))
            raise

    elif wallet["type"] == "dex":
        try:
            web3 = Web3(Web3.HTTPProvider(os.getenv("WEB3_RPC_URL")))
            log_event("DEX_CONNECTED", f"Web3 connection established for wallet {wallet_id}")
            return web3  # You can then interact with contracts or routers here
        except Exception as e:
            log_event("DEX_FAIL", str(e))
            raise

    else:
        raise ValueError(f"Unknown wallet type: {wallet['type']}")
