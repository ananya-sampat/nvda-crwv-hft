"""Mathematical accounting tests independent of licensed data."""

import numpy as np
import pandas as pd
import pytest

from ai_hft.final_project import cash_ledger, reconcile


def ledgers(side=1):
    price, exit_price, shares = 100.0, 101.0, 10
    fill_gross = side * shares * (exit_price - price)
    trades = pd.DataFrame(
        [
            {
                "scenario": "ioc_500ms",
                "date": "2026-04-01",
                "fill_ns": 100,
                "exit_fill_ns": 200,
                "side": side,
                "shares": shares,
                "price": price,
                "exit_price": exit_price,
                "fee": 0.35,
                "fees": 0.70,
                "borrow_cost": 0.01,
                "gross_pnl": fill_gross + 0.2 + 0.3,
                "spread_cost": 0.2,
                "slippage": 0.3,
                "net_pnl": fill_gross - 0.71,
            }
        ]
    )
    daily = pd.DataFrame(
        [
            {
                "scenario": "ioc_500ms",
                "date": "2026-04-01",
                "net_pnl": fill_gross - 0.71,
                "unresolved_shares": 0,
            }
        ]
    )
    return trades, daily


@pytest.mark.parametrize("side", [1, -1])
def test_cash_inventory_reconciles_both_directions(side):
    trades, daily = ledgers(side)
    cash = cash_ledger(trades, 25000)
    assert cash.inventory.iloc[-1] == 0
    assert np.isclose(cash.cash.iloc[-1] - 25000, daily.net_pnl.iloc[0])
    result = reconcile(trades, daily, {"skip_archive": True})
    assert result["archive_compared"] is False
    assert result["eod_inventory_zero"]


def test_reconciliation_rejects_missing_liquidation():
    trades, daily = ledgers()
    daily["unresolved_shares"] = 1
    with pytest.raises(AssertionError, match="Unliquidated"):
        reconcile(trades, daily, {"skip_archive": True})
