import { Callout, Grid, Page, Section, Segmented, Text, useGrokTheme, useState } from "grok/canvas";
import type { ReactNode } from "grok/canvas";

const DATA = {} as unknown as Brief;

type Brief = {
  meta: { slot: string; quiet: boolean };
  verdict: { mode: "push" | "hold" | "recover"; line: string };
  registry: { id: string; cls: string; metric: string; n: number; early: boolean }[];
  c: Block[];
  angles: { fingerprint: string; title: string; takeaway: string; caveat: string }[];
  chat: string[];
  candidates: { fingerprint: string; novelty: number; evidence: unknown; summary: string }[];
};

type Block = { id: string; [key: string]: unknown };
type Row = { [key: string]: unknown };
type Ink = {
  text: string;
  muted: string;
  border: string;
  surface: string;
  series: [string, string, string, string];
  warn: string;
  up: string;
  down: string;
};
type Segment = { label: string; value: string };

const WIDTH = 720;
const WEEK = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"];
const DASH = ["", "6 3", "2 2", "8 3 2 3"];

function pick(source: unknown, path: string[]): string | undefined {
  let current = source;
  for (const key of path) {
    if (current == null || typeof current !== "object") return undefined;
    current = (current as Record<string, unknown>)[key];
  }
  return typeof current === "string" && current.trim() !== "" ? current : undefined;
}

function seriesOf(theme: unknown): [string, string, string, string] | undefined {
  const candidates = [
    pick(theme, ["dataviz"]),
    pick(theme, ["chart"]),
    (theme as { color?: { dataviz?: unknown } } | null)?.color?.dataviz,
  ];
  for (const candidate of [theme && (theme as { dataviz?: unknown }).dataviz, ...candidates]) {
    if (!Array.isArray(candidate)) continue;
    const colors = candidate.filter((item): item is string => typeof item === "string" && item !== "");
    if (colors.length >= 4) return [colors[0], colors[1], colors[2], colors[3]];
  }
  return undefined;
}

function tones(theme: unknown): Ink {
  const series = seriesOf(theme) ?? ["#0f766e", "#b45309", "#1d4ed8", "#6d28d9"];
  return {
    text: pick(theme, ["text"]) ?? pick(theme, ["color", "text", "primary"]) ?? "#1c1917",
    muted: pick(theme, ["textMuted"]) ?? pick(theme, ["color", "text", "secondary"]) ?? "#57534e",
    border: pick(theme, ["border"]) ?? pick(theme, ["color", "border"]) ?? "#d6d3d1",
    surface: pick(theme, ["fill"]) ?? pick(theme, ["color", "background", "secondary"]) ?? "#f5f5f4",
    series,
    warn: pick(theme, ["warning"]) ?? "#b45309",
    up: series[0],
    down: "#9a3412",
  };
}

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function numList(value: unknown): (number | null)[] {
  return Array.isArray(value) ? value.map(num) : [];
}

function strList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function rowsOf(value: unknown): Row[] {
  if (!Array.isArray(value)) return [];
  return value.filter(
    (item): item is Row => typeof item === "object" && item !== null && !Array.isArray(item),
  );
}

function findBlock(id: string): Block | undefined {
  if (!Array.isArray(DATA.c)) return undefined;
  return DATA.c.find((item) => item != null && item.id === id);
}

function mark(id: string, source: Block | undefined): { n: number; early: boolean } {
  const row = Array.isArray(DATA.registry) ? DATA.registry.find((item) => item.id === id) : undefined;
  const counted = num(source?.n);
  const early = typeof source?.early === "boolean" ? source.early : (row?.early ?? false);
  return { n: counted == null ? (row?.n ?? 0) : counted, early };
}

function fmt(value: number | null, digits = 1): string {
  if (value == null) return "missing";
  const factor = 10 ** digits;
  return String(Math.round(value * factor) / factor);
}

function shortDay(iso: string): string {
  const parsed = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return iso.slice(5);
  return `${WEEK[parsed.getUTCDay()]} ${parsed.getUTCDate()}`;
}

function isWeekend(iso: string): boolean {
  const day = new Date(`${iso}T00:00:00Z`).getUTCDay();
  return day === 0 || day === 6;
}

function clock(minutes: number, origin: number): string {
  const rounded = Math.round(origin + minutes) % 1440;
  const wrapped = rounded < 0 ? rounded + 1440 : rounded;
  return `${Math.floor(wrapped / 60)}:${String(wrapped % 60).padStart(2, "0")}`;
}

function aria(title: string, kind: string, n: number, early: boolean): string {
  return `${title} ${kind} chart, n ${n}${early ? ", early signal" : ""}`;
}

function extent(values: (number | null)[], extra: number[]): { min: number; max: number } {
  const present = values.filter((item): item is number => item != null).concat(extra);
  const min = Math.min(...present);
  const max = Math.max(...present);
  if (!Number.isFinite(min) || !Number.isFinite(max) || min === max) {
    const center = Number.isFinite(min) ? min : 0;
    return { min: center - 1, max: center + 1 };
  }
  const pad = (max - min) * 0.1;
  return { min: min - pad, max: max + pad };
}

function xPoint(index: number, count: number, padL: number, padR: number): number {
  const right = WIDTH - padR;
  if (count <= 1) return (padL + right) / 2;
  return padL + ((right - padL) * index) / (count - 1);
}

function xColumn(index: number, count: number, padL: number, padR: number): { cx: number; w: number } {
  const slot = (WIDTH - padL - padR) / Math.max(count, 1);
  return { cx: padL + slot * index + slot / 2, w: Math.max(4, slot * 0.62) };
}

function yMap(min: number, max: number, height: number, padB = 32): (value: number) => number {
  const span = max - min || 1;
  const inner = height - 16 - padB;
  return (value) => 16 + inner * (1 - (value - min) / span);
}

function linePaths(
  values: (number | null)[],
  x: (index: number) => number,
  y: (value: number) => number,
): string[] {
  const paths: string[] = [];
  let commands: string[] = [];
  values.forEach((value, index) => {
    if (value == null) {
      if (commands.length) paths.push(commands.join(" "));
      commands = [];
      return;
    }
    const verb = commands.length ? "L" : "M";
    commands.push(`${verb}${x(index).toFixed(1)} ${y(value).toFixed(1)}`);
  });
  if (commands.length) paths.push(commands.join(" "));
  return paths;
}

