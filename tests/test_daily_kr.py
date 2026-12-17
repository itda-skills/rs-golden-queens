"""SPEC-MF-SCHED-001: daily_kr 분기 테스트.

acceptance.md Section 2 (KR 휴장 인지) + Section 6 (dry-run) 커버.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

# daily_kr는 market_flow/ 내부 모듈 — conftest.py에서 sys.path에 추가됨
from market_flow import daily_kr  # noqa: E402

# 정상 KIS 응답 mock — bizdate==today 인 거래일 테스트가 실제 네트워크(KIS DNS/인증)를
# 타지 않도록 결정적으로 차단한다. 섹터 18종 + 수급 1건 → 경고 없는 완전 정상 경로.
_KR_SECTORS_OK = [{"label": f"S{i}", "pct": 0.1, "vol_ratio": None} for i in range(18)]
_KR_MF_OK = {
    "etfs": [
        {
            "code": "1",
            "name": "E",
            "grade": "A",
            "foreign_eok": 1.0,
            "orgn_eok": 1.0,
            "both_buy": True,
        }
    ],
    "stocks": [],
}
_KOSDAQ_DAILY_OK = [
    {"date": "25.05.26", "personal": -30, "foreign": 10, "institutional": 20},
    {"date": "25.05.23", "personal": 15, "foreign": -5, "institutional": -10},
]


def _kr_holiday_msg(now: datetime) -> str:
    weekday = "월화수목금토일"[now.astimezone(KST).weekday()]
    return (
        f"[KR] {now.astimezone(KST).date().isoformat()} ({weekday}) 오늘은 휴장입니다"
    )


def test_kr_holiday_sends_one_liner_childrens_day(monkeypatch):
    # 2025-05-05 어린이날 (월요일)
    now = datetime(2025, 5, 5, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today") as mock_fetch,
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        mock_send.assert_called_once_with(_kr_holiday_msg(now))
        mock_fetch.assert_not_called()


def test_kr_holiday_sends_one_liner_liberation_day(monkeypatch):
    # 2025-08-15 광복절 (금요일)
    now = datetime(2025, 8, 15, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today") as mock_fetch,
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        mock_send.assert_called_once_with(_kr_holiday_msg(now))
        mock_fetch.assert_not_called()


def test_kr_trading_day_sends_report(monkeypatch):
    # 2025-05-26 월요일 정상 거래일
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    fake_data = {
        "bizdate": "20250526",
        "kospi": {
            "foreign": 100,
            "institutional": 200,
            "personal": -300,
            "program_arb": 10,
            "program_nonarb": 20,
            "program_total": 30,
        },
        "kosdaq": {
            "foreign": 50,
            "institutional": 60,
            "personal": -110,
            "program_arb": 5,
            "program_nonarb": 10,
            "program_total": 15,
        },
        "kospi_daily": [],
    }
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=fake_data) as mock_fetch,
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors", return_value=_KR_SECTORS_OK
        ),
        patch(
            "market_flow.fetchers.kr_market_investor.fetch_kosdaq_daily",
            return_value=_KOSDAQ_DAILY_OK,
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value=_KR_MF_OK,
        ),
        patch("market_flow.daily_kr.maybe_publish") as mock_publish,
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        mock_fetch.assert_called_once()
        # 휴장 메시지가 아닌 정상 보고서가 발송되어야 함
        assert mock_send.call_count == 1
        sent_text = mock_send.call_args.args[0]
        assert "오늘은 휴장입니다" not in sent_text
        assert "코스피" in sent_text or "마감" in sent_text
        assert "코스닥 일별" in sent_text
        snap = mock_publish.call_args.args[0]
        assert snap["payload"]["kosdaq_daily"] == _KOSDAQ_DAILY_OK


def test_kr_holiday_dry_run_via_env(monkeypatch, capsys):
    # 휴장 + MARKET_FLOW_DRY_RUN=1 → telegram_push.send는 실제로 호출되지만
    # 내부에서 stdout 분기. 본 테스트는 telegram_push.send를 mock하지 않고
    # urllib.request.urlopen을 mock하여 실제 텔레그램 API 미접촉을 검증한다.
    now = datetime(2025, 5, 5, 18, 10, tzinfo=KST)
    monkeypatch.setenv("MARKET_FLOW_DRY_RUN", "1")
    with (
        patch("market_flow.telegram_push.urllib.request.urlopen") as mock_urlopen,
        patch("market_flow.daily_kr.fetch_today") as mock_fetch,
    ):
        daily_kr.main(now=now)
        mock_urlopen.assert_not_called()
        mock_fetch.assert_not_called()
        captured = capsys.readouterr()
        assert _kr_holiday_msg(now) in captured.out


def test_kr_preserves_positional_date_argv(monkeypatch):
    """argv 위치 인자(YYYYMMDD)가 기존 동작을 유지해야 한다."""
    # 인자로 받은 날짜는 fetch_today에 전달되지만 휴장 판정은 'now'에 의존.
    # 위치 인자가 있을 때도 main()이 정상 작동하는지 확인.
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    fake_data = {
        "bizdate": "20250526",
        "kospi": {
            "foreign": 0,
            "institutional": 0,
            "personal": 0,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
        },
        "kosdaq": {
            "foreign": 0,
            "institutional": 0,
            "personal": 0,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
        },
        "kospi_daily": [],
    }
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=fake_data) as mock_fetch,
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors", return_value=_KR_SECTORS_OK
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value=_KR_MF_OK,
        ),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(argv=["20250526"], now=now)
        # fetch_today가 위치 인자 "20250526"으로 호출되어야 한다
        mock_fetch.assert_called_once_with("20250526")


# ──────────────────────────────────────────────
#  KIS 부분실패 노출 (#10 P0-a)
# ──────────────────────────────────────────────

_KR_FAKE = {
    "bizdate": "20250526",
    "kospi": {
        "foreign": 100,
        "institutional": 200,
        "personal": -300,
        "program_arb": 10,
        "program_nonarb": 20,
        "program_total": 30,
    },
    "kosdaq": {
        "foreign": 50,
        "institutional": 60,
        "personal": -110,
        "program_arb": 5,
        "program_nonarb": 10,
        "program_total": 15,
    },
    "kospi_daily": [],
}


def test_kr_kis_partial_failure_independent(monkeypatch):
    """E2/I8: 섹터 실패 + 수급 성공 → 섹터만 경고, 수급은 살린다(독립 처리)."""
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)  # bizdate == today → KIS 시도
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=dict(_KR_FAKE)),
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors",
            side_effect=RuntimeError("boom"),
        ),
        patch(
            "market_flow.fetchers.kr_market_investor.fetch_kosdaq_daily",
            return_value=_KOSDAQ_DAILY_OK,
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value={
                "etfs": [{"code": "069500", "name": "KODEX200"}],
                "stocks": [],
            },
        ),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        sent = mock_send.call_args.args[0]
        assert "섹터 ETF 수집 실패" in sent
        assert "수급 스크리닝 실패" not in sent  # 수급은 성공 → 경고 없음


def test_kr_kis_kosdaq_daily_failure_isolated(monkeypatch):
    """O2-R: 코스닥 일별 실패가 코스피/코스닥 본문 발송을 막지 않는다."""
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=dict(_KR_FAKE)),
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors",
            return_value=_KR_SECTORS_OK,
        ),
        patch(
            "market_flow.fetchers.kr_market_investor.fetch_kosdaq_daily",
            side_effect=RuntimeError("kis kosdaq down"),
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value=_KR_MF_OK,
        ),
        patch("market_flow.daily_kr.maybe_publish") as mock_publish,
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        sent = mock_send.call_args.args[0]
        assert "코스닥 일별 수집 실패" in sent
        assert "마감 매매동향" in sent
        assert mock_publish.call_args.args[0]["payload"]["kosdaq_daily"] == []


def test_kr_kis_connection_failure_warning(monkeypatch):
    """E2/I8: KIS 연결 실패 → 경고, 본문(코스피/코스닥)은 정상 발송."""
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=dict(_KR_FAKE)),
        patch("kis.KISClient", side_effect=RuntimeError("auth fail")),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        sent = mock_send.call_args.args[0]
        assert "KIS 연결 실패" in sent
        assert "오늘은 휴장입니다" not in sent


def test_kr_kis_sector_partial_count_warning(monkeypatch):
    """E2/I8/#6: 섹터 18종 중 일부만 수집되면 'n/18종만 수집' 경고."""
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=dict(_KR_FAKE)),
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors",
            return_value=_KR_SECTORS_OK[:17],  # 17/18종만 수집
        ),
        patch(
            "market_flow.fetchers.kr_market_investor.fetch_kosdaq_daily",
            return_value=_KOSDAQ_DAILY_OK,
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value=_KR_MF_OK,
        ),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        sent = mock_send.call_args.args[0]
        assert "17/18종만 수집" in sent


