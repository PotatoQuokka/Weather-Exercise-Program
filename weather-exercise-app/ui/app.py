import os
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from tkinterweb import HtmlFrame
from config import GOOGLE_PLACES_API_KEY, OPENWEATHERMAP_API_KEY, GOOGLE_DIRECTIONS_API_KEY
from api.geocoding import get_autocomplete_suggestions, get_place_details
from api.weather import get_weather_report
from api.places import get_nearby_places
from logic.recommender import get_exercise_recommendation
from map_builder import build_map
import webbrowser

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("날씨 기반 운동 추천 앱")
        self.root.geometry("700x900")
        self.api_key = GOOGLE_PLACES_API_KEY
        self.weather_api_key = OPENWEATHERMAP_API_KEY
        self.directions_api_key = GOOGLE_DIRECTIONS_API_KEY
        self.selected_place_id = None
        self.selected_lat = None
        self.selected_lng = None
        self.suggestions_data = []
        self.current_recommendation = None
        self.current_places = []

        # Notebook (탭 구조)
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True)

        # Tab 1: 현재 보기
        self.tab1 = ttk.Frame(self.notebook)
        self.notebook.add(self.tab1, text="현재 보기")
        self._create_main_tab()

        # Tab 2: 지도
        self.tab2 = ttk.Frame(self.notebook)
        self.notebook.add(self.tab2, text="지도")
        self._create_map_tab()

        self.after_id = None

    def _create_main_tab(self):
        # Tab1 내용
        frame = tk.Frame(self.tab1)
        frame.pack(fill="both", expand=True, padx=5, pady=5)

        # Entry 위젯
        self.entry = tk.Entry(frame, width=50)
        self.entry.pack(pady=10)
        self.entry.bind('<KeyRelease>', self.on_key_release)

        # Listbox for suggestions
        self.listbox = tk.Listbox(frame, width=50, height=5)
        self.listbox.pack()
        self.listbox.pack_forget()  # 처음에 숨김
        self.listbox.bind('<ButtonRelease-1>', self.on_listbox_select)

        self.weather_button = tk.Button(frame, text="날씨 조회", command=self.on_weather_click, state=tk.DISABLED)
        self.weather_button.pack(pady=(0, 10))

        # Scrollable frame
        canvas = tk.Canvas(frame)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # Weather frame
        self.weather_frame = tk.LabelFrame(scrollable_frame, text="날씨 정보", padx=10, pady=10)
        self.weather_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.weather_labels = {}
        self._create_weather_card()

        # Recommendation frame
        self.recommend_frame = tk.LabelFrame(scrollable_frame, text="운동 추천", padx=10, pady=10)
        self.recommend_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.recommend_label = tk.Label(self.recommend_frame, text="-", anchor="w", justify=tk.LEFT)
        self.recommend_label.pack(fill="x")

        # Places frame
        self.places_frame = tk.LabelFrame(scrollable_frame, text="인근 장소", padx=10, pady=10)
        self.places_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.places_text = tk.Text(self.places_frame, height=6, width=50, state=tk.DISABLED)
        self.places_text.pack(fill="x")

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _create_map_tab(self):
        # Tab2: 지도
        map_frame = tk.Frame(self.tab2)
        map_frame.pack(fill="both", expand=True, padx=10, pady=10)

        info_label = tk.Label(map_frame, text="지도를 생성하려면 먼저 날씨를 조회하세요.", anchor="w")
        info_label.pack(fill="x", pady=(0, 10))

        self.map_button = tk.Button(
            map_frame,
            text="내부 지도 표시",
            command=self.on_map_click,
            state=tk.DISABLED
        )
        self.map_button.pack(pady=10)

        self.open_browser_button = tk.Button(
            map_frame,
            text="브라우저에서 열기",
            command=self.open_map_in_browser,
            state=tk.DISABLED
        )
        self.open_browser_button.pack(pady=(0, 10))

        self.map_status_label = tk.Label(map_frame, text="지도 파일: 생성되지 않음", anchor="w")
        self.map_status_label.pack(fill="x")

        self.map_html_frame = HtmlFrame(map_frame, horizontal_scrollbar="auto")
        self.map_html_frame.pack(fill="both", expand=True)

        self.map_file_path = None

    def on_key_release(self, event):
        if self.after_id:
            self.root.after_cancel(self.after_id)
        self.after_id = self.root.after(300, self.fetch_suggestions)

    def fetch_suggestions(self):
        query = self.entry.get().strip()
        if not query:
            self.listbox.pack_forget()
            return

        suggestions = get_autocomplete_suggestions(query, self.api_key)
        self.listbox.delete(0, tk.END)
        self.suggestions_data = suggestions
        for sug in suggestions:
            self.listbox.insert(tk.END, sug['description'])

        if suggestions:
            self.listbox.pack()
        else:
            self.listbox.pack_forget()

    def on_listbox_select(self, event):
        selection = self.listbox.curselection()
        if selection:
            index = selection[0]
            selected_sug = self.suggestions_data[index]
            self.entry.delete(0, tk.END)
            self.entry.insert(0, selected_sug['description'])
            self.selected_place_id = selected_sug['place_id']
            self.selected_lat, self.selected_lng = get_place_details(self.selected_place_id, self.api_key)
            self.weather_button.config(state=tk.NORMAL if self.selected_lat is not None else tk.DISABLED)
            print(f"선택된 장소: {selected_sug['description']}, ID: {self.selected_place_id}, 좌표: ({self.selected_lat}, {self.selected_lng})")
            self.listbox.pack_forget()

    def on_weather_click(self):
        if self.selected_lat is None or self.selected_lng is None:
            return

        weather = get_weather_report(self.selected_lat, self.selected_lng, self.weather_api_key)
        if weather:
            self.update_weather_card(weather)

    def update_weather_card(self, weather):
        self.weather_labels["날씨"].config(text=f"{weather['weather_summary']}")
        self.weather_labels["기온"].config(text=f"{weather['temperature']} ℃")
        self.weather_labels["습도"].config(text=f"{weather['humidity']} %")
        self.weather_labels["강수 확률"].config(text=f"{weather['rain_probability']} %")
        self.weather_labels["풍속"].config(text=f"{weather['wind_speed']} m/s")
        self.weather_labels["미세먼지(PM2.5)"].config(text=f"{weather['pm25']} μg/m³ ({weather['pm25_grade']})")
        self.weather_labels["미세먼지(PM10)"].config(text=f"{weather['pm10']} μg/m³ ({weather['pm10_grade']})")
        self.weather_labels["불쾌지수"].config(text=f"{weather['discomfort_index']}")
        self.weather_labels["자외선 지수"].config(text=f"{weather['uv_index']}")
        self.weather_labels["일출"].config(text=weather['sunrise'])
        self.weather_labels["일몰"].config(text=weather['sunset'])
        
        # 운동 추천 로직 호출
        recommendation = get_exercise_recommendation(weather)
        if recommendation:
            self.update_recommendation(recommendation)

    def update_recommendation(self, recommendation):
        exercise_type = "실내" if recommendation["indoor"] else "야외"
        exercises_text = ", ".join(recommendation["exercises"])
        reason = recommendation["reason"]
        display_text = f"[{exercise_type}]\n{exercises_text}\n\n{reason}"
        self.recommend_label.config(text=display_text)
        
        # 인근 장소 검색 호출
        places = get_nearby_places(recommendation["exercises"], self.selected_lat, self.selected_lng, self.api_key)
        self.update_places_list(places)
        
        # 지도 생성
        self.current_recommendation = recommendation
        self.current_places = places
        self._generate_map()

    def _generate_map(self):
        if not self.current_recommendation:
            return
        
        is_outdoor = not self.current_recommendation["indoor"]
        route_mode = None
        if any("자전거" in exercise for exercise in self.current_recommendation["exercises"]):
            route_mode = "bicycling"
        elif any("러닝" in exercise for exercise in self.current_recommendation["exercises"]):
            route_mode = "walking"

        map_file = build_map(
            self.selected_lat,
            self.selected_lng,
            self.current_places,
            is_outdoor,
            self.api_key,
            self.directions_api_key,
            route_mode=route_mode
        )
        
        if map_file:
            self.map_file_path = map_file
            self.map_button.config(state=tk.NORMAL)
            self.open_browser_button.config(state=tk.NORMAL)
            self.map_status_label.config(text=f"지도 파일: {map_file}")
            self.load_map_in_view()
        else:
            self.map_status_label.config(text="지도 생성 실패")

    def load_map_in_view(self):
        if not self.map_file_path:
            return

        file_path = Path(self.map_file_path).absolute()
        file_uri = file_path.as_uri()
        try:
            self.map_html_frame.load_file(file_uri)
        except Exception as exc:
            print(f"첫 번째 로드 실패, HTML 직접 로드 시도: {exc}")
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    html = f.read()
                self.map_html_frame.load_html(html, base_url=file_path.parent.as_uri())
            except Exception as exc2:
                print(f"HTML 직접 로드 실패: {exc2}")

    def on_map_click(self):
        self.load_map_in_view()

    def open_map_in_browser(self):
        if self.map_file_path:
            browser_path = Path(self.map_file_path).absolute().as_uri()
            webbrowser.open(browser_path)

    def update_places_list(self, places):
        self.places_text.config(state=tk.NORMAL)
        self.places_text.delete(1.0, tk.END)
        
        if not places:
            self.places_text.insert(tk.END, "검색된 장소가 없습니다.")
        else:
            for place in places:
                place_info = f"{place['name']} / {place['distance_km']}km / ★{place['rating']}\n"
                self.places_text.insert(tk.END, place_info)
        
        self.places_text.config(state=tk.DISABLED)

    def _create_weather_card(self):
        fields = [
            "날씨",
            "기온",
            "습도",
            "강수 확률",
            "풍속",
            "미세먼지(PM2.5)",
            "미세먼지(PM10)",
            "불쾌지수",
            "자외선 지수",
            "일출",
            "일몰",
        ]

        for index, field in enumerate(fields):
            row = index // 2
            column = (index % 2) * 2
            label = tk.Label(self.weather_frame, text=f"{field}: ", anchor="w")
            label.grid(row=row, column=column, sticky="w", padx=5, pady=2)
            value_label = tk.Label(self.weather_frame, text="-", anchor="w")
            value_label.grid(row=row, column=column + 1, sticky="w", padx=5, pady=2)
            self.weather_labels[field] = value_label

    def run(self):
        self.root.mainloop()