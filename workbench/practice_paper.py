"""English inventory exercise. One Markdown source, one data table, vector exports."""
import csv

INK, GREEN, RUST = '#172e45', '#00695c', '#a3401c'
CONTROL = '0000000'
AI_TOOL = 'Codex'


def service_row(result):
    choice = next(x for x in result['rankings'] if x['cost_weight'] == 0.5)
    return next(r for r in result['rows'] if r['order'] == min(choice['best_orders']))


def paper(result, data, figure_link):
    """Specific to the bundled experiment. Callers bind input bytes before use."""
    best = next(r for r in result['rows'] if r['order'] == result['best_order'])
    service = service_row(result)
    q, cost = best['order'], best['expected_cost']
    sq, scost = service['order'], service['expected_cost']
    lo, hi = best['paired_ci95']
    x = ', '.join(map(str, data['demand']))
    p = ', '.join(f'{v:.0%}' for v in data['probabilities'])
    sensitivity = ', '.join(str(r['best_orders'][0]) for r in result['sensitivity'])
    prices = ', '.join(map(str, data['shortage_costs']))
    lines = ['| Order (units) | Loss (USD) | Stockout | Simulated (USD) |',
             '| --- | --- | --- | --- |']
    for r in result['rows']:
        lines.append(f"| {r['order']} | {r['expected_cost']:.2f} | {r['stockout_probability']:.0%} | "
                     f"{r['simulated_cost']:.3f} |")
    table = '\n'.join(lines)
    return f"""# Summary Sheet

## A one-day order for a pop-up shop

The shop must order before seeing demand. We compare five quantities under a synthetic demand distribution. Each leftover costs {data['holding_cost']} USD. Each missed sale costs {data['shortage_cost']} USD. There is no second delivery.

## Recommendation

We recommend {q} units to minimize expected loss among the five choices. Expected loss is {cost:.2f} USD per day, compared with {result['baseline_cost']:.2f} USD for the usual {result['baseline']} units. Expected savings are {result['savings']:.2f} USD per day.

## When service matters more

A stockout still occurs on {best['stockout_probability']:.0%} of days under this policy. Equal weights on normalized loss and stockout risk favor {sq} units. That policy costs {scost:.2f} USD per day and covers every demand level in this exercise.

## How much confidence to place in the estimate

We enumerated the demand states and checked the totals by inventory balance. Across {result['trials']:,} paired draws, the estimated saving was {best['paired_savings']:.3f} USD. The simultaneous 95% interval for this comparison was [{lo:.3f}, {hi:.3f}] USD. It measures sampling error under the assumed distribution.

A real store should record lost sales before using this policy. Sales alone can understate demand on days when the shop sells out.

# The cost of a missed sale

## Model and information set

Before opening, the manager chooses a quantity q from {x} units. Demand D takes those same values with probabilities {p}, respectively. Both lists are exercise assumptions. The baseline is fixed before sampling.

We charge for every leftover and every unfilled unit. Daily loss in USD equals max(q - D, 0) + 4 max(D - q, 0). For each order we average the five losses with their stated probabilities. The check uses expected sales E[min(q, D)] to recover expected leftovers and unmet demand separately.

## Table 1. Daily outcomes by order

{table}

Stockout risk is the chance that demand exceeds the order. Moving from {q} to {sq} units avoids the remaining stockouts at an additional expected cost of {scost-cost:.2f} USD per day. No other order improves either option without worsening the other objective.

## Paired simulation

We reused each independent draw across all orders (seed {result['seed']}). The paired standard error at {q} units was {best['paired_se']:.3f} USD. For each order we bounded the sampling error by R sqrt(log(2m/0.05)/(2n)), with R the full range of savings across demand states, m the number of orders and n the draw count. Hoeffding's inequality [1] and a union bound give simultaneous coverage of at least 95%.

# Choosing a service level

![Figure 1. Daily cost and stockout risk for the same five orders.]({figure_link})

## Sensitivity to the shortage charge

For penalties of {prices} USD per missed unit, the cost-minimizing orders are {sensitivity} units, respectively. With the original penalty, we scale each objective to its range across all five choices. A cost weight of 0.75 favors {q} units. Equal weights favor the safer option. These weights express preferences and may count part of the shortage penalty twice.

## Conclusion

For minimum loss, choose {q} units. Daily loss averages {cost:.2f} USD and the expected saving is {result['savings']:.2f} USD. With equal weights, choose {sq} units at a daily cost of {scost:.2f} USD. Review both the demand distribution and the penalty before transferring this result to another shop.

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
"""


def write_table(path, result):
    with path.open('x', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['order_units', 'expected_loss_usd', 'stockout_probability', 'simulated_loss_usd', 'savings_usd'])
        for r in result['rows']:
            writer.writerow([r['order'], r['expected_cost'], r['stockout_probability'], r['simulated_cost'], result['baseline_cost'] - r['expected_cost']])