function Paths(props: { paths: string[]; color: string; width: number; dash?: string }): ReactNode {
  return props.paths.map((d, index) => (
    <path
      key={index}
      d={d}
      fill="none"
      stroke={props.color}
      strokeWidth={props.width}
      strokeDasharray={props.dash}
    />
  ));
}

function Frame(props: {
  title: string;
  n: number;
  early: boolean;
  caption: string;
  ink: Ink;
  children?: ReactNode;
}): ReactNode {
  return (
    <div
      style={{
        marginBottom: 18,
        paddingLeft: 10,
        borderLeft: `3px solid ${props.early ? props.ink.warn : "transparent"}`,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "baseline" }}>
        <span style={{ color: props.ink.text, fontWeight: 600 }}>{props.title}</span>
        <span style={{ color: props.early ? props.ink.warn : props.ink.muted, fontSize: 13 }}>
          {`n ${props.n}${props.early ? ", early signal" : ""}`}
        </span>
      </div>
      {props.children}
      <p style={{ color: props.ink.muted, fontSize: 13, margin: "6px 0 0" }}>{props.caption}</p>
    </div>
  );
}

function Plot(props: {
  label: string;
  height: number;
  children: ReactNode;
  chart?: string;
  type?: string;
  cls?: string;
}): ReactNode {
  return (
    <svg
      role="img"
      aria-label={props.label}
      viewBox={`0 0 ${WIDTH} ${props.height}`}
      width="100%"
      style={{ display: "block" }}
      data-chart={props.chart}
      data-type={props.type}
      data-class={props.cls}
    >
      {props.children}
    </svg>
  );
}

function YEnds(props: { min: number; max: number; y: (value: number) => number; ink: Ink; digits?: number }): ReactNode {
  return (
    <g>
      <text x={40} y={props.y(props.max) + 3} textAnchor="end" fill={props.ink.muted} fontSize={10}>
        {fmt(props.max, props.digits ?? 1)}
      </text>
      <text x={40} y={props.y(props.min)} textAnchor="end" fill={props.ink.muted} fontSize={10}>
        {fmt(props.min, props.digits ?? 1)}
      </text>
    </g>
  );
}

function XDays(props: { days: string[]; x: (index: number) => number; y: number; ink: Ink }): ReactNode {
  return props.days.map((day, index) => (
    <text key={`${day}-${index}`} x={props.x(index)} y={props.y} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
      {shortDay(day)}
    </text>
  ));
}

function FatigueChart(props: { ink: Ink }): ReactNode {
  const block = findBlock("fatigue");
  if (!block) return null;
  const { n, early } = mark("fatigue", block);
  const days = strList(block.days);
  const index = numList(block.index);
  const ewma = numList(block.ewma);
  const count = Math.max(days.length, index.length, ewma.length);
  const height = 188;
  const span = extent(index.concat(ewma), [-0.5, 0.75]);
  const y2 = yMap(span.min, span.max, height);
  const x = (i: number) => xPoint(i, count, 48, 72);
  const regime = block.regime;
  const regimeIndex =
    regime != null && typeof regime === "object" ? num((regime as Row).i) : null;
  const debt = numList(block.debt3);
  const lastDebt = debt.length ? debt[debt.length - 1] : null;
  return (
    <Frame
      title="Fatigue index"
      n={n}
      early={early}
      ink={props.ink}
      caption={`Hold sits between -0.5 and 0.75. Recover is above the band and push is below. Three-day debt ${fmt(lastDebt, 2)}. A marker names a level shift.`}
    >
      <Plot label={aria("Fatigue index", "line", n, early)} height={height} chart="fatigue" type="line" cls="trend">
        <rect
          x={48}
          width={WIDTH - 48 - 72}
          y={y2(0.75)}
          height={Math.max(0, y2(-0.5) - y2(0.75))}
          fill={props.ink.series[0]}
          fillOpacity={0.12}
        />
        <line x1={48} x2={WIDTH - 72} y1={y2(0)} y2={y2(0)} stroke={props.ink.border} />
        <YEnds min={span.min} max={span.max} y={y2} ink={props.ink} />
        <Paths paths={linePaths(index, x, y2)} color={props.ink.series[2]} width={1.5} />
        <Paths paths={linePaths(ewma, x, y2)} color={props.ink.text} width={2.5} />
        {index.map((value, i) =>
          value == null ? null : (
            <circle key={i} cx={x(i)} cy={y2(value)} r={i === index.length - 1 ? 4.5 : 2.2} fill={props.ink.series[2]} />
          ),
        )}
        {regimeIndex != null ? (
          <g>
            <line x1={x(regimeIndex)} x2={x(regimeIndex)} y1={16} y2={height - 32} stroke={props.ink.warn} strokeDasharray="3 3" />
            <text x={x(regimeIndex) + 4} y={28} fill={props.ink.warn} fontSize={10}>
              level shift
            </text>
          </g>
        ) : null}
        <text x={WIDTH - 68} y={y2(index[index.length - 1] ?? 0)} fill={props.ink.series[2]} fontSize={11}>
          index
        </text>
        <text x={WIDTH - 68} y={y2(ewma[ewma.length - 1] ?? 0)} fill={props.ink.text} fontSize={11}>
          smoothed
        </text>
        <text x={WIDTH - 68} y={y2(0.75) - 2} fill={props.ink.muted} fontSize={10}>
          recover
        </text>
        <text x={WIDTH - 68} y={(y2(0.75) + y2(-0.5)) / 2} fill={props.ink.muted} fontSize={10}>
          hold
        </text>
        <text x={WIDTH - 68} y={y2(-0.5) + 12} fill={props.ink.muted} fontSize={10}>
          push
        </text>
        <XDays days={days} x={x} y={height - 10} ink={props.ink} />
        <text x={x(count - 1)} y={y2(index[index.length - 1] ?? 0) - 8} textAnchor="middle" fill={props.ink.series[2]} fontSize={10}>
          today
        </text>
      </Plot>
    </Frame>
  );
}

