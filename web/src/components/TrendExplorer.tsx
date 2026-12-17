"use client";

// 투자자별 누적 순매수 장기 추이 — 시장·기간 선택 + 선 차트 2개(누적 순매수 / 지수 종가).
// 누적·기간 합계·지수 등락률은 발행 측(kr_trend.json)이 계산해 준다. 여기서는 선택한
// 기간의 값을 골라 그리기만 한다(표시 전용). 두 차트는 척도가 달라 축을 공유하지 않고
// 위아래로 나누며, 가리키는 날짜만 함께 움직인다.

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import {
  colorClass,
  longDate,
  price,
  shortDateWeekday,
  signedAmount,
  signedEokShort,
  signedPct,
} from "@/lib/format";
import type { KrTrendFile, TrendInvestor } from "@/lib/types";

const INVESTORS: { key: TrendInvestor; label: string; color: string }[] = [
  { key: "foreign", label: "외국인", color: "var(--trend-foreign)" },
  { key: "institutional", label: "기관", color: "var(--trend-institutional)" },
  { key: "personal", label: "개인", color: "var(--trend-personal)" },
];
const MARKET_ORDER = ["kospi", "kosdaq"];
const PERIOD_ORDER = ["1m", "3m", "6m", "1y"];
const DEFAULT_PERIOD = "3m";

interface Series {
  key: string;
  label: string;
  color: string;
  values: (number | null)[];
}

// 보기 좋은 눈금 간격(1·2·5 × 10ⁿ)으로 축 범위를 잡는다 — 표시용.
function niceTicks(min: number, max: number, target = 4): number[] {
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const raw = (max - min) / target;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * pow).find((s) => s >= raw) ?? raw;
  const ticks: number[] = [];
  for (
    let v = Math.floor(min / step) * step;
    v <= max + step * 0.999;
    v += step
  ) {
    ticks.push(Math.round(v / step) * step);
  }
  return ticks;
}

// x축 라벨: 긴 기간은 달이 바뀌는 첫 거래일, 짧은 기간은 일정 간격의 날짜.
function xTicks(dates: string[]): { i: number; label: string }[] {
  if (dates.length <= 45) {
    const step = Math.max(1, Math.ceil(dates.length / 5));
    return dates
      .map((d, i) => ({ i, label: `${d.slice(5, 7)}/${d.slice(8)}` }))
      .filter((_, i) => i % step === 0);
  }
  const starts = dates
    .map((d, i) => ({ i, d }))
    .filter(({ d, i }) => i > 0 && d.slice(0, 7) !== dates[i - 1].slice(0, 7));
  const every = Math.ceil(starts.length / 6);
  return starts
    .filter((_, k) => k % every === 0)
    .map(({ i, d }) => ({
      i,
      label:
        d.slice(5, 7) === "01"
          ? `${d.slice(2, 4)}년 1월`
          : `${Number(d.slice(5, 7))}월`,
    }));
}

function useWidth(initial: number) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(initial);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) =>
      setWidth(Math.round(entry.contentRect.width)),
    );
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

const M = { top: 10, right: 12, bottom: 24, left: 56 };

