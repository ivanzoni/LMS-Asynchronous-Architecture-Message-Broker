from ninja import NinjaAPI

# 1. Bikin instance NinjaAPI untuk versi 2
apiv2 = NinjaAPI(
    title="Simple LMS API - Versi 2",
    version="2.0.0",
    description="Ini adalah API versi masa depan dengan fitur baru!",
    urls_namespace='v2' # Penting biar nggak bentrok sama v1
)

# 2. Bikin endpoint contoh khusus buat v2
@apiv2.get("testing-v2/")
def test_v2(request):
    return {"message": "Halo bos! Ini dari API versi 2 lho!"}