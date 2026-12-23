"""Regression test: on_trading_iteration must skip when no price is available.

get_last_price() can return None (e.g. missing market data / data gap). The
bot must not crash the iteration; it should simply skip trading for that tick.
"""

import importlib.util
import sys
import types
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_tradingbot_with_stubs():
    class Alpaca:
        def __init__(self, *args, **kwargs):
            pass

    class YahooDataBacktesting:
        pass

    class Strategy:
        def __init__(self, *args, **kwargs):
            pass

        def backtest(self, *args, **kwargs):
            pass

    class Trader:
        pass

    class REST:
        def __init__(self, *args, **kwargs):
            pass

    stubs = {
        "lumibot": types.ModuleType("lumibot"),
        "lumibot.brokers": types.ModuleType("lumibot.brokers"),
        "lumibot.backtesting": types.ModuleType("lumibot.backtesting"),
        "lumibot.strategies": types.ModuleType("lumibot.strategies"),
        "lumibot.strategies.strategy": types.ModuleType("lumibot.strategies.strategy"),
        "lumibot.traders": types.ModuleType("lumibot.traders"),
        "alpaca_trade_api": types.ModuleType("alpaca_trade_api"),
        "finbert_utils": types.ModuleType("finbert_utils"),
    }
    stubs["lumibot.brokers"].Alpaca = Alpaca
    stubs["lumibot.backtesting"].YahooDataBacktesting = YahooDataBacktesting
    stubs["lumibot.strategies.strategy"].Strategy = Strategy
    stubs["lumibot.strategies"].strategy = stubs["lumibot.strategies.strategy"]
    stubs["lumibot.traders"].Trader = Trader
    stubs["lumibot"].brokers = stubs["lumibot.brokers"]
    stubs["lumibot"].backtesting = stubs["lumibot.backtesting"]
    stubs["lumibot"].strategies = stubs["lumibot.strategies"]
    stubs["lumibot"].traders = stubs["lumibot.traders"]
    stubs["alpaca_trade_api"].REST = REST
    stubs["finbert_utils"].estimate_sentiment = lambda news: (0.9999, "positive")

    spec = importlib.util.spec_from_file_location(
        "tradingbot_under_test", REPO_ROOT / "tradingbot.py"
    )
    module = importlib.util.module_from_spec(spec)
    saved = {name: sys.modules.get(name) for name in stubs}
    sys.modules.update(stubs)
    try:
        spec.loader.exec_module(module)
    finally:
        for name, value in saved.items():
            if value is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = value
    return module


def _make_trader(last_price):
    module = _load_tradingbot_with_stubs()
    t = object.__new__(module.MLTrader)
    t.symbol = "SPY"
    t.cash_at_risk = 0.5
    t.last_trade = None
    t.get_cash = lambda: 100000
    t.get_last_price = lambda symbol: last_price
    t.get_datetime = lambda: __import__("datetime").datetime(2024, 1, 5)
    t.api = types.SimpleNamespace(get_news=lambda **kw: [])
    t.create_order = lambda *a, **k: ("order", a, k)
    orders = []
    t.submit_order = lambda o: orders.append(o)
    t.sell_all = lambda: orders.append("sell_all")
    t._orders = orders
    return t


def test_on_trading_iteration_skips_when_last_price_is_none():
    t = _make_trader(None)
    t.on_trading_iteration()
    assert t._orders == []


def test_on_trading_iteration_skips_when_last_price_is_zero():
    t = _make_trader(0)
    t.on_trading_iteration()
    assert t._orders == []