def chart(fig, path, top):
    """Two aligned axes, one shared order scale. Geometry is in PDF points."""
    with path.open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    orders = [int(r['order_units']) for r in rows]
    w, h = fig.get_size_inches() * 72
    for j, (column, factor, heading, color, marker) in enumerate([
        ('expected_loss_usd', 1, 'Daily loss (USD)', GREEN, 'o'),
        ('stockout_probability', 100, 'Stockout risk (%)', RUST, 's')
    ]):
        ax = fig.add_axes([(76 + j*258)/w, (top-146)/h, 196/w, 118/h])
        values = [float(r[column])*factor for r in rows]
        ax.plot(orders, values, color=color, lw=2, marker=marker, ms=7)
        ax.set_title(heading, loc='left', color=color, fontsize=13, weight='bold', pad=10)
        ax.set_xlabel('Order (units)', fontsize=12, color=INK, labelpad=4)
        ax.set_xticks(orders)
        ax.set_ylim(0, 175 if j == 0 else 100)
        ax.set_yticks([0, 50, 100, 150] if j == 0 else [0, 50, 100])
        ax.margins(x=.09)
        ax.tick_params(colors=INK, labelsize=12, length=0, pad=6)
        ax.grid(axis='y', color='#c8d3dc', linewidth=.8)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_visible(False)
        # Restrict the minimum label to the cost panel. A flat tick at zero
        # otherwise hides the service option at the bottom edge.
        if j == 0:
            i = values.index(min(values))
            ax.annotate(f'{values[i]:.0f}', (orders[i], values[i]), xytext=(0, 9),
                        textcoords='offset points', color=color, ha='center', fontsize=12)
        else:
            ax.lines[0].set_clip_on(False)


def save_chart(path, table):
    from matplotlib.figure import Figure
    import matplotlib as mpl
    with mpl.rc_context({'svg.fonttype': 'none', 'svg.hashsalt': 'inventory-2027'}):
        fig = Figure(figsize=(595/72, 202/72))
        chart(fig, table, 198)
        fig.savefig(path, format='svg', metadata={'Date': None})


def export(source, table, destination):
    """Render only the exercise's small Markdown subset. No TeX or shell commands."""
    import matplotlib as mpl
    from matplotlib.figure import Figure
    from matplotlib.lines import Line2D
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextToPath

    width, height = 595, 842
    measure = TextToPath()
    pages = source.read_text(encoding='utf-8').strip().split('\n\n# ')
    with mpl.rc_context({'pdf.fonttype': 42, 'text.usetex': False}), PdfPages(
        destination, metadata={'CreationDate': None, 'Title': 'One-day inventory | Practice'}
    ) as pdf:
        for no, page in enumerate(pages, 1):
            fig = Figure(figsize=(width/72, height/72))

            def put(x, y, label, size=12, color=INK, weight='normal', family='DejaVu Sans'):
                fig.text(x/width, y/height, label, fontsize=size, color=color,
                         family=family, weight=weight, va='top', parse_math=False)

            def rule(y):
                fig.add_artist(Line2D([50/width, 545/width], [y/height]*2, color='#abc2c6', lw=.9))

            put(50, 813, f'Team # {CONTROL}, Page {no} of {len(pages)}', color=GREEN)
            rule(791)
            title, *blocks = page.split('\n\n')
            put(50, 769, title.removeprefix('# '), 24, INK, 'bold', 'DejaVu Serif')
            y = 724
            for block in blocks:
                if block.startswith('## '):
                    put(50, y, block[3:], 14, GREEN, 'bold')
                    y -= 25
                elif block.startswith('|'):
                    for index, line in enumerate(block.splitlines()):
                        if index == 1:
                            continue
                        for x, label in zip((50, 175, 292, 396), line.strip('|').split('|')):
                            put(x, y, label.strip(), weight='bold' if not index else 'normal')
                        rule(y-17)
                        y -= 23
                    y -= 5
                else:
                    if block.startswith('!['):
                        chart(fig, table, y)
                        y -= 198
                        block = block[2:block.index('](')]
                    font = FontProperties(family='DejaVu Serif', size=12)
                    line = ''
                    for word in block.split() + [None]:
                        test = (line + ' ' + (word or '')).strip()
                        if word is None or measure.get_text_width_height_descent(test, font, False)[0] > 490:
                            put(50, y, line, family='DejaVu Serif')
                            y -= 17
                            line = word or ''
                        else:
                            line = test
                    y -= 12
            if y < 28:
                raise ValueError(f'Practice page {no} overflows. Shorten the text and export again.')
            put(50, 31, 'INVENTORY   /   SYNTHETIC PRACTICE', color=GREEN)
            pdf.savefig(fig)
