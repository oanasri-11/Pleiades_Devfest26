const PALETTE = {
  open: "#2c6477",
  partial: "#d4881e",
  fulfilled: "#25705a",
};

function numVal(v) {
  if (v == null) return 0;
  const n = Number(String(v).replace(/,/g, "").trim());
  return Number.isFinite(n) && n >= 0 ? n : 0;
}

function isSuppressed(v) {
  return String(v ?? "").trim() === "—";
}

export function StatsCharts({ rows }) {
  if (!rows || rows.length === 0) return null;

  const data = rows.map((r) => {
    const region = String(r[0] || "Region");
    const open = numVal(r[1]);
    const partial = numVal(r[2]);
    const fulfilled = numVal(r[3]);
    const suppressed = isSuppressed(r[1]) || isSuppressed(r[2]) || isSuppressed(r[3]);
    const total = open + partial + fulfilled;
    return { region, open, partial, fulfilled, total, suppressed };
  });

  const sumOpen = data.reduce((a, d) => a + d.open, 0);
  const sumPartial = data.reduce((a, d) => a + d.partial, 0);
  const sumFulfilled = data.reduce((a, d) => a + d.fulfilled, 0);
  const grandTotal = sumOpen + sumPartial + sumFulfilled;

  const sorted = [...data].sort((a, b) => b.total - a.total);
  const maxTotal = Math.max(1, ...sorted.map((d) => d.total));

  // SVG stacked bar chart geometry
  const rowH = 34;
  const labelW = 112;
  const valueW = 48;
  const chartW = 540;
  const plotW = chartW - labelW - valueW;
  const svgH = sorted.length * rowH + 24;

  // SVG donut geometry
  const radius = 56;
  const strokeW = 20;
  const circ = 2 * Math.PI * radius;
  const safeTotal = grandTotal || 1;
  const segs = [
    { key: "open", label: "Open", val: sumOpen, color: PALETTE.open },
    { key: "partial", label: "Partial", val: sumPartial, color: PALETTE.partial },
    { key: "fulfilled", label: "Fulfilled", val: sumFulfilled, color: PALETTE.fulfilled },
  ];

  let offset = 0;
  const arcs = segs.map((s) => {
    const len = (s.val / safeTotal) * circ;
    const arc = { ...s, len, dashoffset: -offset };
    offset += len;
    return arc;
  });

  const pct = (n) => (grandTotal > 0 ? `${Math.round((n / grandTotal) * 100)}%` : "0%");

  return (
    <section className="stats-viz" aria-label="Regional statistics charts">
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Total Needs Reported</div>
          <div className="kpi-val num">{grandTotal.toLocaleString()}</div>
          <div className="kpi-sub">{data.length} regions covered</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            <span className="legend-dot" style={{ background: PALETTE.open }} /> Open Needs
          </div>
          <div className="kpi-val num">{sumOpen.toLocaleString()}</div>
          <div className="kpi-sub">{pct(sumOpen)} of reported needs</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            <span className="legend-dot" style={{ background: PALETTE.partial }} /> Partially Covered
          </div>
          <div className="kpi-val num">{sumPartial.toLocaleString()}</div>
          <div className="kpi-sub">{pct(sumPartial)} in progress</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            <span className="legend-dot" style={{ background: PALETTE.fulfilled }} /> Fulfilled
          </div>
          <div className="kpi-val num">{sumFulfilled.toLocaleString()}</div>
          <div className="kpi-sub">{pct(sumFulfilled)} completed</div>
        </div>
      </div>

      <div className="charts-grid">
        <div className="chart-card">
          <div className="chart-head">
            <div>
              <h2>Needs by Region</h2>
              <p className="muted">Stacked count of reported open, partial, and fulfilled needs</p>
            </div>
            <div className="chart-legend">
              <span><i style={{ background: PALETTE.open }} /> Open</span>
              <span><i style={{ background: PALETTE.partial }} /> Partial</span>
              <span><i style={{ background: PALETTE.fulfilled }} /> Fulfilled</span>
            </div>
          </div>
          <div className="chart-svg-wrap">
            <svg
              viewBox={`0 0 ${chartW} ${svgH}`}
              role="img"
              aria-label="Stacked horizontal bar chart of needs by Algerian region"
              className="chart-svg"
            >
              {[0.25, 0.5, 0.75, 1].map((t) => {
                const gx = labelW + plotW * t;
                return (
                  <g key={t}>
                    <line x1={gx} y1={4} x2={gx} y2={svgH - 18} stroke="#ddd9ca" strokeDasharray="3 3" />
                    <text x={gx} y={svgH - 4} textAnchor="middle" fontSize="10" fill="#6d6f67">
                      {Math.round(maxTotal * t)}
                    </text>
                  </g>
                );
              })}
              {sorted.map((d, i) => {
                const y = i * rowH + 8;
                const barH = 18;
                const wOpen = (d.open / maxTotal) * plotW;
                const wPartial = (d.partial / maxTotal) * plotW;
                const wFulfilled = (d.fulfilled / maxTotal) * plotW;
                const x1 = labelW + wOpen;
                const x2 = x1 + wPartial;
                const totalW = wOpen + wPartial + wFulfilled;
                return (
                  <g key={d.region}>
                    <text
                      x={labelW - 10}
                      y={y + 13}
                      textAnchor="end"
                      fontSize="12"
                      fontWeight="500"
                      fill="#1d221c"
                    >
                      {d.region.length > 14 ? `${d.region.slice(0, 13)}…` : d.region}
                    </text>
                    <rect
                      x={labelW}
                      y={y}
                      width={plotW}
                      height={barH}
                      rx={4}
                      fill="#ece9de"
                    />
                    {wOpen > 0 && (
                      <rect x={labelW} y={y} width={wOpen} height={barH} fill={PALETTE.open}>
                        <title>{`${d.region}: ${d.open} open`}</title>
                      </rect>
                    )}
                    {wPartial > 0 && (
                      <rect x={x1} y={y} width={wPartial} height={barH} fill={PALETTE.partial}>
                        <title>{`${d.region}: ${d.partial} partial`}</title>
                      </rect>
                    )}
                    {wFulfilled > 0 && (
                      <rect x={x2} y={y} width={wFulfilled} height={barH} fill={PALETTE.fulfilled}>
                        <title>{`${d.region}: ${d.fulfilled} fulfilled`}</title>
                      </rect>
                    )}
                    <text
                      x={labelW + totalW + 8}
                      y={y + 13}
                      fontSize="11.5"
                      fontWeight="600"
                      fill="#424840"
                    >
                      {d.total}{d.suppressed ? "*" : ""}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>
          {data.some((d) => d.suppressed) && (
            <p className="muted" style={{ fontSize: 12, marginTop: 6 }}>
              * Totals exclude privacy-suppressed buckets ("—").
            </p>
          )}
        </div>

        <div className="chart-card chart-donut-card">
          <div className="chart-head">
            <div>
              <h2>Coverage Share</h2>
              <p className="muted">Overall breakdown across reported needs</p>
            </div>
          </div>
          <div className="donut-wrap">
            <svg viewBox="0 0 160 160" width="160" height="160" role="img" aria-label="Overall coverage share donut chart">
              <circle cx="80" cy="80" r={radius} fill="none" stroke="#ece9de" strokeWidth={strokeW} />
              {grandTotal > 0 && arcs.map((a) => (
                a.len > 0 && (
                  <circle
                    key={a.key}
                    cx="80"
                    cy="80"
                    r={radius}
                    fill="none"
                    stroke={a.color}
                    strokeWidth={strokeW}
                    strokeDasharray={`${a.len} ${circ - a.len}`}
                    strokeDashoffset={a.dashoffset}
                    transform="rotate(-90 80 80)"
                  >
                    <title>{`${a.label}: ${a.val} (${pct(a.val)})`}</title>
                  </circle>
                )
              ))}
              <text x="80" y="76" textAnchor="middle" fontSize="22" fontWeight="700" fill="#1d221c">
                {grandTotal.toLocaleString()}
              </text>
              <text x="80" y="94" textAnchor="middle" fontSize="11" fill="#6d6f67">
                Total needs
              </text>
            </svg>
            <div className="donut-rows">
              {segs.map((s) => (
                <div key={s.key} className="donut-row">
                  <span className="donut-lbl">
                    <i style={{ background: s.color }} />
                    {s.label}
                  </span>
                  <span className="num">
                    <strong>{s.val.toLocaleString()}</strong> ({pct(s.val)})
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
