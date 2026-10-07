import { useMemo, useState } from "react";
import { line } from "d3-shape";
import { scaleLinear } from "d3-scale";
import type { ScorePoint } from "../../api/client";

interface Props {
  points: ScorePoint[];
  passMinimum: number;
  blockBelow: number;
  incidentRunIds: Set<string>;
}

const WIDTH = 1000;
const HEIGHT = 350;
const PLOT = { left: 64, right: 950, top: 26, bottom: 280 };

export default function ScoreTrendChart({ points, passMinimum, blockBelow, incidentRunIds }: Props) {
  const [active, setActive] = useState<number | null>(null);
  const x = useMemo(() => scaleLinear().domain([0, Math.max(points.length - 1, 1)]).range([PLOT.left, PLOT.right]), [points.length]);
  const y = useMemo(() => scaleLinear().domain([0, 100]).range([PLOT.bottom, PLOT.top]), []);
  const path = useMemo(() => line<ScorePoint>().x((_, index) => x(index)).y((item) => y(item.score))(points) ?? "", [points, x, y]);
  const activePoint = active === null ? null : points[active];
  const ticks = [...new Set([0, blockBelow, passMinimum, 100])].sort((a, b) => a - b);

  if (!points.length) return <div className="empty-line">NO QUALITY RUNS YET. RUN THE DEMO TO BUILD A TREND.</div>;
  return <div className="chart-frame on-black">
    <svg className="trend-svg" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-labelledby="trend-title trend-desc">
      <title id="trend-title">Quality score by gate run</title>
      <desc id="trend-desc">The score trend includes configured pass and block thresholds. Square points can be focused for run details. An outer marker means an incident was opened.</desc>
      <defs>
        <pattern id="warn-hatch" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M-2 2L2 -2 M0 8L8 0 M6 10L10 6" stroke="var(--color-orange)" strokeWidth="1" /></pattern>
        <pattern id="block-hatch" width="8" height="8" patternUnits="userSpaceOnUse"><path d="M-2 2L2 -2 M0 8L8 0 M6 10L10 6" stroke="var(--color-white)" strokeWidth="1" /></pattern>
      </defs>
      <rect x={PLOT.left} y={PLOT.top} width={PLOT.right - PLOT.left} height={y(passMinimum) - PLOT.top} fill="var(--color-white-05)" />
      <rect x={PLOT.left} y={y(passMinimum)} width={PLOT.right - PLOT.left} height={y(blockBelow) - y(passMinimum)} fill="url(#warn-hatch)" />
      <rect x={PLOT.left} y={y(blockBelow)} width={PLOT.right - PLOT.left} height={PLOT.bottom - y(blockBelow)} fill="url(#block-hatch)" />
      {ticks.map((tick) => <g key={tick}>
        <line x1={PLOT.left} x2={PLOT.right} y1={y(tick)} y2={y(tick)} stroke="var(--color-white-20)" strokeDasharray={tick === passMinimum || tick === blockBelow ? "8 6" : undefined} />
        <text x={PLOT.left - 12} y={y(tick) + 4} textAnchor="end" className="chart-axis">{tick}</text>
        {(tick === passMinimum || tick === blockBelow) && <text x={PLOT.right} y={y(tick) - 7} textAnchor="end" className="chart-threshold">{tick === passMinimum ? `PASS ${passMinimum}` : `BLOCK ${blockBelow}`}</text>}
      </g>)}
      <path d={path} fill="none" stroke="var(--color-orange)" strokeWidth="3" strokeLinejoin="miter" />
      {points.map((point, index) => <g key={point.run_id} onMouseEnter={() => setActive(index)} onMouseLeave={() => setActive(null)} onFocus={() => setActive(index)} onBlur={() => setActive(null)}>
        {incidentRunIds.has(point.run_id) && <rect x={x(index) - 8} y={y(point.score) - 8} width="16" height="16" fill="none" stroke="var(--color-white)" strokeWidth="2" />}
        <rect x={x(index) - 4} y={y(point.score) - 4} width="8" height="8" fill={point.decision === "PASS" ? "var(--color-orange)" : "var(--color-white)"} stroke={point.decision === "BLOCK" ? "var(--color-orange)" : "var(--color-black)"} strokeWidth="2" tabIndex={0} role="button" aria-label={`${point.dataset_name}, version ${point.version}, score ${Math.round(point.score)}, ${point.decision}${incidentRunIds.has(point.run_id) ? ", incident opened" : ""}`} />
        <title>{`${point.dataset_name} v${point.version}: ${point.score.toFixed(1)} / 100, ${point.decision}`}</title>
      </g>)}
      <text x={PLOT.left} y={HEIGHT - 24} className="chart-axis">OLDER RUNS</text>
      <text x={PLOT.right} y={HEIGHT - 24} textAnchor="end" className="chart-axis">NEWER RUNS</text>
    </svg>
    {activePoint && <div className="chart-tooltip" role="tooltip"><strong>{activePoint.dataset_name} / V{activePoint.version}</strong><span>{activePoint.score.toFixed(1)} / 100 · {activePoint.decision}</span><time>{new Date(activePoint.created_at).toLocaleString()}</time></div>}
    <table className="visually-hidden"><caption>Quality score trend data</caption><thead><tr><th>Dataset</th><th>Version</th><th>Score</th><th>Decision</th><th>Created</th></tr></thead><tbody>{points.map((point) => <tr key={point.run_id}><td>{point.dataset_name}</td><td>{point.version}</td><td>{point.score}</td><td>{point.decision}</td><td>{point.created_at}</td></tr>)}</tbody></table>
  </div>;
}
