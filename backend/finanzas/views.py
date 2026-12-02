import base64, csv, secrets, json, re, urllib.request
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, password_validation
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db.models import Count, Sum, Avg
from django.utils.dateparse import parse_date
from django.db import transaction, IntegrityError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Perfil, Saldo, Movimiento, MetaAhorro, Presupuesto, Actividad, Aviso

CATS={'PREDEFINIDO':['Mercado','Transporte','Salud','Educación','Servicios','Vivienda','Alimentación','Entretenimiento','Ropa','Tecnología','Mascotas','Otro'],'FIJO':['Arriendo','Servicios públicos','Internet','Telefonía','Suscripciones','Cuota de crédito','Seguros','Mensualidades app','Colegio/Universidad','Otro fijo'],'INUSUAL':['Reparaciones','Emergencias','Regalos','Multas','Viajes','Compras extraordinarias','Mantenimiento','Otro inusual'],'INGRESO':['Salario','Mesada','Freelance','Venta','Bono','Otros ingresos']}
def profile(u): return Perfil.objects.get_or_create(user=u)[0]
def staff_role(u): return profile(u).role in ('admin','desarrollador')
def is_admin(u): return profile(u).role == 'admin'
def log_activity(actor, action, detail, affected=None, request=None):
    ip=request.META.get('REMOTE_ADDR') if request else None
    Actividad.objects.create(actor=actor if actor and actor.is_authenticated else None, usuario_afectado=affected, accion=action, detalle=detail[:300], ip=ip)
def cash(v): return '$ {:,.0f} COP'.format(v or 0).replace(',','.')
def month_range(s):
    try:y,m=map(int,s.split('-'));a=date(y,m,1)
    except (ValueError,TypeError):a=timezone.localdate().replace(day=1)
    return a,(a.replace(day=28)+timedelta(days=4)).replace(day=1)
def cats(u,k):
    extras=profile(u).categories.get(k,[]);return CATS[k]+[x for x in extras if x.casefold() not in {c.casefold() for c in CATS[k]}]
def recurring(u):
    start=timezone.localdate().replace(day=1)
    for x in Movimiento.objects.filter(user=u,recurrente=True,tipo_movimiento='GASTO',tipo_gasto='FIJO'):
        b,_=Saldo.objects.get_or_create(user=u)
        if b.current>=x.valor and not Movimiento.objects.filter(user=u,categoria=x.categoria,descripcion=x.descripcion,created_at__date__gte=start).exists():
            with transaction.atomic():
                Movimiento.objects.create(user=u,categoria=x.categoria,tipo_movimiento='GASTO',tipo_gasto='FIJO',medio_pago=x.medio_pago,descripcion=x.descripcion,valor=x.valor,recurrente=True);b.current-=x.valor;b.save(update_fields=['current'])

def login_view(request):
    if request.user.is_authenticated:return redirect('home')
    if request.method=='POST':
        ident=request.POST.get('identifier','').strip();obj=User.objects.filter(email__iexact=ident).first() if '@' in ident else User.objects.filter(username__iexact=ident).first()
        if obj and profile(obj).is_blocked:
            messages.error(request,'Tu cuenta está bloqueada. Contacta a un desarrollador o administrador para solucionarlo.')
            return render(request,'finanzas/auth.html',{'mode':'login','title':'Iniciar sesión'})
        user=authenticate(request,username=obj.username if obj else ident,password=request.POST.get('password',''))
        if user:
            if profile(user).is_blocked:
                messages.error(request,'Tu cuenta está bloqueada. Contacta a un desarrollador o administrador para solucionarlo.')
            else:
                login(request,user);log_activity(user,'Inicio de sesión','Acceso exitoso',user,request);return redirect('home')
        else:messages.error(request,'Usuario/correo o contraseña incorrectos.')
    return render(request,'finanzas/auth.html',{'mode':'login','title':'Iniciar sesión'})

