# Toolpool Lab

Toolpool Lab is a discrete-event simulator for a community tool library. Compare two inventory, lending, and repair policies under the same simulated request streams, then open the comparison as a standalone HTML report.

## Run the example

With Python 3.10 or later:

```sh
python toolpool.py scenario.json
python -m unittest -v
```

Open `report.html` in a browser. The sample compares six copies with four-day loans against seven copies with three-day loans. Change the policies in `scenario.json` to run your own comparison. Use `--output comparison.html` to choose the report path.

## Model

- Each trial generates independent arrivals at the expected `daily_rate` for the configured number of `days`.
- Both policies see identical arrival times and a shared wear draw for each request. The seed makes the comparison repeatable.
- Requests join a first-in, first-out queue and can wait up to `patience_days`. A copy returned exactly at the deadline can still fill a request.
- Loans last `loan_days`. A copy that triggers a repair is unavailable for another `repair_days`.
- New arrivals stop at the end of the demand window. The simulation then gives pending requests their remaining time to be fulfilled.

The policy cards pool counts across all trials. They show fulfillment, mean wait among borrowers who received a tool, immediate fulfillment, and repairs. The paired comparison gives each trial with demand equal weight when calculating the mean fill-rate change. Its 5th and 95th percentiles describe the spread of the simulated trial changes.

The model treats the inventory as identical copies of one tool with a fixed loan duration and a fixed arrival rate across the entire week.
