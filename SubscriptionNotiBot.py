# -*- coding: utf-8 -*-
"""
청약 자동 알림 봇
공공데이터포털 청약홈 API → 조건 필터링 → 텔레그램 전송
"""

import sys
import io
import json
import requests
import traceback
from datetime import datetime, timedelta
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── 설정 로드 (환경변수 우선, 없으면 로컬 JSON) ────────────
import os

TELEGRAM_TOKEN   = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
API_KEY          = os.environ.get("PUBLIC_DATA_API_KEY")

if not all([TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, API_KEY]):
    BASE_DIR = Path(r"C:\Users\MOON\Documents\real_estate")
    CONFIG_FILE = BASE_DIR / "SubScription_Config.json"
    with open(CONFIG_FILE, encoding="utf-8") as f:
        config = json.load(f)
    TELEGRAM_TOKEN   = TELEGRAM_TOKEN   or config["telegram_bot_token"]
    TELEGRAM_CHAT_ID = TELEGRAM_CHAT_ID or config["telegram_chat_id"]
    API_KEY          = API_KEY          or config["public_data_api_key"]
    FILTER           = config["filter"]
else:
    FILTER = {
        "지역": ["서울"],
        "최대_분양가_만원": 999999,
        "최소_세대수": 300,
    }

# ── 공공데이터 API 호출 ────────────────────────────────────
BASE_URL = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1"

def fetch_announcements() -> list:
    """모집공고 목록 조회 (현재 + 1개월 내 예정)"""
    today = datetime.now()
    end_date = today + timedelta(days=30)

    url = f"{BASE_URL}/getAPTLttotPblancDetail?serviceKey={API_KEY}&numOfRows=100&pageNo=1"
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    data = r.json()

    items = data.get("data", [])
    return items if isinstance(items, list) else []


def filter_items(items: list) -> list:
    """필터 조건 적용"""
    allowed_regions = FILTER["지역"]
    min_units = FILTER["최소_세대수"]
    result = []

    for item in items:
        # 민영 분양만
        if item.get("HOUSE_DTL_SECD_NM") != "민영":
            continue

        # 지역 필터
        region = item.get("SUBSCRPT_AREA_CODE_NM", "")
        if not any(r in region for r in allowed_regions):
            continue

        # 세대수 필터
        try:
            units = int(item.get("TOT_SUPLY_HSHLDCO", 0))
        except (ValueError, TypeError):
            units = 0
        if units < min_units:
            continue

        result.append(item)

    return result


def build_report(items: list) -> str:
    """텔레그램 리포트 메시지 작성"""
    today = datetime.now().strftime("%Y년 %m월 %d일")
    lines = [f"📅 *청약 일일 리포트 ({today})*\n"]

    if not items:
        lines.append("오늘은 조건에 맞는 청약 단지가 없습니다.")
        return "\n".join(lines)

    lines.append("🔥 *서울 민영 아파트 청약 단지*\n")
    for item in items:
        name        = item.get("HOUSE_NM", "알 수 없음")
        address     = item.get("HSSPLY_ADRES", "-")
        units       = item.get("TOT_SUPLY_HSHLDCO", "-")
        rcpt_start  = item.get("RCEPT_BGNDE", "-")
        rcpt_end    = item.get("RCEPT_ENDDE", "-")
        announce    = item.get("RCRIT_PBLANC_DE", "-")
        winner_date = item.get("PRZWNER_PRESNATN_DE", "-")
        url         = item.get("PBLANC_URL", "")

        lines.append(f"🏠 *{name}*")
        lines.append(f"  • 위치: {address}")
        lines.append(f"  • 총 세대수: {units}세대")
        lines.append(f"  • 모집공고일: {announce}")
        lines.append(f"  • 청약 접수: {rcpt_start} ~ {rcpt_end}")
        lines.append(f"  • 당첨자 발표: {winner_date}")
        if url:
            lines.append(f"  • 상세: {url}")
        lines.append("")

    lines.append(f"📌 총 {len(items)}개 단지\n")
    lines.append("💡 *나의 청약 전략*")
    lines.append("  ① 생애최초 특공 — 결혼 전 단독 신청 (입주 전 혼인신고 X)")
    lines.append("  ② 일반공급 — 위 단지 동시 신청 가능")
    return "\n".join(lines)


# ── 텔레그램 전송 ──────────────────────────────────────────
def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown"
    }
    r = requests.post(url, json=payload, timeout=10)
    r.raise_for_status()
    print("[OK] Telegram sent")


# ── 메인 실행 ──────────────────────────────────────────────
def main():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Starting search...")

    try:
        items = fetch_announcements()
        print(f"[INFO] 조회된 단지 수: {len(items)}")

        filtered = filter_items(items)
        print(f"[INFO] 필터 통과 단지 수: {len(filtered)}")

        report = build_report(filtered)
        print(report)
        send_telegram(report)

    except Exception as e:
        traceback.print_exc()
        error_msg = f"⚠️ 청약 봇 오류 ({datetime.now().strftime('%Y-%m-%d')})\n{str(e)}"
        print(error_msg)
        try:
            send_telegram(error_msg)
        except:
            pass


if __name__ == "__main__":
    main()