function ZChart(props: { ink: Ink }): ReactNode {
  const block = findBlock("zlines");
  if (!block) return null;
  const { n, early } = mark("zlines", block);
  const days = strList(block.days);
  const fields = [
    ["hrv", "HRV z"],
    ["rhr_min", "Resting heart rate z"],
    ["temp", "Temperature z"],
    ["readiness", "Readiness z"],
  ] as const;
  const anomalies = rowsOf(block.anomalies);
  const height = 112;
  return (
    <Frame
      title="Adverse z-scores"
      n={n}
      early={early}
      ink={props.ink}
      caption="Higher is worse. HRV and readiness are already inverted. A ring marks an anomaly, and a heavier ring is the adverse direction. Missing nights are gaps."
    >
      {fields.map(([key, title], seriesIndex) => {
        const values = numList(block[key]).map((value) => (value == null ? null : Math.max(-3, Math.min(3, value))));
        const y = yMap(-3, 3, height, 28);
        const x = (i: number) => xPoint(i, Math.max(values.length, 1), 48, 16);
        const hits = anomalies.filter((item) => item.metric === key);
        return (
          <Plot
            key={key}
            label={aria(title, "line", n, early)}
            height={height}
            chart="zlines"
            type="line"
            cls="trend"
          >
            <text x={48} y={14} fill={props.ink.text} fontSize={12}>
              {title}
            </text>
            <line x1={48} x2={WIDTH - 16} y1={y(0)} y2={y(0)} stroke={props.ink.border} />
            <YEnds min={-3} max={3} y={y} ink={props.ink} digits={0} />
            <Paths paths={linePaths(values, x, y)} color={props.ink.series[seriesIndex]} width={1.75} dash={DASH[seriesIndex]} />
            {values.map((value, i) =>
              value == null ? null : (
                <circle key={i} cx={x(i)} cy={y(value)} r={2} fill={props.ink.series[seriesIndex]} />
              ),
            )}
            {hits.map((hit, hitIndex) => {
              const at = num(hit.i);
              if (at == null || values[at] == null) return null;
              const adverse = hit.adv === true;
              return (
                <circle
                  key={hitIndex}
                  cx={x(at)}
                  cy={y(values[at] as number)}
                  r={adverse ? 6 : 4.5}
                  fill="none"
                  stroke={adverse ? props.ink.down : props.ink.text}
                  strokeWidth={adverse ? 2.5 : 1.25}
                />
              );
            })}
            <XDays days={days} x={x} y={height - 8} ink={props.ink} />
          </Plot>
        );
      })}
    </Frame>
  );
}

function StressChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("stress_balance", props.block);
  const days = strList(props.block.days);
  const balance = numList(props.block.balance);
  const stress = numList(props.block.stress_min);
  const recovery = numList(props.block.recovery_min);
  if (days.length === 0) {
    return (
      <Frame title="Stress balance" n={n} early={early} ink={props.ink} caption="No stress days to draw." />
    );
  }
  const span = extent(balance, [0]);
  const height = 200;
  const y = yMap(span.min, span.max, height, 46);
  const zero = y(0);
  return (
    <Frame
      title="Stress balance, minutes"
      n={n}
      early={early}
      ink={props.ink}
      caption="Each column is recovery minutes minus stress minutes. The two counts sit under the day. Positive is more recovery than stress."
    >
      <Plot label={aria("Stress balance", "columns", n, early)} height={height} chart="stress_balance" type="columns" cls="derived">
        <line x1={48} x2={WIDTH - 16} y1={zero} y2={zero} stroke={props.ink.border} />
        <text x={WIDTH - 12} y={zero - 6} textAnchor="end" fill={props.ink.up} fontSize={10}>
          more recovery
        </text>
        <text x={WIDTH - 12} y={zero + 12} textAnchor="end" fill={props.ink.down} fontSize={10}>
          more stress
        </text>
        <YEnds min={span.min} max={span.max} y={y} ink={props.ink} digits={0} />
        {balance.map((value, index) => {
          const slot = xColumn(index, balance.length, 48, 16);
          const stressMin = stress[index];
          const recoveryMin = recovery[index];
          if (value == null) {
            return (
              <g key={index}>
                <text x={slot.cx} y={height - 30} textAnchor="middle" fill={props.ink.muted} fontSize={9}>
                  {`${fmt(stress[index], 0)}/${fmt(recovery[index], 0)}`}
                </text>
                <text x={slot.cx} y={height - 8} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
                  {shortDay(days[index] ?? "")}
                </text>
              </g>
            );
          }
          const top = y(Math.max(value, 0));
          const bottom = y(Math.min(value, 0));
          return (
            <g key={index}>
              <rect x={slot.cx - slot.w / 2} y={top} width={slot.w} height={Math.max(1, bottom - top)} fill={value >= 0 ? props.ink.up : props.ink.down} />
              <text x={slot.cx} y={height - 30} textAnchor="middle" fill={props.ink.muted} fontSize={9}>
                {`${fmt(stressMin, 0)}/${fmt(recoveryMin, 0)}`}
              </text>
              <text x={slot.cx} y={height - 8} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
                {shortDay(days[index] ?? "")}
              </text>
            </g>
          );
        })}
      </Plot>
    </Frame>
  );
}

