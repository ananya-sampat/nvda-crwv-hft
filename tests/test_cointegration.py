"""Deterministic unit-root, equilibrium and correction checks."""

import numpy as np

from ai_hft.strategy.cointegration import equilibrium, fit_correction, unit_root_bootstrap


def test_hinge_is_monotone_and_continuous():
    x = np.linspace(-2, 2, 51)
    y = 2 + 0.5 * np.minimum(x, 0) + 1.3 * np.maximum(x, 0)
    model = equilibrium(np.column_stack([y, x]), nonlinear=True)
    np.testing.assert_allclose([model.left, model.right], [0.5, 1.3])
    np.testing.assert_allclose(model.residual(np.column_stack([y, x])), 0, atol=1e-12)


def test_threshold_speeds_are_bounded_and_restore_only_outside_band():
    residual = np.linspace(-2, 2, 81)
    change = -0.2 * np.minimum(residual + 0.7, 0) - 0.5 * np.maximum(residual - 0.7, 0)
    fit = fit_correction(residual, change, threshold=True)
    assert 0 <= fit.below <= 1 and 0 <= fit.above <= 1
    assert fit.predict(np.array([0.0]))[0] == 0
    assert fit.predict(np.array([-2.0]))[0] > 0
    assert fit.predict(np.array([2.0]))[0] < 0


def test_bootstrap_can_identify_a_clear_simulated_cointegrating_signal():
    rng = np.random.default_rng(307)
    x = rng.normal(size=160).cumsum()
    y = 0.8 * x + rng.normal(scale=0.3, size=len(x))
    result = unit_root_bootstrap(np.column_stack([y, x]), iterations=99)
    assert result["linear_eg"]["bootstrap_p"] < 0.05
