import { revalidatePath } from "next/cache";
import { RAW_BASE } from "@/lib/data";
import type { IndexFile } from "@/lib/types";

// 발행 직후 on-demand revalidate.
// 발행 측(Actions)이 POST 로 호출하면 해당 경로 캐시를 무효화한다.
// 보호: REVALIDATE_SECRET 환경변수와 일치하는 토큰 필요.
//
// 사용 예 (발행 후):
//   curl -X POST "$WEB/api/revalidate" \
//     -H "content-type: application/json" \
//     -d '{"secret":"...","market":"kr","date":"2026-05-29"}'

interface Body {
  secret?: string;
  market?: "kr" | "us" | "weekly" | "calendar"; // calendar 는 /calendar 만 갱신
  id?: string; // date(kr/us) 또는 week(weekly)
  date?: string;
}

export async function POST(request: Request) {
  const secret = process.env.REVALIDATE_SECRET;
  if (!secret) {
    return Response.json({ ok: false, error: "not configured" }, { status: 503 });
  }

  let body: Body;
  try {
    body = (await request.json()) as Body;
  } catch {
    return Response.json({ ok: false, error: "invalid json" }, { status: 400 });
  }

  if (body.secret !== secret) {
    return Response.json({ ok: false, error: "unauthorized" }, { status: 401 });
  }

  const revalidated: string[] = [];
  const mark = (path: string) => {
    if (revalidated.includes(path)) return;
    revalidatePath(path);
    revalidated.push(path);
  };

  // 홈·캘린더·RSS 는 항상 갱신 (latest/index 반영)
  mark("/");
  mark("/calendar");
  mark("/rss.xml");
  mark("/trend");

  // 시장별 최신 2개 상세 페이지도 갱신한다: 새 글의 '이전' 링크와 직전 글의 '다음'
  // 링크·사이드바가 바뀌기 때문. 페이지 재검증 주기가 하루라 여기서 챙기지 않으면
  // 최대 하루 늦게 반영된다. index 는 data cache 를 거치지 않고 새로 읽는다.
  try {
    const res = await fetch(`${RAW_BASE}/snapshots/index.json`, { cache: "no-store" });
    if (res.ok) {
      const index = (await res.json()) as IndexFile;
      for (const market of ["kr", "us", "weekly"] as const) {
        for (const key of [...(index[market] ?? [])].sort().slice(-2)) {
          mark(`/${market}/${key}`);
        }
      }
    }
  } catch {
    // index 를 못 읽어도 홈·캘린더·지정 경로 갱신은 진행한다.
  }

  // 개별 상세 경로 (캘린더 발행은 market "calendar" 로 오며 상세 경로가 없다)
  const id = body.id ?? body.date;
  const detailMarket =
    body.market === "kr" || body.market === "us" || body.market === "weekly";
  if (detailMarket && id) {
    mark(`/${body.market}/${id}`);
  }

  return Response.json({ ok: true, revalidated });
}
