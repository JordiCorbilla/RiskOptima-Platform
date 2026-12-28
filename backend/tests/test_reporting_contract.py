"""Contract between the Platform adapter and the published RiskOptima package."""

import numpy as np
import pandas as pd
import pytest

from app.services.risk_service import _build_market_risk_report, _factor_exposures, _rolling_drawdown


def test_market_report_units_alignment_and_opening_loss():
    dates = pd.bdate_range("2026-01-01", periods=4)
    returns = pd.DataFrame({"A": [-.20, .02, -.02, .04], "B": [0., 0., 0., 0.]}, index=dates)
    weights = pd.Series({"B": .5, "A": .5})
    benchmark = pd.Series([.01, .02, .03, .04], index=dates)
    result = _build_market_risk_report(returns, weights, benchmark).metrics
    expected = [-.10, .01, -.01, .02]
    np.testing.assert_allclose(result["portfolio_returns"], expected, atol=1e-12, rtol=0)
    assert _rolling_drawdown(pd.Series(expected)).min() == pytest.approx(.9 * 1.01 * .99 - 1, abs=1e-12, rel=0)
    assert result["max_drawdown"] == pytest.approx(.9 * 1.01 * .99 - 1, abs=1e-12, rel=0)
    assert result["annualized_return"] == pytest.approx((.9 * 1.01 * .99 * 1.02)**63 - 1, abs=1e-12, rel=0)
    assert result["annualized_volatility"] == pytest.approx(np.std(expected) * np.sqrt(252), abs=1e-12, rel=0)
    assert result["cvar"][.95] == pytest.approx(.10, abs=1e-12, rel=0)


def test_invalid_weights_cannot_trigger_alternate_risk_formula():
    returns = pd.DataFrame({"A": [.02, -.01], "B": [.01, .04]})
    with pytest.raises(ValueError, match="missing assets"):
        _build_market_risk_report(returns, pd.Series({"A": 1.}), returns["B"])


def test_factor_exposures_respect_labels_and_reject_singular_design():
    market = pd.DataFrame({"M": [-.01, .01, -.02, .02]})
    assets = pd.DataFrame({"A": 2 * market.M, "B": -market.M})
    weights = pd.Series({"B": .25, "A": .75})
    exposure = _factor_exposures(assets, market, weights)
    assert exposure["M"] == pytest.approx(1.25, abs=1e-12, rel=0)
    with pytest.raises(ValueError, match="full-rank"):
        _factor_exposures(assets, market.assign(copy=market.M), weights)
