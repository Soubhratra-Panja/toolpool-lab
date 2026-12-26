/* The browser uses the same integer-seeded MT19937 stream as Python's
   random.Random, including the two 32-bit words for each trial seed. */
const Toolpool = (() => {
  'use strict';
  function generator(keys) {
    const state = new Uint32Array(624);
    state[0] = 19650218;
    for (let i = 1; i < 624; i++)
      state[i] = Math.imul(state[i - 1] ^ (state[i - 1] >>> 30), 1812433253) + i;
    let pos = 1;
    for (let pass = 0; pass < 2; pass++) {
      for (let i = 0; i < 624 - pass; i++) {
        const prev = state[pos - 1];
        const mix = state[pos] ^ Math.imul(prev ^ (prev >>> 30), pass ? 1566083941 : 1664525);
        state[pos] = pass ? mix - pos : mix + keys[i % keys.length] + (i % keys.length);
        if (++pos === 624) {
          state[0] = state[623];
          pos = 1;
        }
      }
    }
    state[0] = 0x80000000;
    pos = 624;
    return function word() {
      if (pos === 624) {
        for (let i = 0; i < 624; i++) {
          const y = (state[i] & 0x80000000) | (state[(i + 1) % 624] & 0x7fffffff);
          state[i] = state[(i + 397) % 624] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
        }
        pos = 0;
      }
      let y = state[pos++];
      y ^= y >>> 11;
      y ^= (y << 7) & 0x9d2c5680;
      y ^= (y << 15) & 0xefc60000;
      return (y ^ (y >>> 18)) >>> 0;
    };
  }
  function demand(parent, cfg) {
    const a = parent(),
      b = parent();
    const rng = generator(b ? [a, b] : [a]);
    const uniform = () => ((rng() >>> 5) * 67108864 + (rng() >>> 6)) / 9007199254740992;
    const gap = () => -Math.log(1 - uniform()) / cfg.daily_rate;
    const requests = [];
    for (let t = gap(); t < cfg.days; t += gap()) requests.push([t, uniform()]);
    return requests;
  }
  // Assign each request the earliest available tool. With FIFO service this
  // gives the same allocation as advancing the clock one return at a time.
  function simulate(requests, policy, patience) {
    const ready = new Float64Array(policy.copies);
    const result = { requests: requests.length, served: 0, repairs: 0, immediate: 0, wait: 0 };
    for (const [time, wear] of requests) {
      let first = 0;
      for (let j = 1; j < ready.length; j++) if (ready[j] < ready[first]) first = j;
      const checkout = Math.max(ready[first], time);
      if (checkout > time + patience) continue;
      const repair = wear < policy.repair_probability;
      ready[first] = checkout + policy.loan_days + (repair ? policy.repair_days : 0);
      result.served++;
      result.repairs += Number(repair);
      result.immediate += Number(checkout === time);
      result.wait += checkout - time;
    }
    return result;
  }
  function run(c) {
    const { baseline, candidate, capacity } = c;
    const max = capacity.max_copies;
    const rng = generator(
      c.seed > 4294967295 ? [c.seed >>> 0, Math.floor(c.seed / 4294967296)] : [c.seed],
    );
    const hits = Array(max).fill(0);
    const pairs = [];
    const totals = [simulate([], baseline, 0), simulate([], candidate, 0)];
    for (let t = 0; t < c.trials; t++) {
      const stream = demand(rng, c);
      if (!stream.length) continue;
      const pair = [baseline, candidate].map((policy, index) => {
        const result = simulate(stream, policy, c.patience_days);
        for (const key of Object.keys(result)) totals[index][key] += result[key];
        return (result.served * 100) / stream.length;
      });
      pairs.push(pair);
      for (let n = 1; n <= max; n++) {
        const rate =
          n === candidate.copies
            ? pair[1]
            : (100 * simulate(stream, { ...candidate, copies: n }, c.patience_days).served) /
              stream.length;
        if (rate >= capacity.target_fill) hits[n - 1]++;
      }
    }
    const rates = pairs.length ? hits.map((h) => (100 * h) / pairs.length) : [];
    const minimum = rates.findIndex((rate) => rate >= capacity.trial_percent) + 1;
    const delta = pairs.length
      ? pairs.reduce((sum, [a, b]) => sum + b - a, 0) / pairs.length
      : null;
    return {
      minimum: minimum || null,
      rates,
      pairs,
      delta,
      totals: totals.map((row) => ({
        ...row,
        fill: row.requests ? (100 * row.served) / row.requests : null,
        wait: row.served ? row.wait / row.served : null,
      })),
    };
  }
  return { run, simulate };
})();
if (typeof module !== 'undefined') module.exports = Toolpool;