# ──────────────────────────────────────────────
#  기준일 정합 (#10 P0-b) — E7 + KIS 날짜 신선도
# ──────────────────────────────────────────────


def test_kr_e7_mobile_bizdate_mismatch(monkeypatch):
    """E7: 과거일 재발송 시 모바일 당일 합산(날짜 파라미터 없어 최신값)이 요청일과 달라 경고."""
    now = datetime(2026, 5, 22, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    data = {
        "bizdate": "20260522",
        "kospi": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20260529",  # 모바일은 최신(20260529) — 요청 20260522 ≠
        },
        "kosdaq": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20260529",
        },
        "kospi_daily": [
            {"date": "26.05.22", "foreign": 1, "institutional": 1, "personal": -2}
        ],
    }
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=data),
        patch("market_flow.daily_kr.is_kr_trading_day", return_value=True),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        # argv 과거일 → KIS 스킵(P0-a), 모바일 기준일 불일치 경고만 노출
        daily_kr.main(argv=["20260522"], now=now)
        sent = mock_send.call_args.args[0]
        assert "투자자별 당일 합산은" in sent
        assert "5/29" in sent  # 모바일 기준일
        assert "요청 5/22" in sent


def test_kr_kis_sector_stale_date_warning(monkeypatch):
    """KIS 섹터 ETF 기준일이 오늘과 다르면(직전 거래일 데이터) 경고."""
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)  # argv 없음 → KIS 시도
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    data = {
        "bizdate": "20250526",
        "kospi": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20250526",  # 모바일 일치 → E7 경고 없음
        },
        "kosdaq": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20250526",
        },
        "kospi_daily": [
            {"date": "25.05.26", "foreign": 1, "institutional": 1, "personal": -2}
        ],
    }
    # 18종(부분 경고 없음)이지만 기준일이 직전 거래일(20250523)
    sectors_stale = [
        {"label": f"S{i}", "pct": 0.1, "vol_ratio": None, "date": "20250523"}
        for i in range(18)
    ]
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=data),
        patch("market_flow.daily_kr.is_kr_trading_day", return_value=True),
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors",
            return_value=sectors_stale,
        ),
        patch(
            "market_flow.fetchers.kr_market_investor.fetch_kosdaq_daily",
            return_value=_KOSDAQ_DAILY_OK,
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value=_KR_MF_OK,
        ),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        sent = mock_send.call_args.args[0]
        assert "섹터 ETF는" in sent
        assert "5/23" in sent
        assert "투자자별 당일 합산" not in sent  # 모바일 일치 → E7 경고 없음


