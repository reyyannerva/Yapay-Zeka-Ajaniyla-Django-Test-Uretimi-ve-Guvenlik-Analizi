from django.http import HttpResponse
from django.views.decorators.http import require_safe


@require_safe
def leaf(request, item_id):
    return HttpResponse("yaprak")
