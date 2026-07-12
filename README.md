# 🚀 LMS Asynchronous Architecture & Message Broker

Dokumentasi ini disusun untuk memenuhi tugas mata kuliah **Pemrograman Sisi Klien** (Implementasi Backend Integration untuk Skalabilitas Sistem).

## 👤 Identitas Mahasiswa
* **Nama:** Ivan Hermansyah
* **NIM:** A11.2023.14952
* **Tugas:** Pemrograman Sisi Klien (Integrasi Message Broker & Background Tasks)

---

## 1. Deskripsi Proyek
Proyek ini mengimplementasikan arsitektur pemrosesan data *asynchronous* (background processing) tingkat lanjut pada sistem *Learning Management System* (LMS). Menggunakan **Django Ninja** sebagai framework API, **Celery** sebagai task manajer, **RabbitMQ** sebagai *message broker* (gudang antrean), dan **Redis** sebagai *result backend* (penyimpan status/hasil tugas). Sistem ini dirancang untuk menangani tugas-tugas berat secara non-blocking demi menjaga performa dan skalabilitas aplikasi.

---

## 2. Diagram Arsitektur (Mermaid Diagram)

Berikut adalah visualisasi aliran data hulu-ke-hilir dari sistem yang dibangun:

```mermaid
graph TD
    %% Entitas Utama
    Client[User / Frontend / Postman]
    Django[Django API Ninja]
    DB[(PostgreSQL / MySQL)]
    Mongo[(MongoDB)]
    
    %% Broker & Async Engine
    RabbitMQ[RabbitMQ Message Broker]
    CeleryWorker[Celery Worker - Kuli Panggul]
    CeleryBeat[Celery Beat - Scheduler Alarm]
    Redis[(Redis Result Backend)]
    Flower[Flower Dashboard UI]

    %% Alur Kerja Synchronous (Cepat)
    Client -->|1. HTTP Request POST/GET| Django
    Django -->|2. Sinkronisasi Data Baku| DB
    
    %% Alur Kerja Asynchronous (Berat/Lama)
    Django -->|3. Delegasi Tugas via .delay| RabbitMQ
    RabbitMQ -->|4. Distribusi Tugas Ambil Antrean| CeleryWorker
    CeleryBeat -->|Picu Otomatis Sesuai Jadwal| RabbitMQ
    
    %% Penyimpanan Hasil & Sinkronisasi
    CeleryWorker -->|5. Update Status & Hasil Kerja| Redis
    Redis -->|6. Polling Status Cek Resi| Django
    CeleryWorker -.->|Simpan Histori Laporan| Mongo

    %% Monitoring Layar Visual
    Flower -->|Pantau Antrean| RabbitMQ
    Flower -->|Pantau Performa Worker| CeleryWorker

3. Strategi Caching & Optimalisasi Performa
Sistem ini menggunakan Redis sebagai in-memory data store berkecepatan tinggi dengan fokus pada strategi:

Result Backend Caching: Hasil dari pemrosesan tugas intensif (seperti kalkulasi ribuan data pada pembuatan laporan course) tidak langsung ditembak ke database relasional, melainkan disimpan dalam cache Redis.

Asynchronous Polling Optimization: Ketika klien melakukan polling (pemanggilan berulang) ke endpoint status laporan (/reports/status/{task_id}/), Django Ninja hanya perlu membaca data memori dari Redis. Latensinya mendekati 0 milidetik, menghemat beban kerja I/O database utama secara drastis.

4. Dokumentasi Aliran Tugas (Task Flow)
Sistem ini sukses menangani 4 pola pemrosesan data:

A. Background Task dengan Resilient Error Handling (Notifikasi Pendaftaran)
Murid melakukan pendaftaran (enrollment) pada sebuah kelas.

Django memproses transaksi ke database utama secara instan, lalu memicu tugas test_retry_email.delay().

Jika server email mengalami gangguan jaringan, Celery memanfaatkan mekanisme Auto-Retry (bind=True, max_retries=3, default_retry_delay=5s) untuk mencoba kembali secara berkala hingga tugas sukses dikirim tanpa mengganggu navigasi user pada aplikasi.

B. Pemrosesan Paralel (Task Grouping)
Untuk mempercepat pembuatan laporan massal, beberapa ID kelas dipecah menjadi sub-tugas paralel menggunakan fungsi primitif group() dari Celery:

Python
pasukan_kuli = group(generate_course_report.s(cid) for cid in [3, 4])()
Seluruh tugas dieksekusi secara bersamaan (multi-processing) demi efisiensi waktu pemrosesan data skala besar.

C. Aliran Berantai (Task Chaining)
Menggunakan struktur chain() untuk menghubungkan output tugas sebelumnya sebagai input tugas berikutnya secara berurutan (pembentukan ban berjalan pabrik data):
fetch_course_data ➡️ format_report ➡️ save_report.

D. Penjadwalan Otomatis (Periodic Task via Celery Beat)
Sistem memiliki jam alarm internal menggunakan ekspresi crontab di settings.py:

generate_daily_stats: Berjalan otomatis setiap hari pukul 00:00 WIB untuk merekap data LMS.

cleanup_old_logs: Berjalan otomatis setiap hari pukul 02:00 WIB untuk membersihkan log usang di atas 30 hari memakai fungsi timedelta.

5. Panel Monitoring & Pengawasan Sistem
Sistem ini dilengkapi dengan dua dashboard monitoring real-time:

Flower Dashboard (http://localhost:5555): Digunakan untuk mengawasi status kesehatan worker, melacak riwayat tugas (SUCCESS/FAILURE), memeriksa resi task_id, serta melihat visualisasi grafik performa tugas secara live.

RabbitMQ Management UI (http://localhost:15672): Berfungsi sebagai ruang kontrol utama untuk menginspeksi lalu lintas data pada message broker, memantau jumlah pesan yang mengantre (ready messages), serta mengawasi koneksi aktif dari aplikasi Django.

6. Langkah Menjalankan Aplikasi
Pastikan Docker Desktop Anda sudah aktif, lalu jalankan perintah berikut di direktori utama:

Bash
# 1. Bangun dan jalankan seluruh container (Django, Celery, RabbitMQ, Redis, Mongo, Flower)
docker-compose up -d --build

# 2. Masuk ke Django Shell jika ingin melakukan pengujian manual
docker-compose exec web python manage.py shell