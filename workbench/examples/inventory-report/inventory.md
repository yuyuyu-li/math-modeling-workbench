# Summary Sheet

## A one-day order for a pop-up shop

The shop must order before seeing demand. We compare five quantities under a synthetic demand distribution. Each leftover costs 1 USD. Each missed sale costs 4 USD. There is no second delivery.

## Recommendation

We recommend 120 units to minimize expected loss among the five choices. Expected loss is 31.00 USD per day, compared with 41.00 USD for the usual 100 units. Expected savings are 10.00 USD per day.

## When service matters more

A stockout still occurs on 10% of days under this policy. Equal weights on normalized loss and stockout risk favor 140 units. That policy costs 41.00 USD per day and covers every demand level in this exercise.

## How much confidence to place in the estimate

We enumerated the demand states and checked the totals by inventory balance. Across 20,000 paired draws, the estimated saving was 9.605 USD. The simultaneous 95% interval for this comparison was [8.454, 10.756] USD. It measures sampling error under the assumed distribution.

A real store should record lost sales before using this policy. Sales alone can understate demand on days when the shop sells out.

# The cost of a missed sale

## Model and information set

Before opening, the manager chooses a quantity q from 60, 80, 100, 120, 140 units. Demand D takes those same values with probabilities 10%, 25%, 35%, 20%, 10%, respectively. Both lists are exercise assumptions. The baseline is fixed before sampling.

We charge for every leftover and every unfilled unit. Daily loss in USD equals max(q - D, 0) + 4 max(D - q, 0). For each order we average the five losses with their stated probabilities. The check uses expected sales E[min(q, D)] to recover expected leftovers and unmet demand separately.

## Table 1. Daily outcomes by order

| Order (units) | Loss (USD) | Stockout | Simulated (USD) |
| --- | --- | --- | --- |
| 60 | 156.00 | 90% | 155.532 |
| 80 | 86.00 | 65% | 85.427 |
| 100 | 41.00 | 30% | 40.607 |
| 120 | 31.00 | 10% | 31.002 |
| 140 | 41.00 | 0% | 41.117 |

Stockout risk is the chance that demand exceeds the order. Moving from 120 to 140 units avoids the remaining stockouts at an additional expected cost of 10.00 USD per day. No other order improves either option without worsening the other objective.

## Paired simulation

We reused each independent draw across all orders (seed 2027). The paired standard error at 120 units was 0.323 USD. For each order we bounded the sampling error by R sqrt(log(2m/0.05)/(2n)), with R the full range of savings across demand states, m the number of orders and n the draw count. Hoeffding's inequality [1] and a union bound give simultaneous coverage of at least 95%.

# Choosing a service level

![Figure 1. Daily cost and stockout risk for the same five orders.](policies.svg)

## Sensitivity to the shortage charge

For penalties of 1, 2, 4, 8, 12 USD per missed unit, the cost-minimizing orders are 100, 100, 120, 120, 140 units, respectively. With the original penalty, we scale each objective to its range across all five choices. A cost weight of 0.75 favors 120 units. Equal weights favor the safer option. These weights express preferences and may count part of the shortage penalty twice.

## Conclusion

For minimum loss, choose 120 units. Daily loss averages 31.00 USD and the expected saving is 10.00 USD. With equal weights, choose 140 units at a daily cost of 41.00 USD. Review both the demand distribution and the penalty before transferring this result to another shop.

OpenAI Codex [2] assisted with the exercise, code and report.

## References

[1] W. Hoeffding (1963). Probability Inequalities for Sums of Bounded Random Variables. JASA 58, 13-30. doi.org/10.1080/01621459.1963.10500830

[2] OpenAI. Codex, AI coding assistant. openai.com/codex/

# Report on Use of AI Tools

## Scope of this training example

OpenAI Codex helped construct the synthetic inputs, implement the inventory model and tests, and write the English report and figure code. The model revision and a complete interaction transcript are unavailable in this exercise.

## Verification and limits

The software compares two formulas for expected loss and records the paired simulation. Those checks cannot establish that the chosen demand distribution describes a real shop. No team has certified the model, sources or disclosure.

This is a practice document. It does not reproduce an official Summary Sheet template or a complete competition AI log. For a live entry, record actual tools, versions, dates, uses, required inputs and outputs, citations and human review from the start of the work.
