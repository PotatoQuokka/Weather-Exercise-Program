import html
import json
import folium
import googlemaps
from branca.element import Element
from folium import IFrame
from pathlib import Path

from api.places import (
    EXERCISE_ACTIVITY_INFO,
    build_google_maps_url,
    format_place_types,
    get_place_full_details,
)


def _escape(text):
    if text is None:
        return ""
    return html.escape(str(text))


def _format_rating(rating):
    if rating in (None, 0, 0.0):
        return "평점 정보 없음"
    return f"★ {rating}"


def _format_opening_hours(opening_hours):
    if not opening_hours:
        return None, None

    open_now = opening_hours.get("open_now")
    if open_now is True:
        status = ("영업 중", "#2e7d32")
    elif open_now is False:
        status = ("영업 종료", "#c62828")
    else:
        status = None

    weekday_text = opening_hours.get("weekday_text", [])
    hours_preview = weekday_text[0] if weekday_text else None
    return status, hours_preview


def _format_exercises_html(exercises):
    if not exercises:
        return ""

    items = []
    for exercise in exercises:
        info = EXERCISE_ACTIVITY_INFO.get(exercise, {"emoji": "🏋️", "description": "운동"})
        items.append(
            f"""
            <div style="margin-bottom:6px; font-size:13px; line-height:1.45;">
                <span style="font-weight:700; color:#333;">{info['emoji']} {_escape(exercise)}</span>
                <span style="color:#555;"> — {_escape(info['description'])}</span>
            </div>
            """
        )

    return f"""
    <div style="margin:10px 0; padding:10px; background:#eef2ff; border-radius:8px; border-left:3px solid #667eea;">
        <div style="font-size:12px; color:#667eea; font-weight:700; margin-bottom:6px;">이 장소에서 가능한 운동</div>
        {''.join(items)}
    </div>
    """


def _format_review(reviews):
    if not reviews:
        return None

    review = reviews[0]
    author = review.get("author_name", "익명")
    text = review.get("text", "").strip()
    if len(text) > 120:
        text = text[:120] + "…"
    rating = review.get("rating")

    return {
        "author": author,
        "text": text,
        "rating": rating,
    }


def _route_mode_for_place(place, default_mode=None):
    exercises = place.get("exercises", [])
    if any("자전거" in exercise for exercise in exercises):
        return "bicycling"
    if any(exercise in ("러닝", "등산", "야외 스트레칭") for exercise in exercises):
        return "walking"
    return default_mode or "walking"


def extract_route_from_directions(directions_result):
    """Directions API 응답에서 경로 좌표와 거리·시간 정보를 추출합니다."""
    if not directions_result:
        return [], None

    route_coords = []
    leg = directions_result[0]["legs"][0]

    for step in leg.get("steps", []):
        points = step.get("polyline", {}).get("points")
        if not points:
            continue
        decoded = googlemaps.convert.decode_polyline(points)
        route_coords.extend([[point["lat"], point["lng"]] for point in decoded])

    route_info = {
        "distance": leg.get("distance", {}).get("text"),
        "duration": leg.get("duration", {}).get("text"),
    }
    return route_coords, route_info


def get_route_to_place(origin_lat, origin_lon, dest_lat, dest_lon, api_key, mode="walking"):
    """현재 위치에서 목적지까지의 경로를 조회합니다."""
    if not api_key:
        return [], None

    try:
        gmaps = googlemaps.Client(key=api_key)
        directions_result = gmaps.directions(
            origin=(origin_lat, origin_lon),
            destination=(dest_lat, dest_lon),
            mode=mode,
        )
        return extract_route_from_directions(directions_result)
    except Exception as exc:
        print(f"장소 경로 조회 오류: {exc}")
        return [], None


def _attach_route_click_handler(marker, map_obj, route_coords):
    """마커 클릭 시 경로를 지도에 표시하는 이벤트를 연결합니다."""
    if not route_coords:
        return

    script = f"""
    <script>
    (function() {{
        var marker = {marker.get_name()};
        var map = {map_obj.get_name()};
        var routeCoords = {json.dumps(route_coords)};

        marker.on('click', function() {{
            if (window._activePlaceRoute) {{
                map.removeLayer(window._activePlaceRoute);
                window._activePlaceRoute = null;
            }}

            window._activePlaceRoute = L.polyline(routeCoords, {{
                color: '#2563eb',
                weight: 6,
                opacity: 0.9,
                lineJoin: 'round'
            }}).addTo(map);

            map.fitBounds(window._activePlaceRoute.getBounds(), {{padding: [50, 50]}});
        }});
    }})();
    </script>
    """
    marker.add_child(Element(script))


