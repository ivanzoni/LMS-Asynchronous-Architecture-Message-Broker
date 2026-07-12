import requests
import time
import redis
import json

# Konek ke Redis lokal
cache = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)

def get_weather(city):
    cache_key = f"weather:{city}"
    
    # 1. Cek cache dulu
    cached_data = cache.get(cache_key)
    if cached_data:
        # 2. Kalau ada, langsung return (Cepat)
        return json.loads(cached_data)
        
    # 3. Kalau tidak ada, call API (Lambat)
    time.sleep(2)  # Simulasi API lambat
    
    try:
        response = requests.get(f"https://api.example.com/weather/{city}")
        data = response.json()
    except:
        # Pura-pura dapat data jika URL mati
        data = {"city": city, "temperature": "32°C", "status": "Sunny"}
        
    # 4. Simpan ke cache selama 5 menit (300 detik)
    cache.setex(cache_key, 300, json.dumps(data))
    
    return data