def register(request):
    if request.method=='POST':
        name=request.POST.get('name','').strip();email=request.POST.get('email','').strip().lower();pw=request.POST.get('password','')
        if not name or not all(ch.isalpha() or ch in " -'áéíóúÁÉÍÓÚñÑüÜ" for ch in name):messages.error(request,'El nombre solo puede contener letras, espacios y guiones.')
        else:
            try:validate_email(email)
            except ValidationError:messages.error(request,'Ingresa un correo válido que incluya @.')
            else:
                if len(pw)<8 or not any(c.isalpha() for c in pw) or not any(c.isdigit() for c in pw):messages.error(request,'La contraseña debe tener mínimo 8 caracteres e incluir letras y números.')
                elif User.objects.filter(email__iexact=email).exists() or User.objects.filter(username__iexact=email).exists():messages.error(request,'Ya existe una cuenta con ese correo.')
                else:
                    u=User.objects.create_user(username=email,email=email,password=pw,first_name=name[:150]);Perfil.objects.create(user=u);Saldo.objects.create(user=u);messages.success(request,'Cuenta creada como cliente. Ya puedes iniciar sesión.');return redirect('login')
    return render(request,'finanzas/auth.html',{'mode':'register','title':'Crear cuenta'})

def forgot(request):
    if request.method=='POST':
        email=request.POST.get('email','').strip();u=User.objects.filter(email__iexact=email).first()
        if not u:messages.error(request,'No existe una cuenta con ese correo.')
        else:
            p=profile(u);p.reset_code=f'{secrets.randbelow(1000000):06}';p.reset_expiry=timezone.now()+timedelta(minutes=15);p.save()
            try:
                send_mail('Código para recuperar Money Track',f'Tu código de recuperación es {p.reset_code}. Vence en 15 minutos.',None,[u.email],fail_silently=False)
                messages.success(request,'Enviamos un código al correo registrado. Si el servidor está en modo local, revisa la terminal donde ejecutaste Django.')
            except Exception:
                messages.error(request,'No se pudo enviar el correo. Revisa la configuración SMTP y vuelve a solicitar el código.')
    return render(request,'finanzas/auth.html',{'mode':'forgot','title':'Recuperar contraseña'})

def reset_password(request):
    u=User.objects.filter(email__iexact=request.POST.get('email','').strip()).first() if request.method=='POST' else None
    if u:
        p=profile(u);pw=request.POST.get('password','')
        if p.reset_code==request.POST.get('code') and p.reset_expiry and p.reset_expiry>timezone.now() and len(pw)>=8 and any(c.isalpha() for c in pw) and any(c.isdigit() for c in pw):
            u.set_password(pw);u.save();p.reset_code='';p.reset_expiry=None;p.save();messages.success(request,'Contraseña actualizada. Inicia sesión.');return redirect('login')
    messages.error(request,'Código inválido, vencido o contraseña que no cumple mínimo 8 caracteres con letras y números.');return redirect('forgot')
def logout_view(request):
    if request.user.is_authenticated:log_activity(request.user,'Cierre de sesión','Sesión finalizada',request.user,request)
    logout(request);return redirect('login')