def build_place_popup_html(place, details=None, route_info=None):
    """
    장소 마커용 상세 HTML 팝업을 생성합니다.
    """
    name = details.get("name") if details else place.get("name", "장소")
    address = details.get("formatted_address") if details else None
    phone = None
    if details:
        phone = details.get("formatted_phone_number") or details.get("international_phone_number")
    website = details.get("website") if details else None
    maps_url = build_google_maps_url(place, details)
    exercises = place.get("exercises", [])
    rating = details.get("rating") if details and details.get("rating") is not None else place.get("rating")
    review_count = details.get("user_ratings_total") if details else None
    business_status = details.get("business_status") if details else None
    category = format_place_types(details.get("types", [])) if details else None
    distance = place.get("distance_km")
    open_status, hours_preview = _format_opening_hours(details.get("opening_hours") if details else None)
    review = _format_review(details.get("reviews") if details else None)

    rating_line = _format_rating(rating)
    if review_count:
        rating_line += f" · 리뷰 {_escape(review_count)}개"

    rows = []
    if distance is not None:
        rows.append(("거리", f"{_escape(distance)}km"))
    if address:
        rows.append(("주소", _escape(address)))
    if category:
        rows.append(("카테고리", _escape(category)))
    if phone:
        rows.append(("전화", _escape(phone)))
    if open_status:
        label, color = open_status
        rows.append(("운영", f'<span style="color:{color}; font-weight:600;">{_escape(label)}</span>'))
    if hours_preview:
        rows.append(("영업시간", _escape(hours_preview)))
    if business_status and business_status != "OPERATIONAL":
        rows.append(("상태", _escape(business_status)))

    row_html = "".join(
        f"""
        <div style="display:flex; gap:8px; margin-bottom:6px; font-size:13px; line-height:1.45;">
            <span style="min-width:52px; color:#888; font-weight:600;">{_escape(label)}</span>
            <span style="color:#333; flex:1;">{value}</span>
        </div>
        """
        for label, value in rows
    )

    exercises_html = _format_exercises_html(exercises)

    if route_info and (route_info.get("distance") or route_info.get("duration")):
        route_html = f"""
        <div style="margin:8px 0; padding:8px 10px; background:#fff7ed; border-radius:8px; font-size:12px; color:#9a3412;">
            🛣️ 현재 위치에서 약 {_escape(route_info.get('duration', '-'))} ({_escape(route_info.get('distance', '-'))})
            <div style="margin-top:4px; color:#888;">마커를 클릭하면 경로가 지도에 표시됩니다</div>
        </div>
        """
    else:
        route_html = """
        <div style="margin:8px 0; font-size:12px; color:#888;">
            📍 마커를 클릭하면 현재 위치에서 이곳까지 경로가 표시됩니다
        </div>
        """

    maps_button_html = ""
    if maps_url:
        safe_maps_url = _escape(maps_url)
        maps_button_html = f"""
        <a href="{safe_maps_url}" target="_blank" rel="noopener noreferrer"
           style="display:block; margin-top:12px; padding:10px 14px; background:#4285f4; color:#fff;
                  text-align:center; text-decoration:none; border-radius:8px; font-size:13px; font-weight:700;">
            Google 지도에서 직접 확인하기
        </a>
        """

    website_html = ""
    if website:
        safe_website = _escape(website)
        website_html = f"""
        <div style="margin-top:8px; font-size:12px; text-align:center;">
            <a href="{safe_website}" target="_blank" rel="noopener noreferrer"
               style="color:#667eea; text-decoration:none; font-weight:600;">공식 웹사이트 방문</a>
        </div>
        """

    review_html = ""
    if review and review["text"]:
        review_rating = f"★ {review['rating']}" if review.get("rating") else ""
        review_html = f"""
        <div style="margin-top:10px; padding:10px; background:#f8f9ff; border-radius:8px; border-left:3px solid #667eea;">
            <div style="font-size:12px; color:#667eea; font-weight:700; margin-bottom:4px;">
                리뷰 · {_escape(review['author'])} {review_rating}
            </div>
            <div style="font-size:12px; color:#555; line-height:1.5;">{_escape(review['text'])}</div>
        </div>
        """

    return f"""
    <div style="font-family:'Malgun Gothic','Noto Sans KR',sans-serif; width:300px; padding:2px 0;">
        <div style="font-size:16px; font-weight:700; color:#333; margin-bottom:6px;">{_escape(name)}</div>
        <div style="font-size:14px; color:#f59e0b; font-weight:700; margin-bottom:10px;">{rating_line}</div>
        {exercises_html}
        {route_html}
        {row_html}
        {maps_button_html}
        {website_html}
        {review_html}
    </div>
    """


