import { Card, Container, SourceList } from "@/components/Layout";
import { TrendExplorer } from "@/components/TrendExplorer";
import { getKrTrend } from "@/lib/data";
import { longDate } from "@/lib/format";

export const revalidate = 86400;
export const metadata = {
  title: "투자자별 누적 순매수 추이",
  description:
    "코스피·코스닥의 외국인·기관·개인 누적 순매수와 지수 흐름을 1개월~1년 범위로 보여줍니다. 사실 데이터이며 투자 권유가 아닙니다.",
};

export default async function TrendPage() {
  const trend = await getKrTrend();
  const asOf = trend ? Object.values(trend.markets)[0]?.as_of : null;

  return (
    <Container>
      <h1 className="text-xl font-bold mb-1">투자자별 누적 순매수 추이</h1>
      <p className="text-sm text-neutral-500 dark:text-neutral-400 mb-4">
        하루 순매수를 기간 첫 거래일부터 차례로 더한 값과, 같은 기간의 지수
        종가입니다.
        {asOf && <> 기준일 {longDate(asOf)}.</>}
      </p>
      {trend && asOf ? (
        <>
          <TrendExplorer data={trend} />
          <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-neutral-500 dark:text-neutral-400">
            <li>
              현물(주식) 순매수 금액 기준이며 선물·옵션은 포함하지 않습니다.
              기간은 기준일에서 달력으로 거슬러 센 범위입니다.
            </li>
            <li>
              최근 거래일 값은 장 마감 직후 집계라 이후 정정될 수 있으며, 발행할
              때마다 전체 기간을 다시 받아 반영합니다.
            </li>
            <li>
              지나간 수급의 기록입니다. 누적 방향이 이후 지수 방향을 알려주지는
              않습니다.
            </li>
          </ul>
          <SourceList sources={trend.sources} />
        </>
      ) : (
        <Card>
          <p className="text-sm text-neutral-500">
            아직 추이 데이터가 발행되지 않았습니다. 다음 한국장 마감 발행 때
            채워집니다.
          </p>
        </Card>
      )}
    </Container>
  );
}