def test_kr_e7_desktop_mmdd_stale(monkeypatch):
    """E7/#1: 데스크탑 일별 최신행이 실제 형식 'MM.DD' 여도 요청일과 다르면 경고."""
    now = datetime(2026, 5, 20, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    # 마감 직후 미갱신: 모바일·데스크탑 모두 직전 거래일(05.19), 요청 20260520
    data = {
        "bizdate": "20260520",
        "kospi": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20260519",
        },
        "kosdaq": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20260519",
        },
        "kospi_daily": [
            {"date": "05.19", "foreign": 1, "institutional": 1, "personal": -2}
        ],
    }
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=data),
        patch("market_flow.daily_kr.is_kr_trading_day", return_value=True),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(argv=["20260520"], now=now)  # argv → KIS 스킵
        sent = mock_send.call_args.args[0]
        assert "일별 추이 최신일은 5/19" in sent  # MM.DD 정규화로 stale 포착
        assert "투자자별 당일 합산은 5/19" in sent  # 모바일도 stale


def test_kr_e7_kosdaq_only_mismatch(monkeypatch):
    """E7/#2: KOSPI 는 요청일이고 KOSDAQ 만 다른 날이어도 경고."""
    now = datetime(2026, 5, 22, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    data = {
        "bizdate": "20260522",
        "kospi": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20260522",  # 일치
        },
        "kosdaq": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20260529",  # 불일치
        },
        "kospi_daily": [
            {"date": "05.22", "foreign": 1, "institutional": 1, "personal": -2}
        ],
    }
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=data),
        patch("market_flow.daily_kr.is_kr_trading_day", return_value=True),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(argv=["20260522"], now=now)
        sent = mock_send.call_args.args[0]
        assert "투자자별 당일 합산은 5/29" in sent  # KOSDAQ stale 포착


def test_kr_e7_kosdaq_daily_stale_warning():
    """O2-R: KIS 코스닥 일별 최신 행도 요청일과 다르면 기준일 경고를 낸다."""
    data = {
        "bizdate": "20260522",
        "kospi": {"bizdate": "20260522"},
        "kosdaq": {"bizdate": "20260522"},
        "kospi_daily": [
            {"date": "05.22", "foreign": 1, "institutional": 1, "personal": -2}
        ],
        "kosdaq_daily": [
            {"date": "05.21", "foreign": 1, "institutional": 1, "personal": -2}
        ],
    }
    warnings = daily_kr._build_kr_freshness_warnings(data, "20260522")
    assert any("코스닥 일별 추이 최신일은 5/21" in w for w in warnings)


