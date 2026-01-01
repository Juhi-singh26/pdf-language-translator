
from django.urls import path
from . import views

urlpatterns = [
    path('', views.translate_pdf_view, name='upload'),
]