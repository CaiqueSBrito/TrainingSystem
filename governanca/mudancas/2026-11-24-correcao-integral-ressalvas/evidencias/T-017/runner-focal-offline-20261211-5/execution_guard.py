"""Cooperative exclusive ownership and conservative reconciliation; no network."""
from decimal import Decimal, InvalidOperation
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import tempfile


class HistoryError(RuntimeError):
    pass


def amount(value):
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise HistoryError('invalid_amount') from None
    if not result.is_finite() or result < 0:
        raise HistoryError('invalid_amount')
    return result


def reconcile(root):
    """Count each run's own usage and unresolved reservations, never reset.

    Running cumulative fields contain carry from older files, so are a floor,
    not additive debits. An admitted call without a valid usage settlement is
    charged its ENTIRE reservation, including a crash before/after transmission.
    Malformed/truncated history blocks rather than being skipped.
    """
    actual = Decimal(0)
    retained = Decimal(0)
    files = []
    for path in sorted(Path(root).rglob('ledger.jsonl')):
        raw = path.read_bytes()
        if raw and not raw.endswith(b'\n'):
            raise HistoryError('incomplete_ledger')
        calls = {}
        try:
            events = [json.loads(line) for line in raw.splitlines()]
            for event in events:
                amount(event['cumulative_charged_usd'])
                kind = event['event']
                if kind == 'admitted':
                    key = event['call_id']
                    if key in calls:
                        raise HistoryError('duplicate_call')
                    calls[key] = [amount(event['reserved_usd']), None]
                elif kind == 'usage':
                    reserve, settled = calls[event['call_id']]
                    usage = amount(event['actual_usd'])
                    released = amount(event['released_usd'])
                    if settled is not None or usage + released != reserve:
                        raise HistoryError('invalid_settlement')
                    calls[event['call_id']][1] = usage
                elif kind in {'transport_error', 'retain_unknown'}:
                    reserve, settled = calls[event['call_id']]
                    if settled is not None or amount(event['retained_usd']) != reserve:
                        raise HistoryError('invalid_retention')
            for reserve, settled in calls.values():
                if settled is None:
                    retained += reserve
                else:
                    actual += settled
            # Only the FINAL cumulative balance is an external carry floor.
            # Intermediate balances include a subsequently released reservation.
            if events:
                files.append({'path': str(path.relative_to(root)),
                              'sha256': sha256(raw).hexdigest(),
                              'final_charged_usd': str(amount(events[-1]['cumulative_charged_usd']))})
        except (ValueError, KeyError, TypeError):
            raise HistoryError('invalid_ledger') from None
    final_floor = max((amount(f['final_charged_usd']) for f in files), default=Decimal(0))
    charged = max(actual + retained, final_floor)
    return {'actual_usd': str(actual), 'retained_usd': str(retained),
            'charged_usd': str(charged), 'files': files}


class ExclusiveSession:
    """All reviewed runners must use this same per-evidence-root lock.

    A cooperative flock cannot stop unrelated software which ignores it. No
    foreign process is killed. Lock file is never unlinked (avoids inode races).
    """
    def __init__(self, history_root):
        self.root = Path(history_root).resolve()
        digest = sha256(str(self.root).encode()).hexdigest()
        self.lock_path = Path(tempfile.gettempdir()) / ('t017-inference-' + digest + '.lock')
        self.stream = None

    def __enter__(self):
        self.stream = self.lock_path.open('a')
        try:
            fcntl.flock(self.stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.stream.close()
            self.stream = None
            raise HistoryError('exclusive_session_busy') from None
        try:
            self.balance()
        except BaseException:
            self.__exit__()
            raise
        return self

    def balance(self):
        if self.stream is None or self.stream.closed:
            raise HistoryError('exclusive_session_required')
        return reconcile(self.root)

    def __exit__(self, *args):
        fcntl.flock(self.stream, fcntl.LOCK_UN)
        self.stream.close()