def test_kr_kis_sector_mixed_date(monkeypatch):
    """KIS #4: 첫 항목은 오늘이어도 일부 섹터가 직전일이면 (전체 집합 검사) 경고."""
    now = datetime(2025, 5, 26, 18, 10, tzinfo=KST)
    monkeypatch.delenv("MARKET_FLOW_DRY_RUN", raising=False)
    data = {
        "bizdate": "20250526",
        "kospi": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20250526",
        },
        "kosdaq": {
            "foreign": 1,
            "institutional": 1,
            "personal": -2,
            "program_arb": 0,
            "program_nonarb": 0,
            "program_total": 0,
            "bizdate": "20250526",
        },
        "kospi_daily": [
            {"date": "05.26", "foreign": 1, "institutional": 1, "personal": -2}
        ],
    }
    # 첫 항목은 오늘(20250526), 나머지 17종은 직전(20250523)
    sectors_mixed = [
        {"label": "S0", "pct": 0.1, "vol_ratio": None, "date": "20250526"}
    ] + [
        {"label": f"S{i}", "pct": 0.1, "vol_ratio": None, "date": "20250523"}
        for i in range(1, 18)
    ]
    with (
        patch("market_flow.daily_kr.send") as mock_send,
        patch("market_flow.daily_kr.fetch_today", return_value=data),
        patch("market_flow.daily_kr.is_kr_trading_day", return_value=True),
        patch("kis.KISClient"),
        patch(
            "market_flow.fetchers.kr_etfs.fetch_kr_sectors",
            return_value=sectors_mixed,
        ),
        patch(
            "market_flow.fetchers.kr_market_investor.fetch_kosdaq_daily",
            return_value=_KOSDAQ_DAILY_OK,
        ),
        patch(
            "market_flow.fetchers.kr_money_flow.fetch_money_flow_watch",
            return_value=_KR_MF_OK,
        ),
        patch("market_flow.daily_kr.maybe_publish"),
    ):
        mock_send.return_value = {"ok": True, "result": {"message_id": 1}}
        daily_kr.main(now=now)
        sent = mock_send.call_args.args[0]
        assert "섹터 ETF는 5/23" in sent  # 첫 항목(오늘) 아닌 직전일을 집합으로 포착


# ──────────────────────────────────────────────
#  I-sum: 수급 항등식 파싱 무결성 (순수 함수 직접 검증)
# ──────────────────────────────────────────────


def _kr_clean_daily_row():
    """제로섬·기관소계가 정확히 성립하는 실제형 데스크탑 일별 행."""
    return {
        "date": "26.05.29",
        "personal": -10975,
        "foreign": -17314,
        "institutional": 27697,
        "finance": 26365,
        "insurance": -426,
        "trust": 513,
        "bank": 57,
        "other_fin": -38,
        "pension": 1226,
        "other_corp": 592,
    }


def test_kr_integrity_clean_rows_no_warning():
    data = {"kospi_daily": [_kr_clean_daily_row(), _kr_clean_daily_row()]}
    assert daily_kr._build_kr_integrity_warnings(data) == []


def test_kr_integrity_zerosum_violation_warns():
    row = _kr_clean_daily_row()
    row["other_corp"] += 1000  # 제로섬 1000 어긋남 (셀 정렬/파싱오류 모사)
    w = daily_kr._build_kr_integrity_warnings({"kospi_daily": [row]})
    assert w and "정합성 의심" in w[0] and "1/1행" in w[0]


def test_kr_integrity_institutional_subsum_violation_warns():
    row = _kr_clean_daily_row()
    row["finance"] += 1000  # 기관 소계만 어긋남(institutional 불변이라 제로섬은 유지)
    w = daily_kr._build_kr_integrity_warnings({"kospi_daily": [row]})
    assert w and "정합성 의심" in w[0]


def test_kr_integrity_within_tolerance_no_warning():
    row = _kr_clean_daily_row()
    row["other_corp"] += 5  # 허용오차(±10억) 이내 반올림
    assert daily_kr._build_kr_integrity_warnings({"kospi_daily": [row]}) == []


def test_kr_integrity_none_field_skipped():
    row = _kr_clean_daily_row()
    row["other_corp"] = None  # 결측 → 거짓경고 방지로 행 건너뜀
    assert daily_kr._build_kr_integrity_warnings({"kospi_daily": [row]}) == []


