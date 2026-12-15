// Scores rules' verdicts against ground truth and prints the per-run lines and per-rule summaries.
import { median, percentile, type Recording, type Verdict } from './recording.ts';
import { CASES } from './cases.ts';

export type Outcome = 'pass' | 'early' | 'slow' | 'hung' | 'no-gt';
export type Row = { rec: Recording; rule: string; verdict: Verdict; outcome: Outcome; over: number | null };

/**
 * pass: ended at or after the ground truth, within tol ms; early: before it; slow: after tol; hung: the rule hit
 * its own cap or would not end within the recording. no-gt: the effect never finished, so the run is not scored.
 */
export function classify(rec: Recording, rule: string, verdict: Verdict, tol: number): Row {
  // A verdict past the recording's end is one the recording never saw, unless the rule said it ends at its cap.
  const end = verdict.end !== null && (verdict.end <= rec.end || verdict.capped) ? verdict.end : null;
  const over = end !== null && rec.gt !== null ? end - rec.gt : null;
  let outcome: Outcome;
  if (rec.gt === null) outcome = 'no-gt';
  else if (end === null || verdict.capped) outcome = 'hung';
  else if (over! < 0) outcome = 'early';
  else outcome = over! <= tol ? 'pass' : 'slow';
  return { rec, rule, verdict: { ...verdict, end }, outcome, over };
}

const cell = (r: Row) => {
  if (r.outcome === 'no-gt') return 'no-gt';
  if (r.outcome === 'hung') return 'HUNG' + (r.over !== null ? ` ${r.over > 0 ? '+' : ''}${r.over}` : '');
  const label = r.outcome === 'early' ? 'EARLY' : r.outcome;
  return `${label} ${r.over! > 0 ? '+' : ''}${r.over}`;
};

const pad = (s: string | number, n: number) => String(s).padEnd(n);
const title = (id: string) => CASES.find((c) => c.id === id)?.title ?? id;

/** One line per run: the case, variation and tab, when the effect finished, and each rule's outcome and ms over. */
export function lines(rows: Row[], rules: string[]): string {
  const runs = [...new Map(rows.map((r) => [r.rec.id, r.rec])).values()];
  const out = [[pad('case', 5), pad('variation', 20), pad('tab', 4), pad('gt', 7), ...rules.map((r) => pad(r, 16))].join(' ')];
  for (const rec of runs) {
    const gt = rec.gt === null ? '-' : `+${rec.gt - rec.actionEnd}`;
    const cells = rules.map((rule) => pad(cell(rows.find((r) => r.rec === rec && r.rule === rule)!), 16));
    out.push([pad(rec.case, 5), pad(rec.variation, 20), pad(rec.tab, 4), pad(gt, 7), ...cells].join(' '));
  }
  return out.join('\n');
}

function summaryLine(label: string, rows: Row[]): string {
  const n = (o: Outcome) => rows.filter((r) => r.outcome === o).length;
  const overs = rows.filter((r) => r.outcome === 'pass' || r.outcome === 'slow').map((r) => r.over!);
  const fmt = (x: number) => (Number.isNaN(x) ? '-' : String(Math.round(x)));
  return [pad(label, 40), pad(rows.length, 5), pad(n('pass'), 5), pad(n('early'), 6), pad(n('slow'), 5), pad(n('hung'), 5),
    pad(n('no-gt'), 6), pad(fmt(median(overs)), 8), fmt(percentile(overs, 90))].join(' ');
}

/** Per rule: counts of each outcome and the median and p90 ms over the ground truth (of pass and slow runs), in all,
 * by tab and by case. */
export function summary(rows: Row[], rules: string[], tol: number): string {
  const out: string[] = [];
  for (const rule of rules) {
    const mine = rows.filter((r) => r.rule === rule);
    out.push('', `== ${rule} (tolerance ${tol} ms)`,
      [pad('', 40), pad('runs', 5), pad('pass', 5), pad('early', 6), pad('slow', 5), pad('hung', 5), pad('no-gt', 6), pad('med-over', 8), 'p90-over'].join(' '));
    out.push(summaryLine('all', mine));
    for (const tab of ['fg', 'bg']) out.push(summaryLine(tab, mine.filter((r) => r.rec.tab === tab)));
    for (const c of [...new Set(mine.map((r) => r.rec.case))]) {
      for (const tab of ['fg', 'bg']) {
        const sub = mine.filter((r) => r.rec.case === c && r.rec.tab === tab);
        if (sub.length) out.push(summaryLine(`${c} ${tab} ${title(c)}`.slice(0, 40), sub));
      }
    }
  }
  return out.join('\n');
}

/** Per rule, the cases it gets wrong: early and hung runs by tab. */
export function wrong(rows: Row[], rules: string[]): string {
  const out = ['', '== wrong (early or hung runs, fg/bg)', [pad('case', 40), ...rules.map((r) => pad(r, 16))].join(' ')];
  for (const c of [...new Set(rows.map((r) => r.rec.case))]) {
    const cells = rules.map((rule) => {
      const bad = (o: Outcome, tab: string) => rows.filter((r) => r.rule === rule && r.rec.case === c && r.rec.tab === tab && r.outcome === o).length;
      const parts = (['early', 'hung'] as Outcome[]).map((o) => [o, bad(o, 'fg'), bad(o, 'bg')] as const)
        .filter(([, f, b]) => f + b).map(([o, f, b]) => `${o === 'early' ? 'E' : 'H'}${f}/${b}`);
      return pad(parts.join(' ') || '-', 16);
    });
    out.push([pad(`${c} ${title(c)}`.slice(0, 40), 40), ...cells].join(' '));
  }
  return out.join('\n');
}
