from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import HttpResponse, JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.views.generic import ListView, TemplateView


def home(request):
    return HttpResponse("ana sayfa")


@require_GET
def archive(request, year):
    return HttpResponse(str(year))


def legacy(request, slug):
    if request.method == "POST":
        return HttpResponse("kaydedildi")
    if request.method in ("GET", "HEAD"):
        return HttpResponse(slug)
    return HttpResponse(status=405)


@require_http_methods(["GET", "PUT", "DELETE"])
@login_required
def post_detail(request, pk):
    return JsonResponse({"pk": pk})


@require_POST
@permission_required("blog.add_post")
@csrf_exempt
def post_create(request):
    return JsonResponse({}, status=201)


class AboutView(TemplateView):
    template_name = "about.html"


class PostListView(LoginRequiredMixin, ListView):
    template_name = "list.html"


class CommentView(PermissionRequiredMixin, View):
    permission_required = "blog.change_comment"

    def get(self, request, pk):
        return HttpResponse("yorum")

    def patch(self, request, pk):
        return HttpResponse("güncellendi")


class ReadOnlyView(View):
    http_method_names = ["get"]

    def get(self, request):
        return HttpResponse("salt okunur")

    def post(self, request):
        return HttpResponse("erişilemez")
