from datetime import UTC, date, datetime, timedelta

from app.analytics.baseline_engine import BaselineBook, build_baseline
from app.analytics.types import DailyView, Observation


def approved_synthetic(feature, values=None, *, quality=1.0):
    values = values if values is not None else [60.]*100
    obs = tuple(Observation('synthetic-user',feature,date(2026,1,1)+timedelta(days=i),v,
                            'count' if feature=='steps' else 'synthetic-unit',('synthetic-stream',),(f'synthetic-{feature}-{i}',),quality)
                for i,v in enumerate(values))
    view=DailyView('synthetic-user','UTC','synthetic-epoch',obs)
    b=build_baseline(view,feature,('synthetic-stream',),datetime(2026,1,29,tzinfo=UTC),snapshot_id='synthetic-snapshot')
    book=BaselineBook()
    book.approve(b,decision_at=b.window_end,effective_at=b.window_end,actor='synthetic-reviewer',reason='explicit synthetic evaluation')
    return view,book,b