function SleepChart(props: { ink: Ink }): ReactNode {
  const block = findBlock("sleep_goal");
  if (!block) return null;
  const { n, early } = mark("sleep_goal", block);
  const days = strList(block.days);
  const gap = numList(block.gap_h);
  const cumulative = numList(block.cumulative_h);
  const span = extent(gap, [0]);
  const height = 176;
  const y = yMap(span.min, span.max, height);
  const x = (i: number) => xPoint(i, Math.max(cumulative.length, 1), 48, 16);
  const lineSpan = extent(cumulative, [0]);
  const yLine = yMap(lineSpan.min, lineSpan.max, height);
  return (
    <Frame
      title="Sleep gap, hours"
      n={n}
      early={early}
      ink={props.ink}
      caption={`Daily gap against the configured target. Weekend columns are outlined. Weekday met ${fmt(num(block.weekday_met), 0)} of ${fmt(num(block.weekday_nights), 0)}, net ${fmt(num(block.weekday_net_h), 2)} h. Weekend met ${fmt(num(block.weekend_met), 0)} of ${fmt(num(block.weekend_nights), 0)}, net ${fmt(num(block.weekend_net_h), 2)} h.`}
    >
      <Plot label={aria("Sleep gap", "columns", n, early)} height={height} chart="sleep_goal" type="columns" cls="balance">
        <line x1={48} x2={WIDTH - 16} y1={y(0)} y2={y(0)} stroke={props.ink.border} />
        <YEnds min={span.min} max={span.max} y={y} ink={props.ink} />
        {gap.map((value, index) => {
          if (value == null) return null;
          const slot = xColumn(index, gap.length, 48, 16);
          const weekend = isWeekend(days[index] ?? "");
          const top = y(Math.max(value, 0));
          const bottom = y(Math.min(value, 0));
          return (
            <rect
              key={index}
              x={slot.cx - slot.w / 2}
              y={top}
              width={slot.w}
              height={Math.max(1, bottom - top)}
              fill={weekend ? "none" : value >= 0 ? props.ink.up : props.ink.down}
              stroke={weekend ? props.ink.series[1] : "none"}
              strokeWidth={weekend ? 2 : 0}
            />
          );
        })}
        <XDays days={days} x={(i) => xColumn(i, gap.length, 48, 16).cx} y={height - 10} ink={props.ink} />
      </Plot>
      <Plot label={aria("Cumulative sleep gap", "line", n, early)} height={height}>
        <line x1={48} x2={WIDTH - 16} y1={yLine(0)} y2={yLine(0)} stroke={props.ink.border} />
        <YEnds min={lineSpan.min} max={lineSpan.max} y={yLine} ink={props.ink} />
        <Paths paths={linePaths(cumulative, x, yLine)} color={props.ink.text} width={2} />
        <text x={WIDTH - 12} y={yLine(cumulative[cumulative.length - 1] ?? 0)} textAnchor="end" fill={props.ink.text} fontSize={11}>
          cumulative
        </text>
        <XDays days={days} x={x} y={height - 10} ink={props.ink} />
      </Plot>
    </Frame>
  );
}

function ClockChart(props: {
  ink: Ink;
  title: string;
  values: (number | null)[];
  days: string[];
  median: number | null;
  origin: number;
  chart?: string;
  type?: string;
  cls?: string;
  n: number;
  early: boolean;
}): ReactNode {
  const present = props.values.filter((item): item is number => item != null);
  const span = extent(present, props.median == null ? [] : [props.median]);
  const height = 160;
  const y = yMap(span.min, span.max, height);
  const x = (i: number) => xPoint(i, Math.max(props.values.length, 1), 48, 16);
  return (
    <div>
      <Plot
        label={aria(props.title, "scatter", props.n, props.early)}
        height={height}
        chart={props.chart}
        type={props.type}
        cls={props.cls}
      >
        <text x={48} y={14} fill={props.ink.text} fontSize={12}>
          {props.title}
        </text>
        {props.median != null ? (
          <g>
            <line x1={48} x2={WIDTH - 16} y1={y(props.median)} y2={y(props.median)} stroke={props.ink.text} strokeDasharray="4 3" />
            <text x={WIDTH - 12} y={y(props.median) - 4} textAnchor="end" fill={props.ink.text} fontSize={10}>
              {`median ${clock(props.median, props.origin)}`}
            </text>
          </g>
        ) : null}
        <YEnds min={span.min} max={span.max} y={y} ink={props.ink} digits={0} />
        {props.values.map((value, index) => {
          if (value == null) return null;
          const weekend = isWeekend(props.days[index] ?? "");
          return weekend ? (
            <rect key={index} x={x(index) - 3.5} y={y(value) - 3.5} width={7} height={7} fill={props.ink.series[1]} />
          ) : (
            <circle key={index} cx={x(index)} cy={y(value)} r={3.5} fill={props.ink.series[2]} />
          );
        })}
        <XDays days={props.days} x={x} y={height - 8} ink={props.ink} />
      </Plot>
    </div>
  );
}

function RegularityChart(props: { ink: Ink }): ReactNode {
  const block = findBlock("regularity");
  if (!block) return null;
  const { n, early } = mark("regularity", block);
  const days = strList(block.days);
  const bed = numList(block.bed_min);
  const wake = numList(block.wake_min);
  return (
    <Frame
      title="Bedtime and wake"
      n={n}
      early={early}
      ink={props.ink}
      caption={`Squares are weekend nights. Bedtime spread ${fmt(num(block.bed_sd_min), 0)} min, wake spread ${fmt(num(block.wake_sd_min), 0)} min, social jet lag ${fmt(num(block.social_jet_lag_min), 0)} min. Missing times are gaps.`}
    >
      <ClockChart
        ink={props.ink}
        title="Bedtime"
        values={bed}
        days={days}
        median={num(block.bed_median_min)}
        origin={18 * 60}
        chart="regularity"
        type="scatter"
        cls="derived"
        n={n}
        early={early}
      />
      <ClockChart
        ink={props.ink}
        title="Wake"
        values={wake}
        days={days}
        median={num(block.wake_median_min)}
        origin={0}
        n={n}
        early={early}
      />
    </Frame>
  );
}

function fanPaths(
  low: (number | null)[],
  high: (number | null)[],
  x: (index: number) => number,
  y: (value: number) => number,
): string[] {
  const paths: string[] = [];
  let start = -1;
  const flush = (end: number) => {
    if (start < 0 || end <= start) return;
    let d = "";
    for (let index = start; index < end; index += 1) {
      const value = high[index];
      if (value == null) continue;
      d += `${d ? "L" : "M"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`;
    }
    for (let index = end - 1; index >= start; index -= 1) {
      const value = low[index];
      if (value == null) continue;
      d += `L${x(index).toFixed(1)} ${y(value).toFixed(1)}`;
    }
    paths.push(`${d}Z`);
    start = -1;
  };
  low.forEach((value, index) => {
    if (value == null || high[index] == null) flush(index);
    else if (start < 0) start = index;
  });
  flush(low.length);
  return paths;
}

