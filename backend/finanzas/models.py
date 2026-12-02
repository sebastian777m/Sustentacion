from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

class Perfil(models.Model):
    ROLES = [('cliente', 'Cliente'), ('desarrollador', 'Desarrollador'), ('admin', 'Administrador')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    role = models.CharField(max_length=20, choices=ROLES, default='cliente')
    categories = models.JSONField(default=dict, blank=True)
    reset_code = models.CharField(max_length=6, blank=True)
    reset_expiry = models.DateTimeField(null=True, blank=True)
    is_blocked = models.BooleanField(default=False)
    blocked_reason = models.CharField(max_length=240, blank=True)

    def __str__(self): return self.user.username

class Saldo(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='saldo')
    current = models.DecimalField(max_digits=14, decimal_places=2, default=0)

class Movimiento(models.Model):
    MOVEMENTS = [('GASTO', 'Gasto'), ('INGRESO', 'Ingreso')]
    EXPENSE_TYPES = [('PREDEFINIDO', 'General'), ('FIJO', 'Fijo'), ('INUSUAL', 'Inusual'), ('INGRESO', 'Ingreso')]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='movimientos')
    categoria = models.CharField(max_length=60)
    tipo_movimiento = models.CharField(max_length=20, choices=MOVEMENTS, default='GASTO')
    tipo_gasto = models.CharField(max_length=20, choices=EXPENSE_TYPES, default='PREDEFINIDO')
    medio_pago = models.CharField(max_length=50, default='Efectivo')
    descripcion = models.CharField(max_length=160)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    recurrente = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta: ordering = ['-created_at']

class MetaAhorro(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='metas')
    titulo = models.CharField(max_length=100)
    objetivo = models.DecimalField(max_digits=14, decimal_places=2)
    fecha_inicio = models.DateField(default=timezone.localdate)
    fecha = models.DateField(null=True, blank=True)
    imagen = models.TextField(blank=True)
    ahorrado = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    descripcion = models.CharField(max_length=240, blank=True)

class Presupuesto(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='presupuestos')
    mes = models.CharField(max_length=7)
    categoria = models.CharField(max_length=60)
    limite = models.DecimalField(max_digits=14, decimal_places=2)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['user','mes','categoria'], name='unique_budget_by_user_month_category')]

class Actividad(models.Model):
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='actividades_realizadas')
    usuario_afectado = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='actividades_recibidas')
    accion = models.CharField(max_length=60)
    detalle = models.CharField(max_length=300)
    ip = models.GenericIPAddressField(null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ['-fecha']

class Aviso(models.Model):
    titulo = models.CharField(max_length=100)
    mensaje = models.TextField(max_length=1000)
    desde = models.DateTimeField()
    hasta = models.DateTimeField()
    activo = models.BooleanField(default=True)
    creado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='avisos_creados')
    creado_en = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ['-desde']
