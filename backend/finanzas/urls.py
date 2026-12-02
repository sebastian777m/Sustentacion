from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login'),
    path('registro/', views.register, name='register'),
    path('recuperar/', views.forgot, name='forgot'),
    path('restablecer/', views.reset_password, name='reset_password'),
    path('salir/', views.logout_view, name='logout'),
    path('accion/', views.action, name='action'),
    path('reporte.csv', views.export_csv, name='export_csv'),
    path('certificado.pdf', views.certificate, name='certificate'),
    path('api/tasa-usd-cop/', views.exchange_rate, name='exchange_rate'),
    path('movimientos/plantilla.csv', views.csv_template, name='csv_template'),
]
