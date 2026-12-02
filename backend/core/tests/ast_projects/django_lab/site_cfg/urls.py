from django.urls import include, path, re_path

from blog import views as blog_views

urlpatterns = [
    path("", blog_views.home, name="home"),
    path("blog/", include("blog.urls", namespace="blog")),
    re_path(r"^archive/(?P<year>[0-9]{4})/$", blog_views.archive, name="archive"),
    re_path(r"^legacy/(?P<slug>[-\w]+)/$", blog_views.legacy, name="legacy"),
]
