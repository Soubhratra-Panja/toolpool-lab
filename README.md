# Toolpool Lab

[**Run the interactive simulator →**](https://soubhratra-panja.github.io/toolpool-lab/)

[![Run the interactive simulator](interface.jpg)](https://soubhratra-panja.github.io/toolpool-lab/)

Open `index.html` in a browser, change demand or loan rules and select **Run simulation**. Inspect a bar to see how many trials reached the target. Export the paired trial results as CSV or save the scenario as JSON to use with Python. The browser reproduces the integer-seeded Python simulation. Run `python -m unittest -v` with Node.js installed to include the browser parity checks.

Toolpool Lab is a discrete-event simulator for a community tool library. Compare two inventory, lending, and repair policies under the same simulated request streams, then open the comparison as a standalone HTML report.

## Run the example

With Python 3.10 or later:

```sh
python toolpool.py scenario.json
python -m unittest -v
```

Open `report.html` in a browser. The sample compares six copies with four-day loans against seven copies with three-day loans. Change the policies in `scenario.json` to run your own comparison. Use `--output comparison.html` to choose the report path.

## How many copies do we need?

The optional `capacity` section in the example asks which inventory fills at least 95% of requests in at least 90% of trials with demand. The planner replays the same arrivals and repair draws for every inventory from one through `max_copies`, using the candidate's loan and repair rules. A bar shows how often each inventory reaches the target.

Set `target_fill` and `trial_percent` between 1 and 100. Set `max_copies` between 1 and 60. The planner reports the first inventory that meets both thresholds in this simulated sample. Remove the section to run only the paired comparison.

## Model

- Each trial generates independent arrivals at the expected `daily_rate` for the configured number of `days`.
- Both policies see identical arrival times and a shared wear draw for each request. The seed makes the comparison repeatable.
- Requests join a first-in, first-out queue and can wait up to `patience_days`. A copy returned exactly at the deadline can still fill a request.
- Loans last `loan_days`. A copy that triggers a repair is unavailable for another `repair_days`.
- New arrivals stop at the end of the demand window. The simulation then gives pending requests their remaining time to be fulfilled.

The policy cards pool counts across all trials. They show fulfillment, mean wait among borrowers who received a tool, immediate fulfillment, and repairs. The paired comparison gives each trial with demand equal weight when calculating the mean fill-rate change. Its 5th and 95th percentiles describe the spread of the simulated trial changes.

The model treats the inventory as identical copies of one tool with a fixed loan duration and a fixed arrival rate across the entire week.