def test_kr_integrity_empty_no_warning():
    assert daily_kr._build_kr_integrity_warnings({}) == []
    assert daily_kr._build_kr_integrity_warnings({"kospi_daily": []}) == []


def test_kr_integrity_ignores_kosdaq_daily_rows():
    data = {
        "kospi_daily": [],
        "kosdaq_daily": [
            {"date": "26.05.29", "personal": 10, "foreign": -3, "institutional": -7}
        ],
    }
    assert daily_kr._build_kr_integrity_warnings(data) == []


def test_foreign_inst_all_zero_guard():
    # 행은 있으나 외인·기관 금액이 전부 0/-0/None → '단위·스케일 의심' 가드가 잡는다.
    # (행 개수만 보던 가드가 백만원↔원 단위 회귀를 침묵 통과시킨 실제 버그 방지 — #10)
    all_zero = {
        "buy": [{"foreign_eok": 0.0, "orgn_eok": -0.0}],
        "sell": [{"foreign_eok": 0.0, "orgn_eok": 0.0}],
    }
    assert daily_kr._foreign_inst_all_zero(all_zero) is True
    # 결측(None)도 0 취급 — 전부 None 이면 True
    all_none = {"buy": [{"foreign_eok": None, "orgn_eok": None}], "sell": []}
    assert daily_kr._foreign_inst_all_zero(all_none) is True
    # 0 아닌 금액이 하나라도 있으면 False(정상)
    has_value = {"buy": [{"foreign_eok": 3835.5, "orgn_eok": 0.0}], "sell": []}
    assert daily_kr._foreign_inst_all_zero(has_value) is False
    # 행 자체가 없으면 False — 그건 n_buy==0 가드의 몫
    assert daily_kr._foreign_inst_all_zero({"buy": [], "sell": []}) is False


# ──────────────────────────────────────────────
#  장기 추이(kr_trend.json) 부가 발행
# ──────────────────────────────────────────────


def _run_trading_day(monkeypatch, argv=None, publish="1", **trend_patches):
    """정상 거래일 1회 실행 — maybe_publish 호출 인자를 돌려준다."""
    monkeypatch.setenv("MARKET_FLOW_PUBLISH", publish)
    side = {
        "bizdate": "20260522",
        "foreign": 100,
        "institutional": 200,
        "personal": -300,
        "program_arb": 10,
        "program_nonarb": 20,
        "program_total": 30,
    }
    fake = {"bizdate": "20260522", "kospi": side, "kosdaq": side, "kospi_daily": []}
    with (
        patch("market_flow.daily_kr.send", return_value={"ok": True}),
        patch("market_flow.daily_kr.fetch_today", return_value=fake),
        patch("market_flow.daily_kr._collect_kis_sections"),
        patch("kis.KISClient"),
        patch("market_flow.daily_kr.maybe_publish") as mock_publish,
        patch(
            "market_flow.fetchers.naver_kr.fetch_flow_history", **trend_patches
        ) as mock_flow,
        patch("market_flow.fetchers.naver_kr.fetch_index_history", return_value={}),
    ):
        daily_kr.main(argv=argv, now=datetime(2026, 5, 22, 18, 10, tzinfo=KST))
    return mock_publish.call_args.args, mock_flow


def test_kr_trend_published_as_extra(monkeypatch):
    rows = [
        {"date": d, "foreign": 1, "institutional": 2, "personal": -3}
        for d in ("20260421", "20260422", "20260522")
    ]
    (_, _, extras), mock_flow = _run_trading_day(monkeypatch, return_value=rows)
    assert mock_flow.call_args.args == ("KOSDAQ", "20260522", "20250422")
    trend = extras["snapshots/kr_trend.json"]
    assert trend["markets"]["kospi"]["periods"]["1m"]["totals"]["foreign"] == 1


def test_kr_trend_failure_does_not_block_publish(monkeypatch, capsys):
    (snap, _, extras), _ = _run_trading_day(
        monkeypatch, side_effect=RuntimeError("naver down")
    )
    assert extras == {} and snap["market"] == "kr"
    assert "장기 추이 수집 실패" in capsys.readouterr().err


def test_kr_trend_skipped_for_past_date_and_when_publish_off(monkeypatch):
    (_, _, extras), mock_flow = _run_trading_day(monkeypatch, argv=["20260522"])
    assert extras == {} and not mock_flow.called
    (_, _, extras), mock_flow = _run_trading_day(monkeypatch, publish="")
    assert extras == {} and not mock_flow.called
