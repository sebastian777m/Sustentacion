from django.contrib import admin
from .models import Perfil, Saldo, Movimiento, MetaAhorro, Presupuesto, Actividad, Aviso

admin.site.register(Perfil)
admin.site.register(Saldo)
admin.site.register(Movimiento)
admin.site.register(MetaAhorro)
admin.site.register(Presupuesto)
admin.site.register(Actividad)
admin.site.register(Aviso)
