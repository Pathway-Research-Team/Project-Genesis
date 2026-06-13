"""
Unit Tests: Session Routing train/serve parity (SC-4)

[backend 2026-06-12] New test: serving must route every market hour to the same
early/late model split that training used.
Reason: training (ml/train_time_split.py:262-265) puts hour <= 11 in the EARLY
split and hour >= 12 in the LATE split; serving previously routed hour 11 to the
LATE models, which never saw hour-11 samples (late scaler time_pct median 0.7692).
Revisit: stable unless models are retrained with a different session split.

SPEC REFERENCE (TRADING_ENGINE_SPEC.md, amended 2026-06-12):
- early: hour <= 11 (9:30-11:59) — EARLY models, Target A only (prob_b = 0.5)
- late:  hour >= 12 (12:00-16:00) — LATE models, Targets A and B
"""

import pytest
from datetime import datetime
from unittest.mock import patch

from server.v6.predictions import get_session_for_hour
from server.config import EARLY_SESSION_LAST_HOUR
from server.data.market import get_session, ET_TZ

MARKET_HOURS = list(range(9, 17))  # 9 AM through 4 PM bar hours


def training_session_for_hour(hour: int) -> str:
    """Training's split, verbatim from ml/train_time_split.py:262-265:

        if current_hour <= 11:
            early_samples.append(features)
        elif current_hour >= 12:
            late_samples.append(features)
    """
    if hour <= 11:
        return 'early'
    elif hour >= 12:
        return 'late'


class TestSessionRoutingParity:
    """SC-4: serving and training agree on early/late for every market hour"""

    @pytest.mark.parametrize('hour', MARKET_HOURS)
    def test_serving_routing_matches_training(self, hour):
        """predictions.py routing must equal training's split for hours 9-16"""
        assert get_session_for_hour(hour) == training_session_for_hour(hour), (
            f"hour {hour}: serving routed to {get_session_for_hour(hour)!r} but "
            f"training trained it into the {training_session_for_hour(hour)!r} split"
        )

    @pytest.mark.parametrize('hour', MARKET_HOURS)
    def test_market_get_session_matches_training(self, hour):
        """market.get_session() (route session labels) must agree with training"""
        mock_now = ET_TZ.localize(datetime(2025, 1, 6, hour, 0, 0))
        with patch('server.data.market.get_now_et', return_value=mock_now):
            assert get_session() == training_session_for_hour(hour)

    def test_hour_11_routes_to_early_models(self):
        """The corrected boundary: hour 11 is EARLY (was the train/serve skew)"""
        assert get_session_for_hour(11) == 'early'
        assert get_session_for_hour(12) == 'late'

    def test_config_constant_value(self):
        """EARLY_SESSION_LAST_HOUR is the last EARLY hour, inclusive"""
        assert EARLY_SESSION_LAST_HOUR == 11


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