function ForecastPanel(props: { ink: Ink; title: string; payload: Row; n: number; early: boolean; target?: boolean }): ReactNode {
  const days = strList(props.payload.days);
  const yhat = numList(props.payload.yhat);
  const low = numList(props.payload.low);
  const high = numList(props.payload.high);
  const target = props.target ? numList(props.payload.target_h) : [];
  const span = extent(yhat.concat(low, high, target), []);
  const height = 150;
  const y = yMap(span.min, span.max, height);
  const count = Math.max(days.length, yhat.length, 1);
  const x = (i: number) => xPoint(i, count, 36, 12);
  const mae = num(props.payload.mae);
  const naive = num(props.payload.mae_naive);
  const relation = mae != null && naive != null && mae < naive ? "better than" : "not better than";
  const goals = numList(props.payload.p_goal);
  const goalText = goals.length
    ? ` Chance of meeting the target: ${goals.map((item) => (item == null ? "missing" : `${Math.round(item * 100)} percent`)).join(", ")}.`
    : "";
  return (
    <div>
      <Plot label={aria(props.title, "line", props.n, props.early)} height={height} chart="forecast" type="line" cls="forecast">
        <text x={36} y={14} fill={props.ink.text} fontSize={12}>
          {props.title}
        </text>
        {fanPaths(low, high, x, y).map((d, index) => (
          <path key={index} d={d} fill={props.ink.series[2]} fillOpacity={0.18} stroke="none" />
        ))}
        <Paths paths={linePaths(yhat, x, y)} color={props.ink.text} width={2} />
        {props.target ? <Paths paths={linePaths(target, x, y)} color={props.ink.series[1]} width={1.5} dash="4 3" /> : null}
        {yhat.map((value, index) =>
          value == null ? null : <circle key={index} cx={x(index)} cy={y(value)} r={3.5} fill={props.ink.text} />,
        )}
        <text x={x(count - 1)} y={y(yhat[yhat.length - 1] ?? span.max) - 6} textAnchor="end" fill={props.ink.text} fontSize={10}>
          forecast
        </text>
        {props.target ? (
          <text x={x(0)} y={y(target[0] ?? span.min) - 4} fill={props.ink.series[1]} fontSize={10}>
            target
          </text>
        ) : null}
        <XDays days={days} x={x} y={height - 8} ink={props.ink} />
      </Plot>
      <p style={{ color: props.ink.muted, fontSize: 12, margin: "4px 0 0" }}>
        {`Error ${fmt(mae, 2)} is ${relation} the naive mean ${fmt(naive, 2)}.${goalText}`}
      </p>
    </div>
  );
}

function ForecastChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("forecast", props.block);
  const panels = (
    [
      ["readiness", "Readiness", false],
      ["hrv", "HRV", false],
      ["total_h", "Sleep hours", true],
    ] as const
  ).flatMap(([key, title, target]) => {
    const payload = props.block[key];
    if (payload == null || typeof payload !== "object" || Array.isArray(payload)) return [];
    return [{ key, title, target, payload: payload as Row }];
  });
  if (panels.length === 0) {
    return <Frame title="Next nights" n={n} early={early} ink={props.ink} caption="No forecast was fit." />;
  }
  return (
    <Frame
      title="Next nights"
      n={n}
      early={early}
      ink={props.ink}
      caption="The band is the 80 percent interval. The line is the point forecast. There is no observed history in this block."
    >
      <Grid>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12 }}>
          {panels.map((panel) => (
            <ForecastPanel
              key={panel.key}
              ink={props.ink}
              title={panel.title}
              payload={panel.payload}
              n={n}
              early={early}
              target={panel.target}
            />
          ))}
        </div>
      </Grid>
    </Frame>
  );
}

function ForestChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("forest", props.block);
  const tests = rowsOf(props.block.tests);
  if (tests.length === 0) {
    return <Frame title="Habit associations" n={n} early={early} ink={props.ink} caption="No habit tests to draw." />;
  }
  const height = 28 + tests.length * 36;
  const padL = 168;
  const x = (value: number) => padL + ((WIDTH - padL - 64) * (Math.max(-4, Math.min(4, value)) + 4)) / 8;
  return (
    <Frame
      title="Habit associations"
      n={n}
      early={early}
      ink={props.ink}
      caption="Left of zero is lower with the habit. Right is higher. These are associations. A heavier line marks q below 0.2. A hollow point has fewer than 5 days on one side."
    >
      <Plot label={aria("Habit associations", "bars", n, early)} height={height} chart="forest" type="bars" cls="effect">
        <line x1={x(0)} x2={x(0)} y1={8} y2={height - 8} stroke={props.ink.border} />
        <text x={x(-4)} y={14} fill={props.ink.muted} fontSize={10}>
          -4
        </text>
        <text x={x(4)} y={14} textAnchor="end" fill={props.ink.muted} fontSize={10}>
          4
        </text>
        {tests.map((test, index) => {
          const g = num(test.g);
          const low = num(test.ci_low);
          const high = num(test.ci_high);
          const q = num(test.q);
          const nWith = num(test.n_with) ?? 0;
          const nWithout = num(test.n_without) ?? 0;
          const thin = nWith < 5 || nWithout < 5;
          const strong = q != null && q < 0.2;
          const y = 32 + index * 36;
          const exposure = typeof test.exposure === "string" ? test.exposure : "Habit";
          const outcome = typeof test.outcome === "string" ? test.outcome : "";
          return (
            <g key={index}>
              <text x={8} y={y + 4} fill={props.ink.text} fontSize={11}>
                {`${exposure} on ${outcome}`}
              </text>
              {g != null && low != null && high != null ? (
                <line
                  x1={x(low)}
                  x2={x(high)}
                  y1={y}
                  y2={y}
                  stroke={strong ? props.ink.text : props.ink.muted}
                  strokeWidth={strong ? 3 : 1.5}
                />
              ) : null}
              {g != null ? (
                <circle
                  cx={x(g)}
                  cy={y}
                  r={5}
                  fill={thin ? props.ink.surface : strong ? props.ink.warn : props.ink.series[2]}
                  stroke={props.ink.text}
                />
              ) : null}
              <text x={WIDTH - 8} y={y + 4} textAnchor="end" fill={props.ink.muted} fontSize={10}>
                {`${nWith}/${nWithout}`}
              </text>
            </g>
          );
        })}
      </Plot>
    </Frame>
  );
}

function LagChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("lagmap", props.block);
  const cells = rowsOf(props.block.cells);
  const lags = [...new Set(cells.map((cell) => num(cell.lag)).filter((item): item is number => item != null))].sort(
    (a, b) => a - b,
  );
  const [lag, setLag] = useState(String(lags[0] ?? 1));
  const selected = Number(lag);
  const shown = cells.filter((cell) => num(cell.lag) === selected);
  const predictors: string[] = [];
  const outcomes: string[] = [];
  for (const cell of shown) {
    if (typeof cell.predictor === "string" && !predictors.includes(cell.predictor)) predictors.push(cell.predictor);
    if (typeof cell.outcome === "string" && !outcomes.includes(cell.outcome)) outcomes.push(cell.outcome);
  }
  if (shown.length === 0) {
    return <Frame title="Lagged correlations" n={n} early={early} ink={props.ink} caption="No lagged pairs to draw." />;
  }
  const padL = 120;
  const padT = 28;
  const height = padT + predictors.length * 48 + 16;
  const innerW = WIDTH - padL - 16;
  const cellW = innerW / Math.max(outcomes.length, 1);
  const cellH = 48;
  return (
    <Frame
      title="Lagged correlations"
      n={n}
      early={early}
      ink={props.ink}
      caption="Fill is Spearman rho. A darker box is a stronger association. An outline marks q below 0.2. An empty cell has no rho. These are associations."
    >
      {lags.length > 1 ? (
        <Segmented
          options={lags.map((item) => ({ label: `Lag ${item}`, value: String(item) }))}
          value={lag}
          onChange={setLag}
        />
      ) : null}
      <Plot label={aria("Lagged correlations", "heatmap", n, early)} height={height} chart="lagmap" type="heatmap" cls="correlation">
        {outcomes.map((outcome, index) => (
          <text key={outcome} x={padL + cellW * index + cellW / 2} y={16} textAnchor="middle" fill={props.ink.text} fontSize={11}>
            {outcome}
          </text>
        ))}
        {predictors.map((predictor, row) => (
          <text key={predictor} x={padL - 8} y={padT + row * cellH + cellH / 2} textAnchor="end" fill={props.ink.text} fontSize={11}>
            {predictor}
          </text>
        ))}
        {shown.map((cell, index) => {
          const row = predictors.indexOf(String(cell.predictor));
          const column = outcomes.indexOf(String(cell.outcome));
          if (row < 0 || column < 0) return null;
          const rho = num(cell.rho);
          const q = num(cell.q);
          const x = padL + column * cellW + 4;
          const y = padT + row * cellH + 4;
          const positive = rho != null && rho >= 0;
          return (
            <g key={index}>
              <rect
                x={x}
                y={y}
                width={cellW - 8}
                height={cellH - 12}
                fill={rho == null ? "none" : positive ? props.ink.up : props.ink.down}
                fillOpacity={rho == null ? 0 : Math.min(0.85, Math.max(0.12, Math.abs(rho)))}
                stroke={q != null && q < 0.2 ? props.ink.text : props.ink.border}
                strokeWidth={q != null && q < 0.2 ? 2.5 : 1}
              />
              <text x={x + (cellW - 8) / 2} y={y + (cellH - 12) / 2 + 4} textAnchor="middle" fill={props.ink.text} fontSize={11}>
                {rho == null ? `n ${fmt(num(cell.n), 0)}` : fmt(rho, 2)}
              </text>
            </g>
          );
        })}
      </Plot>
    </Frame>
  );
}

function DoseChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("dose", props.block);
  const means = rowsOf(props.block.means);
  const outcomes: string[] = [];
  for (const mean of means) {
    if (typeof mean.outcome === "string" && !outcomes.includes(mean.outcome)) outcomes.push(mean.outcome);
  }
  const [outcome, setOutcome] = useState(outcomes[0] ?? "hrv");
  const contrasts = rowsOf(props.block.contrasts).filter((item) => item.outcome === outcome);
  const contrast = contrasts[0];
  const contrastText = contrast
    ? ` Early phases minus the rest: ${fmt(num(contrast.diff), 2)} (n ${fmt(num(contrast.n_early), 0)} and ${fmt(num(contrast.n_rest), 0)}).`
    : "";
  const note = typeof props.block.note === "string" ? props.block.note : "Configured cycle.";
  if (means.length === 0) {
    return <Frame title="Configured cycle" n={n} early={early} ink={props.ink} caption={note} />;
  }
  const selected = means.filter((item) => item.outcome === outcome);
  const amounts: number[] = [];
  for (const mean of selected) {
    const amount = num(mean.amount);
    if (amount != null && !amounts.includes(amount)) amounts.push(amount);
  }
  const values = selected.map((item) => num(item.mean_z));
  const span = extent(values, [0]);
  const height = 176;
  const y = yMap(span.min, span.max, height);
  const x = (phase: number) => xPoint(phase, 7, 48, 56);
  return (
    <Frame
      title="Configured cycle"
      n={n}
      early={early}
      ink={props.ink}
      caption={`${note} Lines are mean z by phase. Point size follows n. Amounts are configuration levels.${contrastText} This does not advise a change of amount.`}
    >
      {outcomes.length > 1 ? (
        <Segmented
          options={outcomes.map((item) => ({ label: item, value: item }))}
          value={outcome}
          onChange={setOutcome}
        />
      ) : null}
      <Plot label={aria("Configured cycle", "line", n, early)} height={height} chart="dose" type="line" cls="dose_phase">
        <line x1={48} x2={WIDTH - 56} y1={y(0)} y2={y(0)} stroke={props.ink.border} />
        <YEnds min={span.min} max={span.max} y={y} ink={props.ink} />
        {amounts.map((amount, seriesIndex) => {
          const byPhase: (number | null)[] = [null, null, null, null, null, null, null];
          const sizes: (number | null)[] = [null, null, null, null, null, null, null];
          for (const mean of selected) {
            if (num(mean.amount) !== amount) continue;
            const phase = num(mean.phase);
            if (phase == null || phase < 0 || phase > 6) continue;
            byPhase[phase] = num(mean.mean_z);
            sizes[phase] = num(mean.n);
          }
          return (
            <g key={amount}>
              <Paths paths={linePaths(byPhase, x, y)} color={props.ink.series[seriesIndex % 4]} width={2} dash={DASH[seriesIndex % 4]} />
              {byPhase.map((value, phase) =>
                value == null ? null : (
                  <circle
                    key={phase}
                    cx={x(phase)}
                    cy={y(value)}
                    r={3 + Math.min(sizes[phase] ?? 1, 12) * 0.35}
                    fill={props.ink.series[seriesIndex % 4]}
                  />
                ),
              )}
              <text x={WIDTH - 52} y={y(byPhase[6] ?? byPhase[byPhase.length - 1] ?? 0)} fill={props.ink.series[seriesIndex % 4]} fontSize={11}>
                {`amount ${amount}`}
              </text>
            </g>
          );
        })}
        {[0, 1, 2, 3, 4, 5, 6].map((phase) => (
          <text key={phase} x={x(phase)} y={height - 10} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
            {`p${phase}`}
          </text>
        ))}
      </Plot>
    </Frame>
  );
}

function WeightChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("weight", props.block);
  const days = strList(props.block.days);
  const kg = numList(props.block.kg);
  const slope = num(props.block.weekly_slope);
  const present = kg.filter((item): item is number => item != null);
  if (present.length === 0) {
    return <Frame title="Weight, kg" n={n} early={early} ink={props.ink} caption="No weight points to draw." />;
  }
  const span = extent(present, []);
  const height = 176;
  const y = yMap(span.min, span.max, height);
  const x = (i: number) => xPoint(i, Math.max(kg.length, 1), 48, 16);
  const origin = days[0] ?? "";
  const offsets = days.map((day) => {
    const t = Date.parse(`${day}T00:00:00Z`);
    const o = Date.parse(`${origin}T00:00:00Z`);
    return Number.isNaN(t) || Number.isNaN(o) ? null : (t - o) / 86400000;
  });
  const pairs = offsets.flatMap((offset, index) => {
    const value = kg[index];
    return offset == null || value == null ? [] : [{ offset, value, index }];
  });
  const meanOffset = pairs.reduce((sum, item) => sum + item.offset, 0) / Math.max(pairs.length, 1);
  const meanKg = pairs.reduce((sum, item) => sum + item.value, 0) / Math.max(pairs.length, 1);
  const note = typeof props.block.note === "string" ? ` ${props.block.note}` : "";
  let fit: string | null = null;
  if (slope != null && pairs.length >= 2) {
    const perDay = slope / 7;
    const yAt = (offset: number) => meanKg + perDay * (offset - meanOffset);
    const first = pairs[0];
    const last = pairs[pairs.length - 1];
    if (first != null && last != null) {
      fit = `M${x(first.index).toFixed(1)} ${y(yAt(first.offset)).toFixed(1)} L${x(last.index).toFixed(1)} ${y(yAt(last.offset)).toFixed(1)}`;
    }
  }
  return (
    <Frame
      title="Weight, kg"
      n={n}
      early={early}
      ink={props.ink}
      caption={`Weekly slope ${fmt(slope, 2)} kg, interval ${fmt(num(props.block.slope_low), 2)} to ${fmt(num(props.block.slope_high), 2)}. The line uses that slope through the mean of the points.${note}`}
    >
      <Plot label={aria("Weight", "scatter", n, early)} height={height} chart="weight" type="scatter" cls="trend">
        <YEnds min={span.min} max={span.max} y={y} ink={props.ink} />
        {fit != null ? <path d={fit} fill="none" stroke={props.ink.text} strokeWidth={1.75} /> : null}
        {fit != null ? (
          <text x={WIDTH - 12} y={20} textAnchor="end" fill={props.ink.text} fontSize={11}>
            fitted
          </text>
        ) : null}
        {kg.map((value, index) =>
          value == null ? null : <circle key={index} cx={x(index)} cy={y(value)} r={4} fill={props.ink.series[0]} />,
        )}
        <XDays days={days} x={x} y={height - 10} ink={props.ink} />
      </Plot>
    </Frame>
  );
}

function ExperimentChart(props: { ink: Ink; block: Block }): ReactNode {
  const { n, early } = mark("experiment", props.block);
  const slots = rowsOf(props.block.slots);
  const nights = slots.map((slot) => num(slot.night_h));
  const baseline = num(props.block.baseline_night_h);
  const title = typeof props.block.title === "string" ? props.block.title : "Experiment";
  const protocol = typeof props.block.protocol === "string" ? props.block.protocol : "";
  const status = typeof props.block.status === "string" ? props.block.status : "";
  const active = status === "active" ? ` Day ${fmt(num(props.block.day), 0)} of ${fmt(num(props.block.of), 0)}.` : "";
  const review = typeof props.block.review === "string" ? props.block.review : "";
  if (slots.length === 0) {
    return <Frame title={title} n={n} early={early} ink={props.ink} caption="No protocol days to draw." />;
  }
  const span = extent(nights, baseline == null ? [] : [baseline]);
  const height = 196;
  const y = yMap(span.min, span.max, height, 48);
  const word: Record<string, string> = { ok: "ok", outside: "out", none: "none" };
  return (
    <Frame
      title={title}
      n={n}
      early={early}
      ink={props.ink}
      caption={`${protocol} Status ${status}.${active} Review ${review}. Baseline night ${fmt(baseline, 2)} h, latency ${fmt(num(props.block.baseline_lat_min), 0)} min. Evaluation night ${fmt(num(props.block.eval_night_h), 2)} h, latency ${fmt(num(props.block.eval_lat_min), 0)} min. Adherent ${fmt(num(props.block.adherent), 0)} of ${fmt(num(props.block.tracked), 0)}. Filled columns met the window.`}
    >
      <Plot label={aria(title, "columns", n, early)} height={height} chart="experiment" type="columns" cls="experiment">
        <YEnds min={span.min} max={span.max} y={y} ink={props.ink} />
        {baseline != null ? (
          <g>
            <line x1={48} x2={WIDTH - 16} y1={y(baseline)} y2={y(baseline)} stroke={props.ink.text} strokeDasharray="4 3" />
            <text x={WIDTH - 12} y={y(baseline) - 4} textAnchor="end" fill={props.ink.text} fontSize={10}>
              baseline
            </text>
          </g>
        ) : null}
        {slots.map((slot, index) => {
          const slotX = xColumn(index, slots.length, 48, 16);
          const night = nights[index];
          const adherence = slot.adherence;
          const label = adherence == null ? "open" : (word[String(adherence)] ?? String(adherence));
          const day = typeof slot.day === "string" ? shortDay(slot.day) : "";
          if (night == null) {
            return (
              <g key={index}>
                <circle
                  cx={slotX.cx}
                  cy={y(baseline ?? span.min)}
                  r={4}
                  fill="none"
                  stroke={props.ink.muted}
                  strokeDasharray={adherence == null ? undefined : "2 2"}
                />
                <text x={slotX.cx} y={height - 28} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
                  {label}
                </text>
                <text x={slotX.cx} y={height - 10} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
                  {day}
                </text>
              </g>
            );
          }
          const top = y(night);
          const bottom = y(span.min);
          const outside = adherence === "outside";
          const missed = adherence === "none";
          const open = adherence == null;
          return (
            <g key={index}>
              <rect
                x={slotX.cx - slotX.w / 2}
                y={top}
                width={slotX.w}
                height={Math.max(1, bottom - top)}
                fill={adherence === "ok" ? props.ink.up : "none"}
                stroke={outside || missed ? props.ink.down : open ? props.ink.muted : "none"}
                strokeWidth={outside || missed || open ? 2 : 0}
                strokeDasharray={missed ? "3 2" : undefined}
              />
              <text x={slotX.cx} y={height - 28} textAnchor="middle" fill={props.ink.text} fontSize={10}>
                {label}
              </text>
              <text x={slotX.cx} y={height - 10} textAnchor="middle" fill={props.ink.muted} fontSize={10}>
                {day}
              </text>
            </g>
          );
        })}
      </Plot>
    </Frame>
  );
}

