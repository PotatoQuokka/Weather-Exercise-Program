import requests
from datetime import datetime

CURRENT_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
UV_INDEX_URL = "https://api.openweathermap.org/data/2.5/uvi"
AIR_POLLUTION_URL = "https://api.openweathermap.org/data/2.5/air_pollution"


def get_openweather_json(url, params):
    response = requests.get(url, params=params, timeout=10)
    try:
        response.raise_for_status()
    except requests.HTTPError as err:
        if response.status_code == 401:
            raise ValueError("OpenWeatherMap API 인증 실패: API 키를 확인하세요.") from err
        raise
    return response.json()


def format_local_time(timestamp, offset_seconds):
    return datetime.utcfromtimestamp(timestamp + offset_seconds).strftime("%H:%M")


def calculate_discomfort_index(temp_c, humidity):
    return round(0.81 * temp_c + 0.01 * humidity * (0.99 * temp_c - 14.99) + 46.3, 1)


def grade_pm25(value):
    if value is None:
        return "알 수 없음"
    if value <= 15:
        return "좋음"
    if value <= 35:
        return "보통"
    if value <= 75:
        return "나쁨"
    return "매우 나쁨"


def grade_pm10(value):
    if value is None:
        return "알 수 없음"
    if value <= 30:
        return "좋음"
    if value <= 80:
        return "보통"
    if value <= 150:
        return "나쁨"
    return "매우 나쁨"


def grade_humidity(value):
    """습도 등급 (0-100%)"""
    if value is None:
        return "알 수 없음"
    if value <= 30:
        return "매우 낮음"
    if value <= 50:
        return "낮음"
    if value <= 70:
        return "보통"
    if value <= 85:
        return "높음"
    return "매우 높음"


def grade_wind_speed(value):
    """풍속 등급 (m/s)"""
    if value is None:
        return "알 수 없음"
    if value <= 2:
        return "약함"
    if value <= 5:
        return "약간 강함"
    if value <= 10:
        return "강함"
    if value <= 15:
        return "매우 강함"
    return "위험"


def grade_uv_index(value):
    """자외선 지수 등급 (0-11+)"""
    if value is None:
        return "알 수 없음"
    if value <= 2:
        return "낮음"
    if value <= 5:
        return "보통"
    if value <= 7:
        return "높음"
    if value <= 10:
        return "매우 높음"
    return "극도로 높음"


def grade_discomfort_index(value):
    """불쾌지수 등급"""
    if value is None:
        return "알 수 없음"
    if value <= 68:
        return "쾌적"
    if value <= 75:
        return "보통"
    if value <= 80:
        return "다소 불쾌"
    return "매우 불쾌"


def classify_weather(weather_main):
    """
    OpenWeatherMap의 날씨 주분류를 한국어 요약으로 변환합니다.
    """
    weather_map = {
        "Clear": "맑음",
        "Clouds": "흐림",
        "Drizzle": "이슬비",
        "Rain": "비",
        "Thunderstorm": "뇌우",
        "Snow": "눈",
        "Mist": "안개",
        "Smoke": "연기",
        "Haze": "뿌연 공기",
        "Dust": "먼지",
        "Fog": "안개",
        "Sand": "모래",
        "Ash": "화산재",
        "Squall": "돌풍",
        "Tornado": "토네이도",
    }
    return weather_map.get(weather_main, weather_main)


def get_air_quality(lat, lon, api_key):
    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key,
    }
    data = get_openweather_json(AIR_POLLUTION_URL, params)
    components = data.get("list", [{}])[0].get("components", {})
    pm25 = components.get("pm2_5")
    pm10 = components.get("pm10")
    return {
        "pm25": pm25,
        "pm10": pm10,
        "pm25_grade": grade_pm25(pm25),
        "pm10_grade": grade_pm10(pm10),
    }


def get_weather_report(lat, lon, api_key):
    report = {}
    try:
        # Current Weather API 호출 (Free 계정 지원)
        weather_params = {
            "lat": lat,
            "lon": lon,
            "appid": api_key,
            "units": "metric",
        }
        weather_data = get_openweather_json(CURRENT_WEATHER_URL, weather_params)
        
        # UV Index API 호출 (Free 계정 지원)
        uv_params = {
            "lat": lat,
            "lon": lon,
            "appid": api_key,
        }
        uv_data = get_openweather_json(UV_INDEX_URL, uv_params)
        
        # 미세먼지 정보 조회
        air_quality = get_air_quality(lat, lon, api_key)

        report["temperature"] = round(weather_data.get("main", {}).get("temp", 0), 1)
        report["humidity"] = weather_data.get("main", {}).get("humidity", 0)
        report["wind_speed"] = weather_data.get("wind", {}).get("speed", 0)
        report["rain_probability"] = 0  # Current Weather API에서는 강수 확률 미제공
        report["discomfort_index"] = calculate_discomfort_index(report["temperature"], report["humidity"])
        report["uv_index"] = uv_data.get("value", 0)
        report["sunrise"] = format_local_time(weather_data.get("sys", {}).get("sunrise", 0), 0)
        report["sunset"] = format_local_time(weather_data.get("sys", {}).get("sunset", 0), 0)
        
        # 등급 계산 추가
        report["humidity_grade"] = grade_humidity(report["humidity"])
        report["wind_speed_grade"] = grade_wind_speed(report["wind_speed"])
        report["uv_index_grade"] = grade_uv_index(report["uv_index"])
        report["discomfort_index_grade"] = grade_discomfort_index(report["discomfort_index"])
        
        report.update(air_quality)
        report["description"] = weather_data.get("weather", [{}])[0].get("description", "-")
        report["weather_summary"] = classify_weather(weather_data.get("weather", [{}])[0].get("main", "-"))
        return report
    except Exception as exc:
        print(f"Weather API 호출 오류: {exc}")
        return None