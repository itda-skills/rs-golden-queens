// 발행 데이터 reader.
// 데이터 저장소(itda-skills/rs-golden-queens-data)의 스냅샷을 읽는다.
// 채널 추상화: 현재는 GitHub raw content. 후속에 Blob/Supabase로 교체 시 이 파일만 수정.

import type {
  CalendarOverviewFile,
  CalendarSnapshot,
  IndexFile,
  KrSnapshot,
  KrTrendFile,
  LatestFile,
  Snapshot,
  UsSnapshot,
  WeeklySnapshot,
} from "./types";

const DATA_REPO =
  process.env.NEXT_PUBLIC_DATA_REPO ?? "itda-skills/rs-golden-queens-data";
const DATA_BRANCH = process.env.NEXT_PUBLIC_DATA_BRANCH ?? "main";
const DATA_BASE_URL = process.env.NEXT_PUBLIC_DATA_BASE_URL?.replace(/\/$/, "");
const RAW_BASE =
  DATA_BASE_URL ?? `https://raw.githubusercontent.com/${DATA_REPO}/${DATA_BRANCH}`;

// ISR: 새 데이터는 발행 직후 /api/revalidate(on-demand)로 반영된다. 시간 기반
// 재검증은 그 호출이 실패했을 때의 안전망이라 하루 1회면 충분하다. 짧게 잡으면
// 재생성마다 Vercel Hobby 의 ISR Writes·Active CPU 한도를 소모한다.
const REVALIDATE_SECONDS = 86400;

// 날짜·주차별 스냅샷은 한 번 발행되면 바뀌지 않으므로 시간 기반 재검증을 하지 않는다
// (revalidate: false). 재발행은 /api/revalidate 의 revalidatePath 가 해당 경로의
// 암묵 태그로 무효화한다. 이때 그 경로가 읽는 스냅샷이 모두 다시 fetch 되므로, 자주
// 갱신되는 페이지(/calendar 등)에서 스냅샷을 대량으로 읽지 않는다. 200 이 아닌 응답(미발행 404)은 캐시되지 않는다.
async function fetchJson<T>(
  path: string,
  { immutable = false }: { immutable?: boolean } = {},
): Promise<T | null> {
  const url = `${RAW_BASE}/${path}`;
  try {
    const res = await fetch(url, {
      next: { revalidate: immutable ? false : REVALIDATE_SECONDS },
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export function getIndex(): Promise<IndexFile | null> {
  return fetchJson<IndexFile>("snapshots/index.json");
}

export function getLatest(): Promise<LatestFile | null> {
  return fetchJson<LatestFile>("snapshots/latest.json");
}

export function getKrSnapshot(date: string): Promise<KrSnapshot | null> {
  return fetchJson<KrSnapshot>(`snapshots/kr/${date}.json`, { immutable: true });
}

export function getUsSnapshot(date: string): Promise<UsSnapshot | null> {
  return fetchJson<UsSnapshot>(`snapshots/us/${date}.json`, { immutable: true });
}

export function getWeeklySnapshot(week: string): Promise<WeeklySnapshot | null> {
  return fetchJson<WeeklySnapshot>(`snapshots/weekly/${week}.json`, {
    immutable: true,
  });
}

export function getSnapshotByPath(path: string): Promise<Snapshot | null> {
  return fetchJson<Snapshot>(path);
}

export function getCalendar(): Promise<CalendarSnapshot | null> {
  return fetchJson<CalendarSnapshot>("snapshots/calendar.json");
}

export function getCalendarOverview(): Promise<CalendarOverviewFile | null> {
  return fetchJson<CalendarOverviewFile>("snapshots/calendar_overview.json");
}

export function getKrTrend(): Promise<KrTrendFile | null> {
  return fetchJson<KrTrendFile>("snapshots/kr_trend.json");
}

export { RAW_BASE, REVALIDATE_SECONDS };
