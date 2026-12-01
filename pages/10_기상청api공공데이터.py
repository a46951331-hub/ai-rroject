import streamlit as st
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import unquote

st.set_page_config(
    page_title="서울시 단기 기상예보",
    page_icon="🌤️",
    layout="wide"
)

SEOUL_DISTRICTS = {
    "강남구": (61, 126),
    "강동구": (62, 126),
    "강북구": (61, 128),
    "강서구": (58, 126),
    "관악구": (59, 125),
    "광진구": (62, 126),
    "구로구": (58, 125),
    "금천구": (59, 124),
    "노원구": (61, 129),
    "도봉구": (61, 129),
    "동대문구": (61, 127),
    "동작구": (59, 125),
    "마포구": (59, 127),
    "서대문구": (59, 127),
    "서초구": (61, 125),
    "성동구": (61, 127),
    "성북구": (61, 127),
    "송파구": (62, 126),
    "양천구": (58, 126),
    "영등포구": (58, 126),
    "용산구": (60, 126),
    "은평구": (59, 127),
    "종로구": (60, 127),
    "중구": (60, 127),
    "중랑구": (62, 128),
}

SKY_MAP = {
    "1": ("☀️", "맑음"),
    "3": ("⛅", "구름많음"),
    "4": ("☁️", "흐림"),
}

PTY_MAP = {
    "0": ("", "강수없음"),
    "1": ("🌧️", "비"),
    "2": ("🌨️", "비/눈"),
    "3": ("❄️", "눈"),
    "4": ("🌦️", "소나기"),
}

TARGET_TIMES = {
    "0600": "🌅 아침 (06:00)",
    "1200": "☀️ 정오 (12:00)",
    "1800": "🌆 저녁 (18:00)",
}

def get_latest_base_datetime(now_kst):
    base_hours = [2, 5, 8, 11, 14, 17, 20, 23]
    adjusted = now_kst - timedelta(minutes=15)
    for h in reversed(base_hours):
        if adjusted.hour >= h:
            return adjusted.strftime("%Y%m%d"), f"{h:02d}00"
    yesterday = adjusted - timedelta(days=1)
    return yesterday.strftime("%Y%m%d"), "2300"

@st.cache_data(ttl=1800)
def fetch_kma_forecast(nx, ny, base_date, base_time):
    raw_key = st.secrets["kma_api"]
    service_key = unquote(raw_key)

    url = "http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
    params = {
        "serviceKey": service_key,
        "pageNo": "1",
        "numOfRows": "1000",
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny,
    }

    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()
    data = response.json()

    header = data.get("response", {}).get("header", {})
    if header.get("resultCode") != "00":
        raise ValueError(f"API 오류 [{header.get('resultCode')}]: {header.get('resultMsg')}")

    items = data["response"]["body"]["items"]["item"]
    parsed = {}
    for item in items:
        f_date = item["fcstDate"]
        f_time = item["fcstTime"]
        cat = item["category"]
        val = item["fcstValue"]

        if f_time in TARGET_TIMES:
            parsed.setdefault((f_date, f_time), {})[cat] = val

    return parsed

def format_weather_status(sky_code, pty_code):
    if pty_code and pty_code != "0":
        return PTY_MAP.get(pty_code, ("🌧️", "강수"))
    return SKY_MAP.get(sky_code, ("🌤️", "정보없음"))

st.title("🌤️ 서울 전지역 3일 단기 기상예보")
st.caption("기상청 단기예보 조회서비스 기반 | 아침(06시)·정오(12시)·저녁(18시) 예보")

col_select, col_info = st.columns([1, 2])
with col_select:
    selected_gu = st.selectbox(
        "📍 서울 자치구 선택",
        options=list(SEOUL_DISTRICTS.keys()),
        index=0
    )

nx, ny = SEOUL_DISTRICTS[selected_gu]
now_kst = datetime.now(ZoneInfo("Asia/Seoul"))
base_date, base_time = get_latest_base_datetime(now_kst)

with col_info:
    st.info(
        f"**선택 지역:** 서울특별시 {selected_gu} (격자 X:{nx}, Y:{ny})  \n"
        f"**예보 발표 시각:** {base_date[:4]}-{base_date[4:6]}-{base_date[6:]} {base_time[:2]}:00 기준"
    )

try:
    if "kma_api" not in st.secrets:
        st.error("Streamlit Secrets에 `kma_api`가 설정되어 있지 않습니다.")
        st.stop()

    with st.spinner(f"{selected_gu} 날씨 데이터를 불러오는 중..."):
        forecast_data = fetch_kma_forecast(nx, ny, base_date, base_time)

    target_days = [now_kst + timedelta(days=i) for i in range(3)]
    day_labels = ["오늘", "내일", "모레"]
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]

    cols = st.columns(3)

    for idx, day_dt in enumerate(target_days):
        date_str = day_dt.strftime("%Y%m%d")
        weekday_str = weekdays[day_dt.weekday()]
        header_title = f"{day_labels[idx]} ({day_dt.month}/{day_dt.day} {weekday_str})"

        with cols[idx]:
            st.subheader(header_title)

            for time_code, time_label in TARGET_TIMES.items():
                slot = forecast_data.get((date_str, time_code))

                with st.container(border=True):
                    st.markdown(f"**{time_label}**")

                    if not slot:
                        st.caption("해당 시간대 예보 데이터가 없습니다.")
                        continue

                    tmp = slot.get("TMP", "-")
                    sky = slot.get("SKY", "")
                    pty = slot.get("PTY", "0")
                    pop = slot.get("POP", "-")
                    reh = slot.get("REH", "-")
                    wsd = slot.get("WSD", "-")

                    icon, status_text = format_weather_status(sky, pty)

                    m1, m2 = st.columns([1.2, 1])
                    with m1:
                        st.markdown(f"### {icon} {tmp}°C")
                        st.markdown(f"**{status_text}**")
                    with m2:
                        st.markdown(
                            f"☔ 강수확률: **{pop}%**  \n"
                            f"💧 습도: **{reh}%**  \n"
                            f"💨 풍속: **{wsd} m/s**"
                        )

except Exception as e:
    st.error(f"날씨 정보를 가져오는 중 오류가 발생했습니다.\n\n상세 내용: {e}")
