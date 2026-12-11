import { Link } from "react-router-dom";
import { Cell } from "./ui.jsx";
import { parseCell } from "../lib/links.js";

// Wide: accessible grid with a horizontal scroll area. Narrow: stacked rows that keep the decision-critical first fields.
export default function DataTable({ cols, rows, to, small, footer = true }) {
  const n = cols.length;
  const grid = { gridTemplateColumns: `minmax(0,1.5fr) ${n > 1 ? `repeat(${n - 1},minmax(0,1fr))` : ""}` };
  
  const dest = (i) => (typeof to === "function" ? to(i) : to);
  const rowProps = (i) => (dest(i) ? { to: dest(i) } : {});
  const row = (i, props, children) => (dest(i) ? <Link key={i} to={dest(i)} {...props}>{children}</Link> : <div key={i} {...props}>{children}</div>);
  return (
    <>
      <div className="tablewrap tbl-wide" tabIndex={0} role="region" aria-label="الجدول، يمكن تمريره أفقياً">
        <div className={`tbl ${small ? "small" : ""}`} role="table">
          <div className="tr head" role="row" style={grid}>{cols.map((c) => <span key={c} role="columnheader">{c}</span>)}</div>
          {rows.map((r, i) => (
            row(i, { className: "tr", role: "row", style: grid }, r.map((c, j) => <span className="cell" role="cell" key={j}><Cell v={c} /></span>))
          ))}
        </div>
      </div>
      <div className="tablewrap tbl-stack">
        {rows.map((r, i) => {
          const Wrap = dest(i) ? Link : "div";
          const first = parseCell(r[0]);
          return (
            <Wrap key={i} className="stack" {...(dest(i) ? { to: dest(i) } : {})}>
              <div className="first"><span className={`dot ${first.tone}`} /><bdi dir={first.dir}>{first.text}</bdi></div>
              {r.slice(1).map((c, j) => <div className="kv" key={j}><span>{cols[j + 1]}</span><Cell v={c} /></div>)}
            </Wrap>
          );
        })}
      </div>
      {footer && !small && <div className="tfoot"><span>المعروض {rows.length} · الصفحة الأولى</span><span>تحميل المزيد (next_cursor)</span></div>}
    </>
  );
}
