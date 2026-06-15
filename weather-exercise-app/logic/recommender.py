def get_exercise_recommendation(weather):
    """
    날씨 데이터를 분석하여 운동 추천 결과를 반환합니다.
    반환: {
        "indoor": bool,
        "exercises": [str],
        "reason": str
    }
    """
    if weather is None:
        return None
    
    temp = weather.get("temperature", 0)
    humidity = weather.get("humidity", 0)
    wind_speed = weather.get("wind_speed", 0)
    rain_prob = weather.get("rain_probability", 0)
    pm25 = weather.get("pm25")
    description = weather.get("description", "").lower()
    
    # 규칙 1: 강수 확률 50% 이상 또는 비/눈 날씨
    if rain_prob >= 50 or any(word in description for word in ["rain", "snow", "drizzle", "비", "눈"]):
        return {
            "indoor": True,
            "exercises": ["헬스장 웨이트", "요가", "수영", "실내 사이클"],
            "reason": f"강수 확률이 높습니다 ({rain_prob}%)."
        }
    
    # 규칙 2: PM2.5 매우 나쁨 (75 ㎍/m³ 초과)
    if pm25 is not None and pm25 > 75:
        return {
            "indoor": True,
            "exercises": ["헬스장 웨이트", "요가", "수영", "실내 사이클"],
            "reason": f"미세먼지가 매우 많습니다 (PM2.5: {pm25} ㎍/m³)."
        }
    
    # 규칙 3: 풍속 14m/s 초과 (강풍 경보)
    if wind_speed > 14:
        return {
            "indoor": True,
            "exercises": ["헬스장 웨이트", "요가", "수영", "실내 사이클"],
            "reason": f"강풍 경고 수준입니다 ({wind_speed} m/s)."
        }
    
    # 규칙 4: 기온 35°C 초과 또는 -10°C 미만
    if temp > 35 or temp < -10:
        return {
            "indoor": True,
            "exercises": ["헬스장 웨이트", "요가", "수영", "실내 사이클"],
            "reason": f"기온이 극단적입니다 ({temp}℃)."
        }
    
    # 규칙 5: 모든 조건 만족 → 야외 추천
    return {
        "indoor": False,
        "exercises": ["러닝", "자전거", "등산", "야외 스트레칭"],
        "reason": "최적의 운동 날씨입니다."
    }