@login_required
def home(request):
    u=request.user;p=profile(u);recurring(u);tab=request.GET.get('tab','inicio');users=User.objects.order_by('first_name','username');target=u;staff=p.role in ('admin','desarrollador')
    if staff and request.GET.get('user_id','').isdigit():target=users.filter(id=request.GET['user_id']).first() or u
    rows=Movimiento.objects.select_related('user') if staff else Movimiento.objects.filter(user=u)
    q=request.GET.get('q','').strip();kind=request.GET.get('kind','');category=request.GET.get('category','');fm=request.GET.get('month','')
    if q:rows=rows.filter(descripcion__icontains=q)|rows.filter(categoria__icontains=q)
    if kind in ('GASTO','INGRESO'):rows=rows.filter(tipo_movimiento=kind)
    if category:rows=rows.filter(categoria=category)
    if fm:rows=rows.filter(created_at__startswith=fm)
    month=request.GET.get('month_report',timezone.localdate().strftime('%Y-%m'));start,end=month_range(month);rr=Movimiento.objects.filter(user=target) if request.GET.get('date_from') or request.GET.get('date_to') else Movimiento.objects.filter(user=target,created_at__date__gte=start,created_at__date__lt=end)
    date_from=parse_date(request.GET.get('date_from','')) if request.GET.get('date_from') else None;date_to=parse_date(request.GET.get('date_to','')) if request.GET.get('date_to') else None
    report_category=request.GET.get('report_category','');report_kind=request.GET.get('report_kind','')
    if date_from:rr=rr.filter(created_at__date__gte=date_from)
    if date_to:rr=rr.filter(created_at__date__lte=date_to)
    if report_category:rr=rr.filter(categoria=report_category)
    if report_kind in ('GASTO','INGRESO'):rr=rr.filter(tipo_movimiento=report_kind)
    category_stats=list(rr.filter(tipo_movimiento='GASTO').values('categoria').annotate(total=Sum('valor'),cantidad=Count('id')).order_by('-total')[:10])
    expense_count=rr.filter(tipo_movimiento='GASTO').count();average_expense=rr.filter(tipo_movimiento='GASTO').aggregate(avg=Avg('valor'))['avg'] or Decimal(0)
    day_stats=list(rr.values('created_at__date').annotate(total=Sum('valor'),cantidad=Count('id')).order_by('created_at__date'))
    inc=sum(rr.filter(tipo_movimiento='INGRESO').values_list('valor',flat=True),Decimal(0));costs={k:sum(rr.filter(tipo_movimiento='GASTO',tipo_gasto=k).values_list('valor',flat=True),Decimal(0)) for k in ('PREDEFINIDO','FIJO','INUSUAL')};total=sum(costs.values(),Decimal(0))
    prevstart=(start-timedelta(days=1)).replace(day=1);previous=sum(Movimiento.objects.filter(user=target,created_at__date__gte=prevstart,created_at__date__lt=start,tipo_movimiento='GASTO').values_list('valor',flat=True),Decimal(0))
    bal,_=Saldo.objects.get_or_create(user=u);goals=MetaAhorro.objects.filter(user=u);held=sum(goals.values_list('ahorrado',flat=True),Decimal(0));available=max(Decimal(0),bal.current-held)
    cs,ce=month_range(timezone.localdate().strftime('%Y-%m'));cur=Movimiento.objects.filter(user=target,created_at__date__gte=cs,created_at__date__lt=ce);dashinc=sum(cur.filter(tipo_movimiento='INGRESO').values_list('valor',flat=True),Decimal(0));dashexp=sum(cur.filter(tipo_movimiento='GASTO').values_list('valor',flat=True),Decimal(0))
    budget_rows=[]
    for b in Presupuesto.objects.filter(user=u,mes=timezone.localdate().strftime('%Y-%m')):
        used=sum(cur.filter(categoria=b.categoria,tipo_movimiento='GASTO').values_list('valor',flat=True),Decimal(0));budget_rows.append({'item':b,'used':used,'percent':min(100,int(used*100/b.limite)) if b.limite else 0})
    edit_qs=Movimiento.objects.all() if staff else Movimiento.objects.filter(user=u)
    edit_move=edit_qs.filter(id=request.GET.get('edit')).first() if request.GET.get('edit','').isdigit() else None
    user_rows=[{'user':x,'role':profile(x).role,'blocked':profile(x).is_blocked} for x in users] if staff else []
    ctx={'user_profile':p,'is_admin':p.role=='admin','is_developer':p.role=='desarrollador','is_staff_role':staff,'tab':tab,'title':{'inicio':'Resumen','movimientos':'Movimientos','metas':'Metas de ahorro','reportes':'Reportes','sustentacion':'Guía de sustentación','categorias':'Categorías','presupuestos':'Presupuestos','usuarios':'Gestión de usuarios','carga':'Carga de datos','avisos':'Avisos','bitacora':'Auditoría'}.get(tab,'Money Track'),'users':users,'user_rows':user_rows,'target_user':target,'edit_move':edit_move,'rows':rows[:300],'row_count':rows.count(),'search':q,'kind_filter':kind,'category_filter':category,'month_filter':fm,'categories':{k:cats(u,k) for k in CATS},'defaults':CATS,'category_types':[('PREDEFINIDO','Gastos generales'),('FIJO','Gastos fijos'),('INUSUAL','Gastos inusuales'),('INGRESO','Ingresos')],'divisions':[('PREDEFINIDO','Generales'),('FIJO','Fijos'),('INUSUAL','Inusuales')],'budget_categories':cats(u,'PREDEFINIDO')+cats(u,'FIJO')+cats(u,'INUSUAL'),'balance':bal,'available':available,'income':dashinc,'expenses':dashexp,'balance_month':dashinc-dashexp,'metas':goals,'held':held,'month':month,'report_rows':rr,'category_stats':category_stats,'expense_count':expense_count,'average_expense':average_expense,'day_stats':day_stats,'date_from':request.GET.get('date_from',''),'date_to':request.GET.get('date_to',''),'report_category':report_category,'report_kind':report_kind,'report_income':inc,'report_costs':costs,'report_total':total,'report_balance':inc-total,'previous_total':previous,'budgets':budget_rows,'today':timezone.localdate(),'announcements':Aviso.objects.filter(activo=True,desde__lte=timezone.now(),hasta__gte=timezone.now()),'all_announcements':Aviso.objects.all() if staff else Aviso.objects.none(),'audit_rows':Actividad.objects.select_related('actor','usuario_afectado')[:250] if p.role=='admin' else [],'active_users':User.objects.filter(is_active=True).count(),'blocked_users':Perfil.objects.filter(is_blocked=True).count()}
    return render(request,'finanzas/dashboard.html',ctx)

