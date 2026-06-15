import googlemaps
from math import radians, cos, sin, asin, sqrt

# 운동 종류 -> 검색 키워드 매핑
EXERCISE_ACTIVITY_INFO = {
    "러닝": {"emoji": "🏃", "description": "조깅·달리기, 인터벌 트레이닝"},
    "자전거": {"emoji": "🚴", "description": "자전거 라이딩, 사이클 코스"},
    "등산": {"emoji": "⛰️", "description": "등산·트레킹, 둘레길 걷기"},
    "야외 스트레칭": {"emoji": "🤸", "description": "야외 스트레칭, 가벼운 체조"},
    "헬스장": {"emoji": "💪", "description": "웨이트 트레이닝, 근력 운동"},
    "헬스장 웨이트": {"emoji": "💪", "description": "웨이트 트레이닝, 근력 운동"},
    "웨이트": {"emoji": "💪", "description": "웨이트 트레이닝, 근력 운동"},
    "요가": {"emoji": "🧘", "description": "요가·명상, 유연성 운동"},
    "수영": {"emoji": "🏊", "description": "수영, 수중 유산소 운동"},
    "실내 사이클": {"emoji": "🚴", "description": "실내 사이클, 스피닝"},
}

EXERCISE_KEYWORD_MAP = {
    "헬스장": "헬스장",
    "헬스장 웨이트": "헬스장",
    "웨이트": "헬스장",
    "수영": "수영장",
    "요가": "요가원",
    "실내 사이클": "스피닝",
    "러닝": "공원",
    "자전거": "공원",
    "등산": "공원",
    "야외 스트레칭": "공원",
}

# 운동별 상세 검색 키워드
EXERCISE_SEARCH_KEYWORDS = {
    "러닝": ["공원", "운동장", "강변 공원"],
    "자전거": ["자전거 도로", "공원", "자전거 카페"],
    "등산": ["등산로", "산", "트레킹", "국립공원"],
    "헬스장": ["헬스장", "피트니스 센터"],
    "웨이트": ["헬스장", "피트니스 센터"],
    "요가": ["요가원", "요가 센터", "필라테스"],
    "수영": ["수영장", "스포츠센터"],
    "실내 사이클": ["헬스장", "스포츠센터"],
    "야외 스트레칭": ["공원", "운동장"],
}

# 운동별 Google Places Type 필터
EXERCISE_PLACE_TYPES = {
    "러닝": ["park", "jogging_path"],
    "자전거": ["park", "bicycle_store", "bike_trail"],
    "등산": ["park", "hiking_area", "point_of_interest", "natural_feature"],
    "헬스장": ["gym", "health"],
    "웨이트": ["gym", "health"],
    "요가": ["gym", "health", "wellness_center"],
    "수영": ["swimming_pool", "sports_complex", "gym"],
    "실내 사이클": ["gym", "health"],
    "야외 스트레칭": ["park", "sports_complex"],
}

# 제외할 장소 타입 (음식점, 카페 등)
EXCLUDE_PLACE_TYPES = [
    "restaurant",
    "cafe",
    "bar",
    "food",
    "meal_takeaway",
    "meal_delivery",
    "bakery",
    "night_club",
    "lodging",
    "store",
    "shopping_mall",
]

# 제외할 키워드 (결과에서 제거)
EXCLUDE_KEYWORDS = ["음식", "맛집", "갈비", "회", "카페", "식당", "펍", "바", "숯불"]


def haversine(lat1, lon1, lat2, lon2):
    """
    두 좌표 간의 직선거리를 Haversine 공식으로 계산합니다.
    반환: 거리 (km)
    """
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    c = 2 * asin(sqrt(a))
    earth_radius_km = 6371
    return c * earth_radius_km


def get_nearby_places(exercises, lat, lon, api_key):
    """
    추천된 운동 종류에 따라 인근 장소를 검색합니다.
    
    Args:
        exercises: 운동 종류 리스트 (예: ["헬스장", "요가"])
        lat, lon: 검색 기준 좌표
        api_key: Google Places API 키
    
    Returns: 최대 5개 장소 리스트
        [
            {
                "name": str,
                "distance_km": float,
                "rating": float,
            }
        ]
    """
    try:
        gmaps = googlemaps.Client(key=api_key)
        place_index = {}

        for exercise in exercises:
            keyword = EXERCISE_KEYWORD_MAP.get(exercise, exercise)
            places_result = gmaps.places_nearby(
                location=(lat, lon),
                keyword=keyword,
                radius=5000,
            )

            for place in places_result.get("results", []):
                place_name = place.get("name", "-")

                should_exclude = any(exclude_word in place_name for exclude_word in EXCLUDE_KEYWORDS)
                if should_exclude:
                    continue

                place_types = place.get("types", [])
                if any(exclude_type in place_types for exclude_type in EXCLUDE_PLACE_TYPES):
                    continue

                place_key = place.get("place_id") or place_name
                if place_key in place_index:
                    if exercise not in place_index[place_key]["exercises"]:
                        place_index[place_key]["exercises"].append(exercise)
                    continue

                place_index[place_key] = {
                    "name": place_name,
                    "lat": place.get("geometry", {}).get("location", {}).get("lat"),
                    "lon": place.get("geometry", {}).get("location", {}).get("lng"),
                    "rating": place.get("rating", 0),
                    "place_id": place.get("place_id"),
                    "exercises": [exercise],
                }

        unique_places = list(place_index.values())
        
        # 거리 계산 및 정렬
        for place in unique_places:
            place["distance_km"] = round(haversine(lat, lon, place["lat"], place["lon"]), 1)
        
        # 평점이 높고 거리가 가까운 순으로 정렬
        unique_places.sort(key=lambda x: (-x["rating"], x["distance_km"]))
        
        result_places = []
        for place in unique_places[:5]:
            result_places.append({
                "name": place["name"],
                "lat": place["lat"],
                "lon": place["lon"],
                "distance_km": place["distance_km"],
                "rating": place["rating"],
                "place_id": place.get("place_id"),
                "exercises": place.get("exercises", []),
            })
        return result_places
    
    except Exception as exc:
        print(f"Places Nearby Search API 호출 오류: {exc}")
        return []


