import { Link } from "react-router-dom";
import { parseCell } from "../lib/links.js";
import logoSvg from "../../public/assets/logo.svg?raw";

const cleanLogoSvg = logoSvg.replace(/\srole="img"\s+aria-label="[^"]*"/, ' aria-hidden="true"');

export const Icon = ({ name, size = "", mirror = false, label }) => (
  <span className={`icon ${size} ${mirror ? "mirror" : ""}`} aria-hidden={label ? undefined : true} aria-label={label}>{name}</span>
);

export function Logo({ width = 140 }) {
  return (
    <span
      className="logo"
      style={{ width }}
      role="img"
      aria-label="GAITH"
      dangerouslySetInnerHTML={{ __html: cleanLogoSvg }}
    />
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

export const Skeleton = () => <div className="skel" role="status" aria-label="Loading"><i /><i /><i /><i /><i /></div>;

export const Blocked = ({ icon, title, body, action }) => (
  <div className="block"><Icon name={icon} size="xl" /><h2>{title}</h2><p>{body}</p>
    {action && <div style={{ marginTop: 16 }}><Btn to={action.to} lg>{action.label}</Btn></div>}</div>
);

export const Chips = ({ items, value, onPick, small, label }) => (
  <div className="chips" role="group" aria-label={label}>
    {items.map(([k, l]) => <button key={k} type="button" className={`chip ${small ? "sm" : ""}`} aria-pressed={value === k} onClick={() => onPick(k)}>{l}</button>)}
  </div>
);
