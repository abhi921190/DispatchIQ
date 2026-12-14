# DispatchIQ | Delivery risk triage

A retailer has 100 orders each morning and capacity to check 20 before dispatch. Which should receive a manual review? This independent portfolio simulation compares a fixed rule with supervised learning under the same daily budget.

## Quick start

Open DispatchIQ.html in Edge or Chrome. Everything needed to explore the test period is embedded. Change daily capacity and use the table to compare queues. The chart and totals cover the full test period. The CSV covers one selected day. No login, server or API key is required.

## Reproduce on Windows

Extract the ZIP, open PowerShell in the folder containing pipeline.py and use Python 3.12.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe pipeline.py
    .\.venv\Scripts\python.exe test_project.py
    .\.venv\Scripts\python.exe brief.py

The pipeline regenerates the synthetic CSVs, predictions, metrics and dashboard. Keep a copy before editing data. The template and regression tests contain reference numbers for this fixed simulation. Update them if changing the experiment.

## Data contract

All records are simulated with seed 42. Hub names are illustrative. No company data or customer identifiers are used.

| Input | One row | Keys and fields |
|---|---|---|
| orders.csv | One of 18,000 bookings | order_id, booked, hub, km, promise_days, rain_forecast (0–1) |
| items.csv | One of 44,995 basket lines | order_id, qty, price_inr per unit |
| hubs.csv | One of 720 daily hub snapshots | booked + hub, backlog in orders, staff count |
| outcomes.csv | One completed shipment | order_id, actual_days |

features.sql aggregates basket lines before joining, so large baskets cannot duplicate bookings. The pipeline checks order uniqueness, missing values, join size, total value and valid denominators. Actual delivery time is joined only to derive the target. The file predictions.csv includes all test rows, risk scores and the rule score. Ties use the smaller order ID first.

## Experiment

A delay means actual_days exceeds promise_days. The simulator draws this outcome probabilistically from workload, required travel pace, weather forecast, basket size, weekend status and a workload–pace interaction. This makes it useful for testing the workflow. It favours methods that can recover those patterns. No estimate here establishes performance on real shipments.

The model uses seven inputs listed in pipeline.py. Raw IDs, value and final delivery time are excluded. The comparison ranks by km divided by promised days. Every morning each method selects the same number of orders independently.

Train on 1 Jan–10 Apr 2025. Validate on 19 Apr–18 May. Test once on 27 May–29 Jun. Leave eight days between stages because shipments take at most eight days. Compare 5, 12 and 24 maximum leaves with 50 or 100 boosting rounds. Select the most validation hits at 20 per day, breaking ties by grid order. Refit through 18 May including the first gap. metrics.json lists trials as [hits, maximum leaves, rounds]. The winning configuration found 400 validation hits with 5 leaves and 100 rounds.

| Test result | Model | Distance rule |
|---|---:|---:|
| Reviews | 680 | 680 |
| True positives | 401 | 355 |
| False positives | 279 | 325 |
| False negatives | 417 | 463 |
| Precision | 59.0% | 52.2% |
| Recall | 49.0% | 43.4% |

The model gained 46 detections, or 13.0% relative to the rule. Average precision was 0.659 against a 24.1% delay rate. ROC AUC was 0.821. A paired percentile bootstrap resampled 34 daily differences 9,999 times. The 95% interval was 0.85–1.85 extra detections per day. This assumes independent days and does not cover retraining uncertainty. With serial dependence use week blocks and a longer test period.

Permutation importance measures the drop in average precision when a feature is shuffled. Required pace and backlog per staff ranked highest. Correlated inputs complicate attribution. These are global associations, not causal explanations for an order.

## Optional local language model

brief.py prints a fixed report by default. With a running local Ollama server and an installed model, pass its name as the argument to brief.py. Only three aggregate facts are sent to localhost. The model chooses two fact IDs and their order. Python checks the IDs and renders the original facts. Invalid responses or connection failures trigger a fixed outline. The offline dashboard uses deterministic text. The validator and default output were tested. Live model generation remains unverified.

## Before deployment

Collect real booking-time snapshots and reliable outcomes. Validate by time and hub, monitor score calibration and workload drift, and compare against the actual dispatch policy. Randomise review actions in a controlled pilot to estimate prevented delays and costs. A successful prediction alone does not save money.
