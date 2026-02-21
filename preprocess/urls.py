from django.urls import path

from preprocess import views

urlpatterns = [
    path("", views.index, name="index"),
    path("upload/", views.upload, name="upload"),
    path("process/", views.process, name="process"),
    path("pipeline/source/", views.pipeline_source, name="pipeline_source"),
]