@login_required
def action(request):
    if request.method!='POST':return redirect('home')
    u=request.user;p=profile(u);a=request.POST.get('action','')
    try:
        if a in ('move_save','move_delete'):
            owner=get_object_or_404(User,id=request.POST.get('user_id')) if staff_role(u) and request.POST.get('user_id') else u
            if a=='move_delete':
                x=get_object_or_404(Movimiento,id=request.POST.get('id'))
                if not staff_role(u) and x.user_id!=u.id:raise ValueError('No tienes permiso para eliminar ese movimiento.')
                b,_=Saldo.objects.get_or_create(user=x.user);b.current+=x.valor if x.tipo_movimiento=='GASTO' else -x.valor;b.save();log_activity(u,'Eliminó movimiento',f'{x.descripcion} · {x.valor} COP',x.user,request);x.delete();messages.success(request,'Movimiento eliminado.')
            else:
                v=Decimal(request.POST.get('valor','0'));typ=request.POST.get('tipo_movimiento','GASTO');kind='INGRESO' if typ=='INGRESO' else request.POST.get('tipo_gasto','PREDEFINIDO');desc=request.POST.get('descripcion','').strip()
                if v<=0 or not desc:raise ValueError('Ingresa un valor positivo y una descripción.')
                b,_=Saldo.objects.get_or_create(user=owner);x=get_object_or_404(Movimiento,id=request.POST['id']) if request.POST.get('id') else None
                if x:
                    if not staff_role(u) and x.user_id!=u.id:raise ValueError('No tienes permiso para modificar ese movimiento.')
                    b,_=Saldo.objects.get_or_create(user=x.user);old=-x.valor if x.tipo_movimiento=='INGRESO' else x.valor;new=-v if typ=='INGRESO' else v;newbalance=b.current-(new-old);owner=x.user
                else:newbalance=b.current+(v if typ=='INGRESO' else -v);x=Movimiento(user=owner)
                if newbalance<0:raise ValueError('No hay saldo suficiente. Registra ingresos antes de nuevos gastos.')
                x.categoria=request.POST.get('categoria','Otro');x.tipo_movimiento=typ;x.tipo_gasto=kind;x.medio_pago=request.POST.get('medio_pago','Efectivo');x.descripcion=desc;x.valor=v;x.recurrente=bool(request.POST.get('recurrente')) and typ=='GASTO' and kind=='FIJO';x.save();b.current=newbalance;b.save();log_activity(u,'Movimiento',f'{typ} {v} COP · {desc}',owner,request);messages.success(request,'Movimiento guardado.')
        elif a=='import_csv' and staff_role(u):
            import_file=request.FILES.get('csv_file')
            if not import_file or import_file.size>5*1024*1024:raise ValueError('Selecciona un CSV de máximo 5 MB.')
            text=import_file.read().decode('utf-8-sig');reader=csv.DictReader(StringIO(text));required={'Tipo','Categoría','Descripción','COP'}
            if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):raise ValueError('CSV inválido. Usa la plantilla descargable con encabezados Tipo, Categoría, Descripción y COP.')
            owner=get_object_or_404(User,id=request.POST.get('user_id')) if staff_role(u) and request.POST.get('user_id') else u
            b,_=Saldo.objects.get_or_create(user=owner);batch=[];imported_dates=[];delta=Decimal(0)
            for line,row in enumerate(reader,start=2):
                typ=(row.get('Tipo') or '').strip().upper();kind=(row.get('Clase') or 'PREDEFINIDO').strip().upper();amount=Decimal((row.get('COP') or '0').replace('$','').replace(' ','').replace(',','.').strip());desc=(row.get('Descripción') or '').strip();cat=(row.get('Categoría') or '').strip()
                if typ not in ('GASTO','INGRESO') or amount<=0 or not desc or not cat:raise ValueError(f'Fila {line}: tipo, monto, categoría o descripción inválidos.')
                if typ=='GASTO' and kind not in ('PREDEFINIDO','FIJO','INUSUAL'):raise ValueError(f'Fila {line}: clase de gasto inválida.')
                if typ=='INGRESO':kind='INGRESO'
                raw_date=(row.get('Fecha') or '').strip()
                date_value=parse_date(raw_date) if raw_date else timezone.localdate()
                if raw_date and not date_value:
                    for date_format in ('%d/%m/%Y %H:%M','%d/%m/%Y'):
                        try:date_value=datetime.strptime(raw_date,date_format).date();break
                        except ValueError:pass
                if not date_value:raise ValueError(f'Fila {line}: fecha inválida; usa AAAA-MM-DD.')
                created_at=timezone.make_aware(datetime.combine(date_value,time(12,0)))
                batch.append(Movimiento(user=owner,categoria=cat[:60],tipo_movimiento=typ,tipo_gasto=kind,medio_pago=(row.get('Pago') or 'Efectivo')[:50],descripcion=desc[:160],valor=amount,recurrente=(row.get('Recurrente') or '').strip().lower() in ('si','sí','true','1') and typ=='GASTO' and kind=='FIJO',created_at=created_at))
                imported_dates.append(created_at)
                delta+=amount if typ=='INGRESO' else -amount
            if not batch:raise ValueError('El archivo no contiene movimientos.')
            if b.current+delta<0:raise ValueError('La importación dejaría el saldo en negativo. Corrige el archivo primero.')
            with transaction.atomic():
                Movimiento.objects.bulk_create(batch)
                for movement,imported_date in zip(batch,imported_dates):movement.created_at=imported_date
                Movimiento.objects.bulk_update(batch,['created_at'])
                b.current+=delta;b.save(update_fields=['current'])
            log_activity(u,'Importó movimientos',f'{len(batch)} registros CSV',owner,request);messages.success(request,f'Se importaron {len(batch)} movimientos.')
        elif a=='goal_save':
            image=request.POST.get('imagen_url','').strip();up=request.FILES.get('imagen')
            if up:
                data=up.read(4*1024*1024+1)
                if len(data)>4*1024*1024 or not up.content_type.startswith('image/'):raise ValueError('La imagen debe ser de máximo 4 MB.')
                image=f'data:{up.content_type};base64,'+base64.b64encode(data).decode()
            target=Decimal(request.POST.get('objetivo','0'));enddate=parse_date(request.POST.get('fecha','')) if request.POST.get('fecha') else None
            if target<=0:raise ValueError('El objetivo debe ser mayor que cero.')
            if enddate and enddate<timezone.localdate():raise ValueError('La fecha límite debe ser futura.')
            MetaAhorro.objects.create(user=u,titulo=request.POST.get('titulo','').strip(),objetivo=target,fecha_inicio=timezone.localdate(),fecha=enddate,imagen=image,descripcion=request.POST.get('descripcion','').strip());messages.success(request,'Meta creada.')
        elif a=='goal_add':
            g=get_object_or_404(MetaAhorro,id=request.POST.get('id'),user=u);v=Decimal(request.POST.get('aporte','0'));b,_=Saldo.objects.get_or_create(user=u);held=sum(MetaAhorro.objects.filter(user=u).values_list('ahorrado',flat=True),Decimal(0))
            if v<=0 or v>g.objetivo-g.ahorrado or v>b.current-held:raise ValueError('Aporte inválido o saldo disponible insuficiente.')
            g.ahorrado+=v;g.save(update_fields=['ahorrado']);log_activity(u,'Aportó a meta',f'{v} COP · {g.titulo}',u,request);messages.success(request,'Aporte apartado para tu meta.')
        elif a=='goal_delete':
            goal=get_object_or_404(MetaAhorro,id=request.POST.get('id'),user=u);released=goal.ahorrado;log_activity(u,'Canceló meta',f'{goal.titulo}; se liberan {released} COP',u,request);goal.delete();messages.success(request,f'Meta cancelada. {cash(released)} vuelven a tu saldo disponible.')
        elif a=='category_add':
            k=request.POST.get('kind');name=request.POST.get('name','').strip()
            if k not in CATS or not name:raise ValueError('Categoría inválida.')
            data=p.categories or {};entries=data.setdefault(k,[])
            if name.casefold() not in {v.casefold() for v in entries+CATS[k]}:entries.append(name)
            p.categories=data;p.save(update_fields=['categories']);log_activity(u,'Creó categoría',name,u,request);messages.success(request,'Categoría guardada.')
        elif a=='category_delete':
            k=request.POST.get('kind');name=request.POST.get('name','');data=p.categories or {};data[k]=[v for v in data.get(k,[]) if v.casefold()!=name.casefold()];p.categories=data;p.save(update_fields=['categories']);log_activity(u,'Eliminó categoría',name,u,request);messages.success(request,'Categoría eliminada.')
        elif a=='announcement_save' and p.role in ('desarrollador','admin'):
            start_at=timezone.make_aware(__import__('datetime').datetime.fromisoformat(request.POST['desde']))
            end_at=timezone.make_aware(__import__('datetime').datetime.fromisoformat(request.POST['hasta']))
            if end_at<=start_at:raise ValueError('El horario final debe ser posterior al inicial.')
            notice=Aviso.objects.create(titulo=request.POST.get('titulo','').strip(),mensaje=request.POST.get('mensaje','').strip(),desde=start_at,hasta=end_at,creado_por=u);log_activity(u,'Publicó aviso',notice.titulo,None,request);messages.success(request,'Aviso programado.')
        elif a=='announcement_delete' and p.role in ('desarrollador','admin'):
            notice=get_object_or_404(Aviso,id=request.POST.get('id'));notice.delete();messages.success(request,'Aviso eliminado.')
        elif a=='budget_save':
            k=request.POST.get('category','');v=Decimal(request.POST.get('limit','0'));m=request.POST.get('month',timezone.localdate().strftime('%Y-%m'))
            if k not in cats(u,'PREDEFINIDO')+cats(u,'FIJO')+cats(u,'INUSUAL') or v<=0:raise ValueError('Elige una categoría y un límite válido.')
            Presupuesto.objects.update_or_create(user=u,mes=m,categoria=k,defaults={'limite':v});log_activity(u,'Actualizó presupuesto',f'{k}: {v} COP · {m}',u,request);messages.success(request,'Presupuesto guardado.')
        elif a=='budget_delete':
            budget=get_object_or_404(Presupuesto,id=request.POST.get('id'),user=u);log_activity(u,'Eliminó presupuesto',f'{budget.categoria} · {budget.mes}',u,request);budget.delete();messages.success(request,'Presupuesto eliminado.')
        elif a in ('user_save','user_delete','user_block','user_unblock') and staff_role(u):
            target=get_object_or_404(User,id=request.POST.get('id'))
            if a=='user_block':
                if target.id==u.id:raise ValueError('No puedes bloquear tu propia cuenta.')
                reason=request.POST.get('reason','').strip()[:240];prof=profile(target);prof.is_blocked=True;prof.blocked_reason=reason or 'Bloqueo administrativo';prof.save();target.is_active=False;target.save(update_fields=['is_active']);log_activity(u,'Bloqueó usuario',prof.blocked_reason,target,request);messages.success(request,'Usuario bloqueado.')
            elif a=='user_unblock':
                prof=profile(target);prof.is_blocked=False;prof.blocked_reason='';prof.save();target.is_active=True;target.save(update_fields=['is_active']);log_activity(u,'Desbloqueó usuario','Acceso restaurado',target,request);messages.success(request,'Usuario desbloqueado.')
            elif a=='user_delete' and p.role=='admin':
                if target.id==u.id:raise ValueError('No puedes eliminar tu propia cuenta de administrador.')
                target.delete();messages.success(request,'Usuario eliminado.')
            elif p.role=='admin':
                target.first_name=request.POST.get('name','').strip();target.email=request.POST.get('email','').strip().lower();target.save();prof=profile(target);new_role=request.POST.get('role','cliente')
                if new_role not in dict(Perfil.ROLES):raise ValueError('Rol inválido.')
                prof.role=new_role;prof.save();log_activity(u,'Actualizó usuario',f'Rol asignado: {new_role}',target,request);messages.success(request,'Usuario actualizado. Las contraseñas solo las cambia cada usuario desde recuperación.')
            else:raise ValueError('Solo el administrador puede cambiar roles o eliminar usuarios.')
        else:raise ValueError('Acción no válida o sin permisos.')
    except (ValueError,InvalidOperation) as exc:messages.error(request,str(exc) or 'Revisa los datos.')
    except IntegrityError:messages.error(request,'Ya existe un registro con esos datos.')
    return redirect(request.POST.get('next') or 'home')

