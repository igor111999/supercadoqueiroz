from django.conf import settings
from django.http import HttpResponse, Http404
from django.views.decorators.cache import never_cache


@never_cache
def service_worker(request):
    arquivo = settings.BASE_DIR / "static" / "pwa" / "service-worker.js"
    if not arquivo.exists():
        raise Http404("Service Worker não encontrado")

    response = HttpResponse(
        arquivo.read_text(encoding="utf-8"),
        content_type="application/javascript"
    )
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response
