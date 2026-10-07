import { useMemo, useState } from "react";
import { max } from "d3-array";
import { scaleBand, scaleLinear } from "d3-scale";
import type { DistributionComparison } from "../../api/client";

const WIDTH = 960;
const HEIGHT = 300;
const PLOT = { left: 52, right: 930, top: 20, bottom: 236 };

export default function DistributionChart({ data }: { data: DistributionComparison }) {
  const [active, setActive] = useState<{ index: number; series: "reference" | "current" } | null>(null);
  const labels = data.bins.map((item) => item.label);
  const largest = max(data.bins, (item) => Math.max(item.reference_count, item.current_count)) ?? 0;
  const x = useMemo(() => scaleBand<string>().domain(labels).range([PLOT.left, PLOT.right]).padding(0.14), [labels.join("|")]);
  const y = useMemo(() => scaleLinear().domain([0, Math.max(1, largest)]).nice().range([PLOT.bottom, PLOT.top]), [largest]);
  const activeBin = active ? data.bins[active.index] : null;
  const groupWidth = x.bandwidth();
  const barWidth = Math.max(2, groupWidth / 2 - 2);

  return <div className="distribution-frame on-black">
    <div className="distribution-legend"><span><i className="legend-reference" />REFERENCE</span><span><i className="legend-current" />CURRENT</span></div>
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="distribution-svg" role="img" aria-label={`${data.kind} distribution for ${data.column}, reference and current versions`}>
      {[0, largest / 2, largest].map((tick) => <g key={tick}><line x1={PLOT.left} x2={PLOT.right} y1={y(tick)} y2={y(tick)} stroke="var(--color-white-20)" /><text x={PLOT.left - 10} y={y(tick) + 4} textAnchor="end" className="chart-axis">{Math.round(tick)}</text></g>)}
      {data.bins.map((bin, index) => {
        const left = x(bin.label) ?? 0;
        const refHeight = PLOT.bottom - y(bin.reference_count);
        const currentHeight = PLOT.bottom - y(bin.current_count);
        return <g key={bin.label}>
          <rect x={left} y={y(bin.reference_count)} width={barWidth} height={refHeight} fill="var(--color-white)" stroke="var(--color-black)" strokeWidth="3" tabIndex={0} role="button" aria-label={`Reference ${bin.label}: ${bin.reference_count}`} onFocus={() => setActive({ index, series: "reference" })} onBlur={() => setActive(null)} onMouseEnter={() => setActive({ index, series: "reference" })} onMouseLeave={() => setActive(null)} />
          <rect x={left + barWidth + 2} y={y(bin.current_count)} width={barWidth} height={currentHeight} fill="var(--color-orange)" stroke="var(--color-black)" strokeWidth="3" tabIndex={0} role="button" aria-label={`Current ${bin.label}: ${bin.current_count}`} onFocus={() => setActive({ index, series: "current" })} onBlur={() => setActive(null)} onMouseEnter={() => setActive({ index, series: "current" })} onMouseLeave={() => setActive(null)} />
          <text x={left + groupWidth / 2} y={PLOT.bottom + 20} textAnchor="middle" className="chart-axis">{bin.label.length > 12 ? `${bin.label.slice(0, 10)}…` : bin.label}</text>
        </g>;
      })}
    </svg>
    {activeBin && active && <div className="chart-tooltip" role="tooltip"><strong>{active.series.toUpperCase()} / {activeBin.label}</strong><span>{activeBin.reference_count} reference / {activeBin.current_count} current</span></div>}
    {data.truncated && <p className="chart-note mono-label">SAMPLE CAPPED AT 10,000 ROWS PER VERSION</p>}
    <table className="visually-hidden"><caption>Distribution counts for {data.column}</caption><thead><tr><th>Bin</th><th>Reference</th><th>Current</th></tr></thead><tbody>{data.bins.map((bin) => <tr key={bin.label}><td>{bin.label}</td><td>{bin.reference_count}</td><td>{bin.current_count}</td></tr>)}</tbody></table>
  </div>;
}
