from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from finanzas.models import Perfil, Saldo

class Command(BaseCommand):
    help='Crea las cuentas demostrativas locales de Money Track.'
    def handle(self,*args,**options):
        for username,name,role in [('admin','Administrador','admin'),('desarrollador','Desarrollador de prueba','desarrollador'),('usuario','Usuario de prueba','cliente')]:
            user,created=User.objects.get_or_create(username=username,defaults={'first_name':name,'email':username+'@moneytrack.local'})
            if created:user.set_password('Money123');user.save()
            perfil,_=Perfil.objects.get_or_create(user=user,defaults={'role':role})
            if perfil.role != role:perfil.role=role;perfil.save(update_fields=['role'])
            Saldo.objects.get_or_create(user=user)
        self.stdout.write(self.style.SUCCESS('Cuentas demo: admin/Money123, desarrollador/Money123 y usuario/Money123'))
