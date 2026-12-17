import { Card, Container } from "@/components/Layout";
import { CalendarGrid } from "@/components/CalendarGrid";
import { getCalendar, getCalendarOverview, getIndex } from "@/lib/data";

export const revalidate = 86400;
export const metadata = { title: "발행 캘린더" };

export default async function CalendarPage() {
  // 날짜별 요약은 발행 측이 한 파일로 모아 준다. 아직 없으면 요약 없이 표시한다.
  const [cal, index, overview] = await Promise.all([
    getCalendar(),
    getIndex(),
    getCalendarOverview(),
  ]);

  if (!cal) {
    return (
      <Container>
        <h1 className="text-xl font-bold mb-6">발행 캘린더</h1>
        <Card>
          <p className="text-sm text-neutral-500">
            아직 캘린더 데이터가 발행되지 않았습니다.
          </p>
        </Card>
      </Container>
    );
  }

  const krPublished = index?.kr ?? [];
  const usPublished = index?.us ?? [];

  // 발행 데이터가 있는 달만 표시 (없으면 캘린더 range 폴백).
  const publishedDates = [...krPublished, ...usPublished].sort();
  const rangeStart = publishedDates.length
    ? `${publishedDates[0].slice(0, 7)}-01`
    : cal.range.start;
  const rangeEnd = publishedDates.length
    ? `${publishedDates[publishedDates.length - 1].slice(0, 7)}-01`
    : cal.range.end;

  return (
    <Container>
      <h1 className="text-xl font-bold mb-1">발행 캘린더</h1>
      <p className="text-sm text-neutral-500 dark:text-neutral-400 mb-4">
        발행된 날짜(동그라미)를 클릭하면 한국장·미국장 데이터를 선택해 볼 수
        있습니다. 점은 그 날 발행된 항목을 나타냅니다.
      </p>
      <div className="flex flex-wrap gap-4 text-xs text-neutral-500 dark:text-neutral-400 mb-4">
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-rose-500 inline-block" /> 한국장
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-blue-500 inline-block" /> 미국장
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-amber-500 inline-block" /> 주간 리포트
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-flex items-center justify-center w-4 h-4 rounded-full bg-blue-600 text-white text-[9px]">
            5
          </span>{" "}
          발행됨 (클릭하여 보기)
        </span>
      </div>
      <CalendarGrid
        krPublished={krPublished}
        usPublished={usPublished}
        overviews={overview?.days ?? {}}
        weeklyByDate={overview?.weekly ?? {}}
        start={rangeStart}
        end={rangeEnd}
      />
      <p className="text-xs text-neutral-400 mt-4">
        거래일·휴장 판정 출처: 발행된 캘린더 스냅샷 (XKRX / NYSE).
      </p>
    </Container>
  );
}
