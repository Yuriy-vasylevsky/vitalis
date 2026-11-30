from datetime import datetime

import pytest

from app.analytics.versioning import canonical, fingerprint, snapshot


def test_snapshot_order_and_values(datasets):
    records = list(datasets['profile_a'].records())
    assert fingerprint(snapshot(records)) == fingerprint(snapshot(reversed(records)))
    assert fingerprint({'a': 1, 'b': 2}) == fingerprint({'b': 2, 'a': 1})
    with pytest.raises(ValueError):
        canonical({'bad': float('nan')})
    with pytest.raises(ValueError):
        canonical(datetime(2026, 1, 1))