@login_required
def export_csv(request):
    month=request.GET.get('month',timezone.localdate().strftime('%Y-%m'));start,end=month_range(month);p=profile(request.user);u=request.user
    if p.role in ('admin','desarrollador') and request.GET.get('user_id','').isdigit():u=get_object_or_404(User,id=request.GET['user_id'])
    rows=Movimiento.objects.filter(user=u) if request.GET.get('date_from') or request.GET.get('date_to') else Movimiento.objects.filter(user=u,created_at__date__gte=start,created_at__date__lt=end)
    if request.GET.get('date_from'):rows=rows.filter(created_at__date__gte=parse_date(request.GET['date_from']))
    if request.GET.get('date_to'):rows=rows.filter(created_at__date__lte=parse_date(request.GET['date_to']))
    if request.GET.get('category'):rows=rows.filter(categoria=request.GET['category'])
    if request.GET.get('kind') in ('GASTO','INGRESO'):rows=rows.filter(tipo_movimiento=request.GET['kind'])
    out=StringIO();w=csv.writer(out);w.writerow(['Fecha','Tipo','Clase','Categoría','Descripción','Pago','COP','Recurrente'])
    for x in rows:w.writerow([timezone.localtime(x.created_at).strftime('%d/%m/%Y %H:%M'),x.tipo_movimiento,x.tipo_gasto,x.categoria,x.descripcion,x.medio_pago,x.valor,'Sí' if x.recurrente else 'No'])
    r=HttpResponse('\ufeff'+out.getvalue(),content_type='text/csv; charset=utf-8');r['Content-Disposition']=f'attachment; filename="moneytrack-{month}.csv"';return r

