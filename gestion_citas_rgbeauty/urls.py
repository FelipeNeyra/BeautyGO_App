"""
URL configuration for gestion_citas_rgbeauty project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, reverse_lazy
from website.views import home
from website import views as vistas
#Librería de Vistas de Autenticación
from django.contrib.auth import views as auth_views
from website.forms import CorreoAuthenticationForm

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('reservas/', vistas.reservas, name='reservas'),
    path(
        'reservas/<int:pk>/calificar/',
        vistas.calificar_servicio,
        name='calificar_servicio',
    ),
    path(
        'reservas/<int:pk>/cancelar/',
        vistas.cancelar_reserva,
        name='cancelar_reserva',
    ),
    path('favoritos', vistas.favoritos, name='favoritos'),

    #Registro y Login
    path('registro/', vistas.vista_registro, name='registro'),
    path('login/',
        vistas.BeautyGoLoginView.as_view(
            template_name='website/login.html',
            authentication_form=CorreoAuthenticationForm,
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),

    #Recuperación de contraseña
    path(
        'recuperar-contrasena/',
        auth_views.PasswordResetView.as_view(
            template_name='website/cuenta/recuperar_contrasena.html',
            email_template_name='website/cuenta/recuperar_contrasena_email.txt',
            html_email_template_name=(
                'website/cuenta/recuperar_contrasena_email.html'
            ),
            subject_template_name=(
                'website/cuenta/recuperar_contrasena_asunto.txt'
            ),
            success_url=reverse_lazy('password_reset_done'),
        ),
        name='password_reset',
    ),
    path(
        'recuperar-contrasena/enviado/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='website/cuenta/recuperar_contrasena_enviado.html',
        ),
        name='password_reset_done',
    ),
    path(
        'recuperar-contrasena/<uidb64>/<token>/',
        vistas.BeautyGoPasswordResetConfirmView.as_view(
            template_name='website/cuenta/establecer_contrasena.html',
            success_url=reverse_lazy('login'),
        ),
        name='password_reset_confirm',
    ),

    #Datos de cuenta y cambio de contraseña
    path('home/datos_cuenta', vistas.vista_editar_informacion_usuario, name='datos_usuario'),
    path(
        'cambiar_contraseña/',
        vistas.CambiarPasswordView.as_view(),
        name='password_change',
    ),
    path('cambiar_contraseña/hecho', auth_views.PasswordChangeDoneView.as_view(
        template_name='website/cuenta/cambiar_contraseña_hecho.html'), 
        name='password_change_done'),

    #Sección de Prestadores
    path('home/solicitudes', vistas.vista_solicitud_prestadores, name='solicitud_prestador'),
    path('prestador/', vistas.vista_prestador, name='vista_prestador'),
    path('servicios/<int:pk>/', vistas.detalle_servicio, name='detalle_servicio'),

     #Sección de Administración
    path('administración/', vistas.vista_administrador, name='vista_administrador'),
    path(
        'administración/liquidaciones/inventario.pdf',
        vistas.descargar_inventario_liquidaciones_pdf,
        name='descargar_inventario_liquidaciones_pdf',
    ),
    path(
        'administración/<int:pk>/documentos/<str:tipo>/',
        vistas.descargar_documento_prestador,
        name='descargar_documento_prestador',
    ),
    path('administración/<int:pk>/estado/', vistas.vista_aprobar_rechazar_solicitud, name='estado_solicitud'),
    path(
        'administración/<int:pk>/estado-activo/',
        vistas.vista_actualizar_estado_prestador,
        name='estado_activo_prestador',
    ),
    path('administración/<int:pk>/suscripcion/', vistas.vista_actualizar_suscripcion, name='actualizar_suscripcion'),

]
