import time
from weather_api import get_weather

print("Mulai Testing...")

# Panggilan Pertama
start = time.time()
result1 = get_weather("Jakarta")
time1 = time.time() - start
print(f"First call: {time1:.2f}s")

# Panggilan Kedua (Seharusnya jauh lebih cepat)
start = time.time()
result2 = get_weather("Jakarta")
time2 = time.time() - start
print(f"Second call (cached): {time2:.2f}s")