def build_map(lat, lon, places, is_outdoor, api_key=None, directions_api_key=None, route_mode=None):
    """
    folium으로 지도를 생성하여 HTML 파일로 저장합니다.

    Args:
        lat, lon: 현재 위치 좌표
        places: 추천 장소 리스트
        is_outdoor: 야외 운동 여부
        api_key: Google Places API 키
        directions_api_key: Google Directions API 키
        route_mode: "walking" 또는 "bicycling" 또는 None

    Returns: HTML 파일 경로
    """
    try:
        map_obj = folium.Map(
            location=[lat, lon],
            zoom_start=13,
            tiles="OpenStreetMap"
        )

        folium.Marker(
            location=[lat, lon],
            popup=folium.Popup("현재 위치", max_width=250),
            icon=folium.Icon(color="blue", icon="info-sign")
        ).add_to(map_obj)

        for place in places:
            details = None
            if api_key and place.get("place_id"):
                details = get_place_full_details(place["place_id"], api_key)

            place_mode = _route_mode_for_place(place, route_mode)
            route_coords, route_info = get_route_to_place(
                lat,
                lon,
                place["lat"],
                place["lon"],
                directions_api_key,
                mode=place_mode,
            )

            popup_html = build_place_popup_html(place, details, route_info=route_info)
            popup_frame = IFrame(html=popup_html, width=320, height=420)
            marker = folium.Marker(
                location=[place["lat"], place["lon"]],
                popup=folium.Popup(popup_frame, max_width=360),
                icon=folium.Icon(color="red", icon="home")
            )
            _attach_route_click_handler(marker, map_obj, route_coords)
            marker.add_to(map_obj)

        if is_outdoor:
            folium.Circle(
                location=[lat, lon],
                radius=3000,
                color="green",
                fill=False,
                weight=2,
                dash_array="5, 5",
                popup="3km 반경"
            ).add_to(map_obj)

            if directions_api_key and route_mode:
                try:
                    route_coords = get_loop_route(lat, lon, directions_api_key, mode=route_mode)
                    if route_coords:
                        folium.PolyLine(
                            route_coords,
                            color="purple",
                            weight=3,
                            opacity=0.8,
                            popup="추천 코스"
                        ).add_to(map_obj)
                except Exception as e:
                    print(f"루프 경로 조회 오류: {e}")

        base_dir = Path(__file__).resolve().parent
        temp_dir = base_dir / "temp"
        temp_dir.mkdir(exist_ok=True)
        map_file = temp_dir / "map.html"
        map_obj.save(str(map_file))

        return str(map_file)

    except Exception as exc:
        print(f"지도 생성 오류: {exc}")
        return None


def get_loop_route(lat, lon, api_key, mode="walking"):
    """
    Google Directions API를 사용하여 현재 위치 기준 루프 경로를 조회합니다.
    (3~5km 루프 코스)

    Returns: 경로 좌표 리스트 [[lat, lon], ...]
    """
    try:
        gmaps = googlemaps.Client(key=api_key)

        north = (lat + 0.025, lon)

        directions_result = gmaps.directions(
            origin=(lat, lon),
            destination=(lat, lon),
            waypoints=[north],
            mode=mode,
        )

        route_coords, _ = extract_route_from_directions(directions_result)
        return route_coords or None

    except Exception as exc:
        print(f"루프 경로 조회 오류: {exc}")
        return None