function Notes(): ReactNode {
  const calendar = findBlock("calendar");
  const periods = findBlock("periods");
  if (!calendar && !periods) return null;
  const bits: string[] = [];
  if (typeof calendar?.note === "string") bits.push(calendar.note);
  for (const item of rowsOf(periods?.items)) {
    const name = typeof item.name === "string" ? item.name : "Period";
    const end = typeof item.end === "string" ? item.end : "missing";
    bits.push(`${name} ends ${end}. Days before ${fmt(num(item.before), 0)}, days after ${fmt(num(item.after), 0)}.`);
  }
  return (
    <Section heading="Context">
      <Text>{bits.join(" ")}</Text>
    </Section>
  );
}

function Verdict(): ReactNode {
  const mode = DATA.verdict.mode;
  const tone = mode === "push" ? "success" : mode === "recover" ? "warning" : "info";
  const extra = (DATA.chat ?? []).filter((line) => line !== DATA.verdict.line);
  return (
    <Section heading="Verdict">
      <Callout tone={tone} lead={mode}>
        {DATA.verdict.line}
      </Callout>
      {extra.map((line, index) => (
        <Text key={index}>{line}</Text>
      ))}
    </Section>
  );
}

function Angles(): ReactNode {
  if (DATA.meta.quiet) {
    return (
      <Section heading="Quiet day">
        <Text>Nothing in the day's findings is worth highlighting.</Text>
      </Section>
    );
  }
  const angles = DATA.angles ?? [];
  if (angles.length === 0) {
    return (
      <Section heading="No angle today">
        <Text>No finding is highlighted. The charts below still describe the day.</Text>
      </Section>
    );
  }
  return (
    <Section heading="Angle">
      {angles.slice(0, 2).map((angle) => (
        <Callout key={angle.fingerprint} tone="info" lead={angle.title}>
          {`${angle.takeaway} ${angle.caveat}`}
        </Callout>
      ))}
    </Section>
  );
}

export default function BriefCanvas(): ReactNode {
  const ink = tones(useGrokTheme());
  if (!Array.isArray(DATA.c) || DATA.meta == null || DATA.verdict == null) {
    return (
      <Page title="Oura Lab daily brief" width="wide">
        <Section heading="Brief">
          <Text>No brief is loaded.</Text>
        </Section>
      </Page>
    );
  }
  const stress = findBlock("stress_balance");
  const forecast = findBlock("forecast");
  const forest = findBlock("forest");
  const lagmap = findBlock("lagmap");
  const dose = findBlock("dose");
  const weight = findBlock("weight");
  const experiment = findBlock("experiment");
  const showForecast =
    forecast != null && ["readiness", "hrv", "total_h"].some((key) => forecast[key] != null);
  return (
    <Page title="Oura Lab daily brief" width="wide" summary={DATA.verdict.line}>
      <Verdict />
      <Angles />
      {findBlock("fatigue") || findBlock("zlines") ? (
        <Section heading="Fatigue">
          <FatigueChart ink={ink} />
          <ZChart ink={ink} />
        </Section>
      ) : null}
      {stress ? (
        <Section heading="Stress and recovery">
          <StressChart ink={ink} block={stress} />
        </Section>
      ) : null}
      {findBlock("sleep_goal") || findBlock("regularity") ? (
        <Section heading="Sleep">
          <SleepChart ink={ink} />
          <RegularityChart ink={ink} />
        </Section>
      ) : null}
      {showForecast && forecast ? (
        <Section heading="Forecast">
          <ForecastChart ink={ink} block={forecast} />
        </Section>
      ) : null}
      {forest || lagmap ? (
        <Section heading="Associations">
          {forest ? <ForestChart ink={ink} block={forest} /> : null}
          {lagmap ? <LagChart ink={ink} block={lagmap} /> : null}
        </Section>
      ) : null}
      {dose ? (
        <Section heading="Configured cycle">
          <DoseChart ink={ink} block={dose} />
        </Section>
      ) : null}
      {weight ? (
        <Section heading="Weight">
          <WeightChart ink={ink} block={weight} />
        </Section>
      ) : null}
      {experiment ? (
        <Section heading="Experiment">
          <ExperimentChart ink={ink} block={experiment} />
        </Section>
      ) : null}
      <Notes />
      <Section heading="Method" collapsible>
        <Text>
          Robust baselines, a two-sided CUSUM, exponential smoothing, permutation tests with
          Benjamini-Hochberg q-values, and Spearman lags. Figures are descriptive. They are not a
          cause and they are not medical advice.
        </Text>
      </Section>
    </Page>
  );
}