@login_required
def certificate(request):
    month=request.GET.get('month',timezone.localdate().strftime('%Y-%m'));start,end=month_range(month);p=profile(request.user);u=request.user
    if p.role in ('admin','desarrollador') and request.GET.get('user_id','').isdigit():u=get_object_or_404(User,id=request.GET['user_id'])
    rows=Movimiento.objects.filter(user=u) if request.GET.get('date_from') or request.GET.get('date_to') else Movimiento.objects.filter(user=u,created_at__date__gte=start,created_at__date__lt=end)
    if request.GET.get('date_from'):rows=rows.filter(created_at__date__gte=parse_date(request.GET['date_from']))
    if request.GET.get('date_to'):rows=rows.filter(created_at__date__lte=parse_date(request.GET['date_to']))
    if request.GET.get('category'):rows=rows.filter(categoria=request.GET['category'])
    if request.GET.get('kind') in ('GASTO','INGRESO'):rows=rows.filter(tipo_movimiento=request.GET['kind'])
    inc=sum(rows.filter(tipo_movimiento='INGRESO').values_list('valor',flat=True),Decimal(0));spent=sum(rows.filter(tipo_movimiento='GASTO').values_list('valor',flat=True),Decimal(0))
    from reportlab.pdfgen import canvas
    buff=BytesIO();pdf=canvas.Canvas(buff);y=800;lines=['MONEY TRACK - CERTIFICADO MENSUAL',f'Usuario: {u.get_full_name() or u.username}',f'Correo: {u.email}',f'Periodo: {month}',f'Ingresos: {cash(inc)}',f'Gastos: {cash(spent)}',f'Balance: {cash(inc-spent)}','','MOVIMIENTOS']+[f'{timezone.localtime(x.created_at):%d/%m/%Y %H:%M} | {x.tipo_movimiento} | {x.tipo_gasto} | {x.categoria} | {cash(x.valor)} | {x.descripcion}' for x in rows]
    for line in lines:
        if y<45:pdf.showPage();y=800
        pdf.drawString(42,y,line[:115]);y-=16
    pdf.save();buff.seek(0);r=HttpResponse(buff.getvalue(),content_type='application/pdf');r['Content-Disposition']=f'attachment; filename="moneytrack-{month}.pdf"';return r


@login_required
def exchange_rate(request):
    try:
        req=urllib.request.Request('https://api.frankfurter.dev/v2/rate/USD/COP',headers={'User-Agent':'MoneyTrack/1.0'})
        with urllib.request.urlopen(req,timeout=6) as response: data=json.loads(response.read().decode('utf-8'))
        return HttpResponse(json.dumps({'ok':True,'base':data['base'],'quote':data['quote'],'rate':data['rate'],'date':data['date']}),content_type='application/json')
    except Exception:
        return HttpResponse(json.dumps({'ok':False,'error':'El servicio de tasas no está disponible en este momento.'}),content_type='application/json',status=503)

@login_required
def csv_template(request):
    response=HttpResponse('Fecha,Tipo,Clase,Categoría,Descripción,Pago,COP,Recurrente\n2026-01-15,GASTO,PREDEFINIDO,Alimentación,Compra de ejemplo,Efectivo,25000,No\n',content_type='text/csv; charset=utf-8')
    response['Content-Disposition']='attachment; filename="plantilla_movimientos_moneytrack.csv"';return response
