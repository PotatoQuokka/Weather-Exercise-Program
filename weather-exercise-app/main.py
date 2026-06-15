import webbrowser
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, jsonify

try:
    from waitress import serve
except ImportError:
    serve = None

# Flask 앱 초기화 (템플릿 폴더 명시)
app_dir = Path(__file__).resolve().parent
template_dir = app_dir / "templates"
app = Flask(__name__, template_folder=str(template_dir))

from config import GOOGLE_PLACES_API_KEY, OPENWEATHERMAP_API_KEY, GOOGLE_DIRECTIONS_API_KEY
from api.geocoding import get_autocomplete_suggestions, get_place_details
from api.weather import get_weather_report
from api.places import get_nearby_places, get_places_for_exercise
from logic.recommender import get_exercise_recommendation
from map_builder import build_map

@app.route('/', methods=['GET', 'POST'])
def index():
    query = ''
    suggestions = []
    if request.method == 'POST':
        query = request.form.get('query', '').strip()
        if query:
            suggestions = get_autocomplete_suggestions(query, GOOGLE_PLACES_API_KEY)
    return render_template('index.html', query=query, suggestions=suggestions)

@app.route('/recommend', methods=['POST'])
def recommend():
    place_id = request.form.get('place_id')
    place_name = request.form.get('place_name', '')
    if not place_id:
        return redirect(url_for('index'))

    lat, lon = get_place_details(place_id, GOOGLE_PLACES_API_KEY)
    if lat is None or lon is None:
        return render_template('error.html', message='선택한 장소의 좌표를 불러오지 못했습니다.')

    weather = get_weather_report(lat, lon, OPENWEATHERMAP_API_KEY)
    if not weather:
        return render_template('error.html', message='날씨 정보를 불러오지 못했습니다.')

    recommendation = get_exercise_recommendation(weather)
    if not recommendation:
        return render_template('error.html', message='운동 추천을 생성하지 못했습니다.')

    places = get_nearby_places(recommendation['exercises'], lat, lon, GOOGLE_PLACES_API_KEY)
    route_mode = None
    if any('자전거' in exercise for exercise in recommendation['exercises']):
        route_mode = 'bicycling'
    elif any('러닝' in exercise for exercise in recommendation['exercises']):
        route_mode = 'walking'

    map_file = build_map(
        lat,
        lon,
        places,
        not recommendation['indoor'],
        GOOGLE_PLACES_API_KEY,
        GOOGLE_DIRECTIONS_API_KEY,
        route_mode=route_mode
    )

    if not map_file:
        return render_template('error.html', message='지도를 생성하지 못했습니다.')

    return render_template(
        'result.html',
        lat=lat,
        lon=lon,
        place_name=place_name,
        weather=weather,
        recommendation={
            'type': '실내' if recommendation['indoor'] else '야외',
            'exercises': recommendation['exercises'],
            'reason': recommendation['reason'],
        },
        places=places,
        map_url=url_for('serve_map')
    )

@app.route('/map')
def serve_map():
    root_dir = Path(__file__).resolve().parent
    temp_dir = root_dir / 'temp'
    return send_from_directory(str(temp_dir), 'map.html')


@app.route('/exercise-places', methods=['POST'])
def exercise_places():
    """
    선택한 운동에 맞는 장소들을 추천합니다.
    """
    data = request.get_json()
    exercise = data.get('exercise', '')
    lat = data.get('lat')
    lon = data.get('lon')
    
    if not exercise or lat is None or lon is None:
        return jsonify({'error': '필수 정보가 부족합니다.'}), 400
    
    places = get_places_for_exercise(exercise, lat, lon, GOOGLE_PLACES_API_KEY)
    
    return jsonify({
        'exercise': exercise,
        'places': places,
    })


@app.route('/exercise-map', methods=['POST'])
def exercise_map():
    """
    선택한 운동에 맞는 장소들로 지도를 생성합니다.
    """
    data = request.get_json()
    exercise = data.get('exercise', '')
    lat = data.get('lat')
    lon = data.get('lon')
    is_outdoor = data.get('is_outdoor', True)
    
    if not exercise or lat is None or lon is None:
        return jsonify({'error': '필수 정보가 부족합니다.'}), 400
    
    places = get_places_for_exercise(exercise, lat, lon, GOOGLE_PLACES_API_KEY)
    
    # 지도 생성
    route_mode = None
    if '자전거' in exercise:
        route_mode = 'bicycling'
    elif '러닝' in exercise:
        route_mode = 'walking'
    
    map_file = build_map(
        lat,
        lon,
        places,
        is_outdoor,
        GOOGLE_PLACES_API_KEY,
        GOOGLE_DIRECTIONS_API_KEY,
        route_mode=route_mode
    )
    
    if not map_file:
        return jsonify({'error': '지도 생성 실패'}), 500
    
    return jsonify({
        'exercise': exercise,
        'places': places,
        'map_url': url_for('serve_map'),
    })


@app.route('/error')
def error():
    message = request.args.get('message', '알 수 없는 오류가 발생했습니다.')
    return render_template('error.html', message=message)

if __name__ == '__main__':
    url = 'http://127.0.0.1:5000/'
    print("날씨 기반 운동 추천 앱이 시작되었습니다.")
    print(f"브라우저에서 {url} 으로 접속하세요.")
    try:
        webbrowser.open(url, new=2)
    except Exception as exc:
        print(f"브라우저 자동 열기 실패: {exc}")

    if serve is not None:
        print("waitress WSGI 서버로 실행 중입니다.")
        serve(app, host='127.0.0.1', port=5000)
    else:
        print("WARNING: waitress가 설치되어 있지 않습니다. Flask 내장 서버를 사용합니다.")
        app.run(host='127.0.0.1', port=5000, debug=False)
