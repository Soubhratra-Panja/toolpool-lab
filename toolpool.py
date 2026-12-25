"""Run paired, reproducible simulations of a community tool library."""

import argparse
from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from html import escape
import json
import math
from pathlib import Path
from random import Random
from statistics import mean


@dataclass(frozen=True)
class Request:
    arrival: float
    patience: int
    wear: float


@dataclass(frozen=True)
class Policy:
    label: str
    copies: int
    loan_days: int
    repair_days: int
    repair_probability: float


@dataclass(frozen=True)
class Result:
    requests: int
    served: int
    waited: int
    wait_days: float
    repairs: int

    @property
    def fill_percent(self):
        return 100 * self.served / self.requests if self.requests else None


def demand(seed, days, daily_rate, patience_days):
    """Create a Poisson arrival stream with a reusable wear draw per request."""
    rng = Random(seed)
    time = rng.expovariate(daily_rate)
    while time < days:
        yield Request(time, patience_days, rng.random())
        time += rng.expovariate(daily_rate)


def simulate(requests, policy):
    """Allocate ready copies FIFO until every request is served or expires."""
    waiting = deque()
    ready_times = []
    available = policy.copies
    served = waited = repairs = count = 0
    wait_days = 0.0
    upcoming = iter(requests)
    arrival = next(upcoming, None)

    while arrival is not None or waiting:
        next_arrival = arrival.arrival if arrival is not None else math.inf
        next_return = ready_times[0] if ready_times else math.inf
        now = min(next_arrival, next_return)
        while ready_times and ready_times[0] == now:
            heappop(ready_times)
            available += 1
        while arrival is not None and arrival.arrival == now:
            waiting.append(arrival)
            count += 1
            arrival = next(upcoming, None)
        while waiting:
            request = waiting[0]
            if now > request.arrival + request.patience:
                waiting.popleft()
                continue
            if not available:
                break
            waiting.popleft()
            delay = now - request.arrival
            served += 1
            waited += int(delay > 0)
            wait_days += delay
            available -= 1
            repair = request.wear < policy.repair_probability
            repairs += int(repair)
            ready_at = now + policy.loan_days + (policy.repair_days if repair else 0)
            heappush(ready_times, ready_at)

    return Result(count, served, waited, wait_days, repairs)


def bounded(value, low, high, label, *, integer=False):
    valid_type = type(value) is int if integer else type(value) in (int, float)
    if not valid_type or not low <= value <= high:
        kind = 'an integer' if integer else 'a number'
        raise ValueError(f'{label} must be {kind} between {low} and {high}.')
    return value


def parse_policy(value, field):
    if not isinstance(value, dict):
        raise ValueError(f'{field} must be an object.')
    label = value.get('label')
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f'{field}.label must be a non-empty string.')
    return Policy(
        label,
        bounded(value.get('copies'), 1, 10000, f'{field}.copies', integer=True),
        bounded(value.get('loan_days'), 1, 365, f'{field}.loan_days', integer=True),
        bounded(value.get('repair_days'), 0, 365, f'{field}.repair_days', integer=True),
        bounded(value.get('repair_probability'), 0, 1, f'{field}.repair_probability'),
    )


def compare(config):
    if not isinstance(config, dict):
        raise ValueError('Expected a JSON object.')
    days = bounded(config.get('days', 90), 1, 365, 'days', integer=True)
    daily_rate = bounded(config.get('daily_rate'), 0.01, 100, 'daily_rate')
    patience = bounded(config.get('patience_days', 5), 0, 365, 'patience_days', integer=True)
    trials = bounded(config.get('trials', 150), 1, 1000, 'trials', integer=True)
    seed = bounded(config.get('seed', 42), 0, 2**53 - 1, 'seed', integer=True)
    if days * daily_rate * trials > 2_000_000:
        raise ValueError('Reduce days, daily_rate, or trials to at most 2,000,000 expected requests.')
    baseline = parse_policy(config.get('baseline'), 'baseline')
    candidate = parse_policy(config.get('candidate'), 'candidate')
    rng = Random(seed)
    pairs = []
    for _ in range(trials):
        requests = tuple(demand(rng.getrandbits(64), days, daily_rate, patience))
        pairs.append((simulate(requests, baseline), simulate(requests, candidate)))
    return baseline, candidate, pairs


