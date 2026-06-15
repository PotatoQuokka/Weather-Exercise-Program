import googlemaps

def get_autocomplete_suggestions(query, api_key):
    """
    Google Places Autocomplete API를 호출하여 장소 자동완성 제안을 반환합니다.
    최대 5개의 제안을 반환하며, 각 제안은 {'description': str, 'place_id': str} 형태입니다.
    """
    gmaps = googlemaps.Client(key=api_key)
    try:
        result = gmaps.places_autocomplete(input_text=query, components={'country': 'kr'})
        suggestions = []
        for place in result[:5]:
            suggestions.append({
                'description': place['description'],
                'place_id': place['place_id']
            })
        return suggestions
    except Exception as e:
        print(f"Autocomplete API 호출 오류: {e}")
        return []

def get_place_details(place_id, api_key):
    """
    Google Places Details API를 호출하여 장소의 위도와 경도를 반환합니다.
    반환: (latitude, longitude) 튜플
    """
    gmaps = googlemaps.Client(key=api_key)
    try:
        result = gmaps.place(place_id=place_id, fields=['geometry'])
        location = result['result']['geometry']['location']
        return location['lat'], location['lng']
    except Exception as e:
        print(f"Place Details API 호출 오류: {e}")
        return None, None