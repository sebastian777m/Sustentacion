<<<<<<< HEAD
# Money Track — Django

La conversión mantiene la organización `backend/` y `client/src/`, y conserva el CSS original. Django utiliza SQLite y crea la base de datos al iniciar.

## Funciones

- Registro con nombre validado, correo válido y contraseña de mínimo 8 caracteres con letras y números.
- Roles cliente, desarrollador y administrador; solo el administrador cambia roles.
- Bloqueo y desbloqueo de cuentas por administradores y desarrolladores, con mensaje al intentar iniciar sesión.
- Auditoría de accesos y operaciones, visible solo para el administrador.
- Movimientos, categorías, presupuestos, metas con plazo/aportes, y liberación del ahorro apartado al cancelar una meta.
- Reportes filtrables por período, categoría y tipo, con estadísticas y exportación CSV/PDF.
- Carga masiva transaccional con plantilla CSV, conserva las fechas y valida filas antes de guardar.
- Consulta de tasa de referencia USD/COP desde el servicio externo Frankfurter; si no responde, la app sigue funcionando.
- Avisos de actualización que el desarrollador programa con fecha/hora de inicio y final.

## Inicio en Windows

Requisitos: Python 3.12 o posterior. Desde PowerShell, entra a esta carpeta del proyecto y ejecuta:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python backend\manage.py migrate
python backend\manage.py seed_demo
python backend\manage.py runserver 127.0.0.1:8000
```

También puedes dar doble clic a `INICIAR.bat`. Abre <http://127.0.0.1:8000> y detén el servidor con `Ctrl+C` en la terminal.

## Cuentas de demostración

- Administrador: `admin` / `Money123`
- Desarrollador: `desarrollador` / `Money123`
- Cliente: `usuario` / `Money123`

El comando `seed_demo` crea esas cuentas si aún no existen. En la app, las cuentas nuevas se registran siempre como cliente.

## Recuperación por correo

En modo local, Django usa el backend de consola: imprime el correo con el código temporal en la terminal que ejecuta `runserver`. Para enviar correo real, configura `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` y `DEFAULT_FROM_EMAIL` como variables de entorno antes de iniciar Django.

## API externa y su limitación

El panel consulta la tasa de referencia diaria en el endpoint `https://api.frankfurter.dev/v2/rate/USD/COP`. Es una referencia estadística, no una oferta de cambio. La aplicación necesita conexión a Internet para cargarla. [Documentación oficial de Frankfurter](https://frankfurter.dev/).

El servidor integrado de Django es para demostración local; no publiques esta configuración directamente en Internet.
=======
# Sustentacion
>>>>>>> d79507c4887894c289209a65e40648375f9c146b
