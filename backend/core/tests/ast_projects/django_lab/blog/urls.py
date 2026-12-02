from django.urls import include, path

from . import views
from .views import AboutView, CommentView, PostListView, ReadOnlyView

app_name = "blog"

urlpatterns = [
    path("posts/", PostListView.as_view(), name="post-list"),
    path("posts/new/", views.post_create, name="post-create"),
    path("posts/<int:pk>/", views.post_detail, name="post-detail"),
    path("posts/<int:pk>/comments/", CommentView.as_view(), name="comments"),
    path("about/", AboutView.as_view(), name="about"),
    path("readonly/", ReadOnlyView.as_view(), name="readonly"),
    path("sub/", include("blog.sub.urls")),
]
