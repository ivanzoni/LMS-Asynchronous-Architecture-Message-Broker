from pymongo import MongoClient

# Membuat koneksi ke MongoDB di dalam Docker
client = MongoClient('mongodb://admin:password123@mongodb:27017/')

# Memilih database
db = client['lms_analytics']

# Memilih collection
collection = db['activity_logs']