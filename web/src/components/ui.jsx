import { Link } from "react-router-dom";
import { parseCell } from "../lib/links.js";

export const Icon = ({ name, size = "", mirror = false, label }) => (
  <span className={`icon ${size} ${mirror ? "mirror" : ""}`} aria-hidden={label ? undefined : true} aria-label={label}>{name}</span>
);

// The brand-sheet lockup, cropped to the logotype (x 90..450, y 180..350 of the 1344px sheet).
export function Logo({ width = 140 }) {
  const k = width / 360;
  return (
    <span className="logo" style={{ width, height: 170 * k }} role="img" aria-label="غيث">
      <img src="/assets/gaith-brand-sheet.webp" alt="" style={{ width: 1344 * k, left: -90 * k, top: -180 * k }} />
    </span>
  );
}

// Status is a colored dot plus text, never color alone. IDs and codes are isolated LTR runs.
export function Cell({ v }) {
  const { text, tone, dir } = parseCell(v);
  return (
    <span className="stat">
      <span className={`dot ${tone}`} aria-hidden="true" />
      <bdi dir={dir} className="num">{text}</bdi>
    </span>
  );
}

export const Banner = ({ tone = "info", icon, children }) => (
  <div className={`banner ${tone}`} role={tone === "err" ? "alert" : "status"}><Icon name={icon} /><span>{children}</span></div>
);

export const Btn = ({ to, onClick, kind = "", lg, block, children, ...rest }) => {
  const cls = `btn ${kind} ${lg ? "lg" : ""} ${block ? "block" : ""}`;
  return to ? <Link to={to} className={cls} {...rest}>{children}</Link> : <button type="button" className={cls} onClick={onClick} {...rest}>{children}</button>;
};

export const Skeleton = () => <div className="skel" role="status" aria-label="جارٍ التحميل"><i /><i /><i /><i /><i /></div>;

export const Blocked = ({ icon, title, body, action }) => (
  <div className="block"><Icon name={icon} size="xl" /><h2>{title}</h2><p>{body}</p>
    {action && <div style={{ marginTop: 16 }}><Btn to={action.to} lg>{action.label}</Btn></div>}</div>
);

export const Chips = ({ items, value, onPick, small, label }) => (
  <div className="chips" role="group" aria-label={label}>
    {items.map(([k, l]) => <button key={k} type="button" className={`chip ${small ? "sm" : ""}`} aria-pressed={value === k} onClick={() => onPick(k)}>{l}</button>)}
  </div>
);
