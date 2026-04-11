from ml.weather_fetcher import get_weather

print("Fetching weather for Chennai (using free 2.5 API)...")
data = get_weather("Chennai")
print(f"\nGot {len(data)} days")

if all(d["temp_max"] == 32.0 and d["rain_mm"] == 0.0 for d in data):
    print("\nSTATUS: Using MOCK data (API key may still be activating)")
    print("OpenWeatherMap keys take up to 2 hours to activate after creation.")
    print("Try again in a couple of hours!")
else:
    print("\nSTATUS: Using REAL weather data from OpenWeatherMap!")