def get_places_for_exercise(exercise, lat, lon, api_key):
    """
    특정 운동 종류에 맞는 장소를 추천합니다.
    
    Args:
        exercise: 운동 종류 (예: "등산", "러닝", "헬스장")
        lat, lon: 검색 기준 좌표
        api_key: Google Places API 키
    
    Returns: 최대 10개 장소 리스트
        [
            {
                "name": str,
                "lat": float,
                "lon": float,
                "distance_km": float,
                "rating": float,
            }
        ]
    """
    try:
        gmaps = googlemaps.Client(key=api_key)
        all_places = []
        
        # 운동 종류별 검색 키워드 가져오기
        keywords = EXERCISE_SEARCH_KEYWORDS.get(exercise, [exercise])
        
        # 각 키워드로 검색
        for keyword in keywords:
            places_result = gmaps.places_nearby(
                location=(lat, lon),
                keyword=keyword,
                radius=5000,  # 5km 반경
            )
            
            # 검색 결과 처리
            for place in places_result.get("results", []):
                place_name = place.get("name", "-")
                
                # 제외 키워드 필터링 (음식점, 카페 등 제외)
                should_exclude = any(exclude_word in place_name for exclude_word in EXCLUDE_KEYWORDS)
                if should_exclude:
                    continue
                
                all_places.append({
                    "name": place_name,
                    "lat": place.get("geometry", {}).get("location", {}).get("lat"),
                    "lon": place.get("geometry", {}).get("location", {}).get("lng"),
                    "rating": place.get("rating", 0),
                    "place_id": place.get("place_id"),
                    "types": place.get("types", []),
                })
        
        # 타입 기반 필터링: 제외할 타입이 포함된 장소 제거
        filtered_places = []
        for place in all_places:
            place_types = place.get("types", [])
            # 제외할 타입이 없으면 추가
            if not any(exclude_type in place_types for exclude_type in EXCLUDE_PLACE_TYPES):
                filtered_places.append(place)
        
        # 중복 제거 (이름으로)
        seen = set()
        unique_places = []
        for place in filtered_places:
            if place["name"] not in seen:
                seen.add(place["name"])
                unique_places.append(place)
        
        # 거리 계산
        for place in unique_places:
            place["distance_km"] = round(haversine(lat, lon, place["lat"], place["lon"]), 1)
        
        # 평점이 높고 거리가 가까운 순으로 정렬 (rating 우선, 그 다음 distance)
        unique_places.sort(key=lambda x: (-x["rating"], x["distance_km"]))
        
        result_places = []
        for place in unique_places[:10]:
            result_places.append({
                "name": place["name"],
                "lat": place["lat"],
                "lon": place["lon"],
                "distance_km": place["distance_km"],
                "rating": place["rating"],
                "place_id": place.get("place_id"),
                "exercises": [exercise],
            })
        return result_places
    
    except Exception as exc:
        print(f"Exercise Places Search API 호출 오류: {exc}")
        return []


def build_google_maps_url(place, details=None):
    """장소의 Google 지도 URL을 생성합니다."""
    if details and details.get("url"):
        return details["url"]
    if place.get("place_id"):
        return f"https://www.google.com/maps/place/?q=place_id:{place['place_id']}"
    lat = place.get("lat")
    lon = place.get("lon")
    if lat is not None and lon is not None:
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
    return None


PLACE_TYPE_LABELS = {
    "gym": "헬스장",
    "park": "공원",
    "swimming_pool": "수영장",
    "health": "건강·웰니스",
    "wellness_center": "웰니스 센터",
    "sports_complex": "스포츠 시설",
    "bicycle_store": "자전거 매장",
    "hiking_area": "등산로",
    "natural_feature": "자연 명소",
    "stadium": "경기장",
    "tourist_attraction": "관광 명소",
}


GENERIC_PLACE_TYPES = {
    "point_of_interest",
    "establishment",
    "premise",
    "geocode",
}


def format_place_types(types):
    """Google Places 타입을 한국어 라벨로 변환합니다."""
    if not types:
        return None

    labels = []
    for place_type in types:
        if place_type in GENERIC_PLACE_TYPES:
            continue
        labels.append(PLACE_TYPE_LABELS.get(place_type, place_type.replace("_", " ")))

    return ", ".join(labels[:3]) if labels else None


def get_place_full_details(place_id, api_key):
    """
    Google Places Details API로 장소 상세 정보를 조회합니다.
    """
    if not place_id or not api_key:
        return None

    gmaps = googlemaps.Client(key=api_key)
    fields = [
        "name",
        "formatted_address",
        "formatted_phone_number",
        "international_phone_number",
        "opening_hours",
        "website",
        "rating",
        "user_ratings_total",
        "reviews",
        "types",
        "url",
        "business_status",
    ]

    try:
        result = gmaps.place(place_id=place_id, fields=fields)
        return result.get("result")
    except Exception as exc:
        print(f"Place Details API 호출 오류: {exc}")
        return None