function LineChart({
  dates,
  series,
  height,
  includeZero,
  formatTick,
  formatValue,
  hover,
  onHover,
  ariaLabel,
}: {
  dates: string[];
  series: Series[];
  height: number;
  includeZero: boolean;
  formatTick: (v: number) => string;
  formatValue: (v: number | null) => string;
  hover: number | null;
  onHover: (i: number | null) => void;
  ariaLabel: string;
}) {
  const [ref, width] = useWidth(672);
  const n = dates.length;
  const all = series
    .flatMap((s) => s.values)
    .filter((v): v is number => v != null);
  const lo = Math.min(...all, ...(includeZero ? [0] : []));
  const hi = Math.max(...all, ...(includeZero ? [0] : []));
  const ticks = niceTicks(lo, hi);
  const y0 = ticks[0];
  const y1 = ticks[ticks.length - 1];
  const plotW = Math.max(40, width - M.left - M.right);
  const plotH = height - M.top - M.bottom;
  const x = (i: number) => M.left + (n > 1 ? (i / (n - 1)) * plotW : plotW / 2);
  const y = (v: number) => M.top + (1 - (v - y0) / (y1 - y0)) * plotH;

  const path = (values: (number | null)[]) => {
    let d = "";
    let pen = false;
    values.forEach((v, i) => {
      if (v == null) {
        pen = false;
        return;
      }
      d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  };

  const indexAt = (clientX: number, rect: DOMRect) => {
    const ratio = (clientX - rect.left - M.left) / plotW;
    return Math.min(n - 1, Math.max(0, Math.round(ratio * (n - 1))));
  };
  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const cur = hover ?? n - 1;
    onHover(
      Math.min(n - 1, Math.max(0, cur + (e.key === "ArrowLeft" ? -1 : 1))),
    );
  };

  const tipLeft = hover != null && x(hover) > width / 2;

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={ariaLabel}
        tabIndex={0}
        className="block touch-pan-y select-none outline-none focus-visible:ring-2 focus-visible:ring-blue-500 rounded"
        onPointerMove={(e) =>
          onHover(indexAt(e.clientX, e.currentTarget.getBoundingClientRect()))
        }
        onPointerDown={(e) =>
          onHover(indexAt(e.clientX, e.currentTarget.getBoundingClientRect()))
        }
        onPointerLeave={() => onHover(null)}
        onBlur={() => onHover(null)}
        onKeyDown={onKeyDown}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={M.left}
              x2={width - M.right}
              y1={y(t)}
              y2={y(t)}
              stroke={
                includeZero && t === 0
                  ? "var(--trend-zero)"
                  : "var(--trend-grid)"
              }
              strokeWidth={1}
            />
            <text
              x={M.left - 8}
              y={y(t)}
              dy="0.32em"
              textAnchor="end"
              fontSize={11}
              fill="var(--trend-tick)"
              className="tabular-nums"
            >
              {formatTick(t)}
            </text>
          </g>
        ))}
        {xTicks(dates).map(({ i, label }) => (
          <text
            key={i}
            x={x(i)}
            y={height - 6}
            textAnchor={i === 0 ? "start" : "middle"}
            fontSize={11}
            fill="var(--trend-tick)"
          >
            {label}
          </text>
        ))}
        {hover != null && (
          <line
            x1={x(hover)}
            x2={x(hover)}
            y1={M.top}
            y2={M.top + plotH}
            stroke="var(--trend-zero)"
            strokeWidth={1}
          />
        )}
        {series.map((s) => (
          <path
            key={s.key}
            d={path(s.values)}
            fill="none"
            stroke={s.color}
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
          />
        ))}
        {hover != null &&
          series.map((s) => {
            const v = s.values[hover];
            return v == null ? null : (
              <circle
                key={s.key}
                cx={x(hover)}
                cy={y(v)}
                r={4}
                fill={s.color}
                stroke="var(--trend-surface)"
                strokeWidth={2}
              />
            );
          })}
      </svg>
      {hover != null && (
        <div
          className="pointer-events-none absolute top-1 z-10 rounded-md border border-neutral-200 bg-white/95 px-2.5 py-1.5 text-xs shadow-sm dark:border-neutral-700 dark:bg-neutral-900/95"
          style={
            tipLeft ? { right: width - x(hover) + 10 } : { left: x(hover) + 10 }
          }
        >
          <div className="mb-0.5 text-neutral-500 dark:text-neutral-400">
            {dates[hover].slice(0, 4)}년 {shortDateWeekday(dates[hover])}
          </div>
          {series.map((s) => (
            <div
              key={s.key}
              className="flex items-center gap-1.5 whitespace-nowrap"
            >
              <span
                className="inline-block h-0.5 w-3 rounded"
                style={{ background: s.color }}
              />
              <span className="text-neutral-600 dark:text-neutral-300">
                {s.label}
              </span>
              <span className="ml-auto pl-3 font-semibold tabular-nums">
                {formatValue(s.values[hover])}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function Segmented({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { key: string; label: string }[];
  value: string;
  onChange: (key: string) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="inline-flex rounded-lg border border-neutral-200 p-0.5 dark:border-neutral-800"
    >
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          aria-pressed={o.key === value}
          onClick={() => onChange(o.key)}
          className={`rounded-md px-3 py-1 text-sm ${
            o.key === value
              ? "bg-neutral-900 font-medium text-white dark:bg-neutral-100 dark:text-neutral-900"
              : "text-neutral-600 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-800"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function TrendExplorer({ data }: { data: KrTrendFile }) {
  const marketKeys = MARKET_ORDER.filter((k) => data.markets[k]);
  const [marketKey, setMarketKey] = useState(marketKeys[0]);
  const [periodPick, setPeriodPick] = useState(DEFAULT_PERIOD);
  const [hover, setHover] = useState<number | null>(null);

  const market = data.markets[marketKey];
  const periodKeys = PERIOD_ORDER.filter((k) => market.periods[k]);
  // 고른 기간이 이 시장에 없으면(이력 부족) 있는 것 중 가장 긴 기간으로 보여준다.
  const periodKey = market.periods[periodPick]
    ? periodPick
    : periodKeys[periodKeys.length - 1];
  const period = market.periods[periodKey];
  const dates = market.dates.slice(-period.days);
  const close = market.close.slice(-period.days);
  const periodLabel = data.period_labels[periodKey] ?? periodKey;

  const flowSeries: Series[] = INVESTORS.map((inv) => ({
    ...inv,
    values: period.cum[inv.key],
  }));
  const indexSeries: Series[] = [
    {
      key: "close",
      label: `${market.label} 종가`,
      color: "var(--trend-index)",
      values: close,
    },
  ];
  const select = (fn: () => void) => {
    setHover(null);
    fn();
  };

  return (
    <div className="trend-viz">
      <div className="mb-4 flex flex-wrap gap-2">
        <Segmented
          label="시장"
          options={marketKeys.map((k) => ({
            key: k,
            label: data.markets[k].label,
          }))}
          value={marketKey}
          onChange={(k) => select(() => setMarketKey(k))}
        />
        <Segmented
          label="기간"
          options={periodKeys.map((k) => ({
            key: k,
            label: data.period_labels[k] ?? k,
          }))}
          value={periodKey}
          onChange={(k) => select(() => setPeriodPick(k))}
        />
      </div>

      <dl className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {INVESTORS.map((inv) => (
          <div
            key={inv.key}
            className="rounded-xl border border-neutral-200 px-3 py-2 dark:border-neutral-800"
          >
            <dt className="flex items-center gap-1.5 text-xs text-neutral-500 dark:text-neutral-400">
              <span
                className="inline-block h-0.5 w-3 rounded"
                style={{ background: inv.color }}
              />
              {inv.label} {periodLabel} 누적
            </dt>
            <dd
              className={`text-lg font-semibold tabular-nums ${colorClass(period.totals[inv.key])}`}
            >
              {signedEokShort(period.totals[inv.key])}
            </dd>
          </div>
        ))}
        <div className="rounded-xl border border-neutral-200 px-3 py-2 dark:border-neutral-800">
          <dt className="text-xs text-neutral-500 dark:text-neutral-400">
            {market.label} {periodLabel} 등락
          </dt>
          <dd
            className={`text-lg font-semibold tabular-nums ${colorClass(period.index_pct)}`}
          >
            {signedPct(period.index_pct)}
          </dd>
        </div>
      </dl>

      <section className="mb-4 rounded-xl border border-neutral-200 p-4 dark:border-neutral-800">
        <h2 className="font-semibold">{market.label} 누적 순매수</h2>
        <p className="mb-2 text-xs text-neutral-500 dark:text-neutral-400">
          {longDate(period.start)}부터 더한 값 · {period.days}거래일
        </p>
        <LineChart
          dates={dates}
          series={flowSeries}
          height={260}
          includeZero
          formatTick={(v) =>
            v === 0 ? "0" : signedEokShort(v).replace("+", "")
          }
          formatValue={signedEokShort}
          hover={hover}
          onHover={setHover}
          ariaLabel={`${market.label} 투자자별 누적 순매수, 최근 ${periodLabel}`}
        />
      </section>

      <section className="mb-4 rounded-xl border border-neutral-200 p-4 dark:border-neutral-800">
        <h2 className="mb-2 font-semibold">{market.label} 지수 종가</h2>
        <LineChart
          dates={dates}
          series={indexSeries}
          height={180}
          includeZero={false}
          formatTick={(v) => v.toLocaleString("ko-KR")}
          formatValue={price}
          hover={hover}
          onHover={setHover}
          ariaLabel={`${market.label} 지수 종가, 최근 ${periodLabel}`}
        />
      </section>

      <details className="rounded-xl border border-neutral-200 p-4 text-sm dark:border-neutral-800">
        <summary className="cursor-pointer font-semibold">표로 보기</summary>
        <div className="mt-3 max-h-96 overflow-auto">
          <table className="w-full tabular-nums">
            <thead className="sticky top-0 bg-white text-xs text-neutral-500 dark:bg-neutral-950 dark:text-neutral-400">
              <tr>
                <th className="py-1 text-left font-normal">날짜</th>
                {INVESTORS.map((inv) => (
                  <th key={inv.key} className="py-1 text-right font-normal">
                    {inv.label} 누적(억)
                  </th>
                ))}
                <th className="py-1 text-right font-normal">종가</th>
              </tr>
            </thead>
            <tbody>
              {dates
                .map((d, i) => ({ d, i }))
                .reverse()
                .map(({ d, i }) => (
                  <tr
                    key={d}
                    className="border-t border-neutral-100 dark:border-neutral-900"
                  >
                    <td className="py-1 text-left">{d}</td>
                    {INVESTORS.map((inv) => (
                      <td
                        key={inv.key}
                        className={`py-1 text-right ${colorClass(period.cum[inv.key][i])}`}
                      >
                        {signedAmount(period.cum[inv.key][i])}
                      </td>
                    ))}
                    <td className="py-1 text-right">{price(close[i])}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