def percentile(values, fraction):
    ordered = sorted(values)
    offset = (len(ordered) - 1) * fraction
    lower = math.floor(offset)
    upper = math.ceil(offset)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (offset - lower)


def summarize(results):
    requests = sum(row.requests for row in results)
    served = sum(row.served for row in results)
    return {
        'requests': requests,
        'served': served,
        'fill': 100 * served / requests if requests else None,
        'wait': sum(row.wait_days for row in results) / served if served else None,
        'immediate': sum(row.served - row.waited for row in results),
        'repairs': sum(row.repairs for row in results),
    }


def report(config, baseline, candidate, pairs):
    left, right = (summarize(side) for side in zip(*pairs))
    differences = [
        b.fill_percent - a.fill_percent for a, b in pairs if a.requests
    ]

    def value(number, suffix):
        return f'{number:.1f}{suffix}' if number is not None else '—'

    def card(policy, summary):
        fill = summary['fill'] or 0
        return f"""
        <section>
          <h2>{escape(policy.label)}</h2>
          <p>{policy.copies} copies · {policy.loan_days}-day loan · {policy.repair_days}-day repairs
            · {policy.repair_probability:.0%} repair probability</p>
          <strong>{value(summary['fill'], '%')}</strong>
          <p>Requests filled</p>
          <meter aria-label="Percent of requests filled" min="0" max="100" value="{fill:.6f}"></meter>
          <dl>
            <dt>Mean wait per fulfilled request</dt><dd>{value(summary['wait'], ' days')}</dd>
            <dt>Filled immediately</dt><dd>{summary['immediate']:,}</dd>
            <dt>Total filled</dt><dd>{summary['served']:,} / {summary['requests']:,}</dd>
            <dt>Repairs triggered</dt><dd>{summary['repairs']:,}</dd>
          </dl>
        </section>"""

    if differences:
        average = f'{mean(differences):+.1f} pp'
        spread = (f'{percentile(differences, .05):+.1f} to '
                  f'{percentile(differences, .95):+.1f} percentage points')
    else:
        average = '—'
        spread = 'No requests were generated'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Toolpool Lab · Simulation report</title>
<style>
  * {{ box-sizing:border-box }}
  body {{ margin:0; background:#f0eee7; color:#202c33; font:16px/1.5 system-ui,sans-serif }}
  main {{ width:min(68rem,calc(100% - 2rem)); margin:3rem auto }}
  h1,h2,p,dl {{ margin:0 }}
  h1 {{ font:clamp(3rem,8vw,6rem)/1 Georgia,serif; letter-spacing:-.055em }}
  header p {{ margin-top:.6rem; color:#3f5360 }}
  .cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr)); gap:1rem; margin:1.5rem 0 }}
  section {{ padding:1.5rem; border:1px solid #b5c3c3; border-radius:.7rem; background:#fffdfa }}
  h2 {{ overflow-wrap:anywhere }}
  strong {{ display:block; color:#175b60; margin-top:1rem; font-size:2.5rem; line-height:1.1 }}
  meter {{ width:100%; height:1rem; margin:.9rem 0 }}
  dl {{ display:grid; grid-template-columns:1fr auto; gap:.4rem .75rem }}
  dd {{ margin:0; font-variant-numeric:tabular-nums }}
  .paired p {{ margin-top:.55rem }}
</style></head>
<body><main>
  <header><h1>Toolpool Lab</h1>
    <p>{len(pairs):,} paired trials · {config.get('days', 90)} demand days ·
      {config['daily_rate']} expected requests per day · {config.get('patience_days', 5)} days of patience</p>
  </header>
  <div class="cards">{card(baseline, left)}{card(candidate, right)}</div>
  <section class="paired"><h2>Change in fill rate</h2><strong>{average}</strong>
    <p>Mean change from the baseline to the candidate across trials with demand.</p>
    <p>5th to 95th percentile of trial changes · {spread}</p>
  </section>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--output', type=Path, default=Path('report.html'))
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding='utf-8-sig'))
        baseline, candidate, pairs = compare(config)
        if args.output.resolve() == args.config.resolve():
            raise ValueError('The report output must differ from the configuration path.')
        args.output.write_text(report(config, baseline, candidate, pairs), encoding='utf-8')
    except (OSError, ValueError) as error:
        parser.exit(2, f'Toolpool Lab: {error}\n')
    print(f'Wrote {args.output}')


if __name__ == '__main__':
    main()
