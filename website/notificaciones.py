from django.core.mail import send_mail
from django.template.loader import render_to_string

from .models import Administrador


def enviar_correo_seguro(destinatario, asunto, mensaje):
    if not isinstance(destinatario, str) or not destinatario.strip():
        return False

    try:
        html_message = render_to_string(
            'website/cuenta/notificacion_email.html',
            {'asunto': asunto, 'mensaje': mensaje},
        )
        return send_mail(
            asunto,
            mensaje,
            None,
            [destinatario.strip()],
            fail_silently=False,
            html_message=html_message,
        ) > 0
    except Exception as e:
        print(f"Error enviando correo: {e}")
        return False


def notificar_bienvenida(usuario):
    destinatario = getattr(usuario, 'email', '')
    nombre = usuario.get_full_name() or usuario.get_username()
    enviar_correo_seguro(
        destinatario,
        '¡Te damos la bienvenida a BeautyGO!',
        f"""Hola {nombre},

Tu cuenta de BeautyGO fue creada correctamente.
Ya puedes iniciar sesión y explorar los servicios disponibles.

Saludos,
Equipo BeautyGO""",
    )


def notificar_contrasena_actualizada(usuario):
    nombre = usuario.get_full_name() or usuario.get_username()
    enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        'Tu contraseña de BeautyGO fue actualizada',
        f"""Hola {nombre},

Te confirmamos que la contraseña de tu cuenta de BeautyGO fue actualizada.
Si no realizaste este cambio, ponte en contacto con el equipo de BeautyGO.

Saludos,
Equipo BeautyGO""",
    )


def notificar_reserva_creada(reserva):
    cliente = reserva.cliente_idcliente
    servicios = list(reserva.servicios.select_related(
        'prestador_idprestador__usuario',
    ))
    pago = reserva.pago_set.order_by('idpago').first()
    abono = pago.monto_total if pago else 'No registrado'
    metodo_pago = pago.metodo_pago if pago else 'No registrado'
    datos_reserva = _datos_reserva(reserva, servicios, abono, metodo_pago)

    enviar_correo_seguro(
        getattr(cliente, 'correo', ''),
        'Comprobante de tu reserva en BeautyGO',
        f"""Hola {cliente.nombre or 'cliente'},

Tu reserva fue creada correctamente. Estos son los datos del comprobante:

{datos_reserva}

Saludos,
Equipo BeautyGO""",
    )

    prestadores_notificados = set()
    for servicio in servicios:
        prestador = servicio.prestador_idprestador
        usuario_prestador = getattr(prestador, 'usuario', None)
        destinatario = getattr(usuario_prestador, 'email', '')
        if destinatario and destinatario not in prestadores_notificados:
            prestadores_notificados.add(destinatario)
            nombre_prestador = (
                usuario_prestador.get_full_name()
                or usuario_prestador.get_username()
            )
            enviar_correo_seguro(
                destinatario,
                'Nueva reserva recibida en BeautyGO',
                f"""Hola {nombre_prestador},

Has recibido una nueva reserva:

{datos_reserva}

Saludos,
Equipo BeautyGO""",
            )


def _datos_reserva(reserva, servicios=None, abono=None, metodo_pago=None):
    if servicios is None:
        servicios = list(reserva.servicios.select_related(
            'prestador_idprestador__usuario',
        ))
    if abono is None or metodo_pago is None:
        pago = reserva.pago_set.order_by('idpago').first()
        abono = pago.monto_total if pago else 'No registrado'
        metodo_pago = pago.metodo_pago if pago else 'No registrado'
    nombres_servicios = ', '.join(servicio.nombre for servicio in servicios)
    return (
        f"Reserva: {reserva.idreserva}\n"
        f"Fecha y hora: {reserva.hora_bloque.strftime('%d/%m/%Y %H:%M')}\n"
        f"Dirección: {reserva.direccion_visita}\n"
        f"Servicios: {nombres_servicios or 'No especificados'}\n"
        f"Abono registrado: ${abono}\n"
        f"Método de pago: {metodo_pago}"
    )


def notificar_recordatorio_reserva(reserva):
    datos_reserva = _datos_reserva(reserva)
    entregas_correctas = True
    destinatarios = 0
    cliente = reserva.cliente_idcliente
    correo_cliente = getattr(cliente, 'correo', '')
    if correo_cliente:
        destinatarios += 1
        entregas_correctas = enviar_correo_seguro(
            correo_cliente,
            f'Recordatorio de tu reserva {reserva.idreserva} en BeautyGO',
            f"""Hola {cliente.nombre or 'cliente'},

Te recordamos que tienes una reserva dentro de aproximadamente 24 horas:

{datos_reserva}

Saludos,
Equipo BeautyGO""",
        ) and entregas_correctas
    else:
        entregas_correctas = False

    prestadores_notificados = set()
    for servicio in reserva.servicios.select_related(
        'prestador_idprestador__usuario',
    ):
        usuario_prestador = getattr(
            servicio.prestador_idprestador,
            'usuario',
            None,
        )
        destinatario = getattr(usuario_prestador, 'email', '')
        if not destinatario or destinatario in prestadores_notificados:
            continue
        prestadores_notificados.add(destinatario)
        destinatarios += 1
        nombre = (
            usuario_prestador.get_full_name()
            or usuario_prestador.get_username()
        )
        entregas_correctas = enviar_correo_seguro(
            destinatario,
            f'Recordatorio de reserva {reserva.idreserva} en BeautyGO',
            f"""Hola {nombre},

Te recordamos que tienes una reserva dentro de aproximadamente 24 horas:

{datos_reserva}

Saludos,
Equipo BeautyGO""",
        ) and entregas_correctas

    return destinatarios > 0 and entregas_correctas


def notificar_cambio_estado_reserva(reserva):
    estado = str(reserva.estado).strip().upper()
    estados_notificables = {
        'CONFIRMADA': 'confirmada',
        'RECHAZADA': 'rechazada',
        'COMPLETADA': 'completada',
        'CANCELADA': 'cancelada',
    }
    if estado not in estados_notificables:
        return

    cliente = reserva.cliente_idcliente
    fecha = reserva.hora_bloque.strftime('%d/%m/%Y %H:%M')
    informacion_devolucion = ''
    if estado == 'CANCELADA':
        pago = reserva.pago_set.order_by('idpago').first()
        if pago:
            informacion_devolucion = (
                f"\nAbono: ${pago.monto_total}.\n"
                "La devolución se registra solo como simulación; "
                "no se realizó una transacción de reembolso real."
            )
        else:
            informacion_devolucion = (
                "\nNo se encontró un abono registrado. "
                "No se realizó una transacción de reembolso real."
            )
    mensaje_cliente = f"""Hola {cliente.nombre or 'cliente'},

El estado de tu reserva {reserva.idreserva} fue actualizado a:
{estados_notificables[estado]}.

Fecha y hora: {fecha}
Dirección: {reserva.direccion_visita}{informacion_devolucion}

Saludos,
Equipo BeautyGO"""
    enviar_correo_seguro(
        getattr(cliente, 'correo', ''),
        f'Actualización de tu reserva {reserva.idreserva}',
        mensaje_cliente,
    )

    if estado == 'CANCELADA':
        prestadores_notificados = set()
        for servicio in reserva.servicios.select_related(
            'prestador_idprestador__usuario',
        ):
            usuario_prestador = getattr(
                servicio.prestador_idprestador,
                'usuario',
                None,
            )
            destinatario = getattr(usuario_prestador, 'email', '')
            if destinatario and destinatario not in prestadores_notificados:
                prestadores_notificados.add(destinatario)
                nombre_prestador = (
                    usuario_prestador.get_full_name()
                    or usuario_prestador.get_username()
                )
                enviar_correo_seguro(
                    destinatario,
                    f'Reserva {reserva.idreserva} cancelada',
                    f"""Hola {nombre_prestador},

La reserva {reserva.idreserva} fue cancelada por el cliente.
Fecha y hora: {fecha}
Dirección: {reserva.direccion_visita}

Saludos,
Equipo BeautyGO""",
                )


def notificar_postulacion_recibida(prestador):
    usuario = getattr(prestador, 'usuario', None)
    if usuario is None:
        return
    nombre = usuario.get_full_name() or usuario.get_username()
    enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        'Recibimos tu solicitud para ser prestador en BeautyGO',
        f"""Hola {nombre},

Recibimos tu solicitud para ofrecer servicios en BeautyGO.
Quedó pendiente de revisión y te avisaremos cuando haya una decisión.

Saludos,
Equipo BeautyGO""",
    )


def notificar_nueva_postulacion_administradores(prestador):
    usuario = getattr(prestador, 'usuario', None)
    if usuario is None:
        return
    nombre = usuario.get_full_name() or usuario.get_username()
    destinatarios = set(
        Administrador.objects.select_related('usuario')
        .filter(usuario__isnull=False)
        .exclude(usuario__email='')
        .values_list('usuario__email', flat=True)
    )
    for destinatario in destinatarios:
        enviar_correo_seguro(
            destinatario,
            'Nueva solicitud de prestador pendiente en BeautyGO',
            f"""Se recibió una nueva solicitud de prestador.

Postulante: {nombre}
Correo: {usuario.email or 'No informado'}
Especialidad: {prestador.especialidad}

Ingresa al panel de administración para revisar los antecedentes.
""",
        )


def notificar_postulacion_kyc(prestador):
    if prestador.estado_aprobacion is None:
        return

    aprobada = prestador.estado_aprobacion
    estado = 'aprobada' if aprobada else 'rechazada'
    usuario = getattr(prestador, 'usuario', None)
    nombre = (
        usuario.get_full_name() or usuario.get_username()
        if usuario else 'postulante'
    )
    enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        f'Tu solicitud de prestador fue {estado}',
        f"""Hola {nombre},

La solicitud de tu cuenta de prestador en BeautyGO fue {estado}.
""",
    )


def notificar_nueva_calificacion(calificacion):
    servicio = calificacion.servicio
    prestador = servicio.prestador_idprestador
    usuario = getattr(prestador, 'usuario', None)
    if usuario is None:
        return
    nombre = usuario.get_full_name() or usuario.get_username()
    comentario = calificacion.comentario.strip() or 'Sin comentario'
    enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        f'Recibiste una nueva calificación para {servicio.nombre}',
        f"""Hola {nombre},

El servicio {servicio.nombre} recibió una nueva calificación:
Puntuación: {calificacion.puntuacion}/5
Comentario: {comentario}

Saludos,
Equipo BeautyGO""",
    )


def notificar_estado_perfil_prestador(prestador, activo):
    usuario = getattr(prestador, 'usuario', None)
    if usuario is None:
        return
    nombre = usuario.get_full_name() or usuario.get_username()
    estado = 'reactivado' if activo else 'desactivado'
    detalle = (
        'Tu perfil vuelve a estar disponible en BeautyGO.'
        if activo
        else 'Tu perfil ya no aparecerá disponible para nuevas reservas. '
        'Tus datos e historial se conservan.'
    )
    enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        f'Tu perfil de prestador fue {estado}',
        f"""Hola {nombre},

Administración ha {estado} tu perfil de prestador.
{detalle}

Saludos,
Equipo BeautyGO""",
    )


def notificar_suscripcion_pagada(suscripcion):
    prestador = suscripcion.prestador
    usuario = getattr(prestador, 'usuario', None)
    nombre = (
        usuario.get_full_name() or usuario.get_username()
        if usuario else 'prestador'
    )
    enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        'Pago de suscripción registrado en BeautyGO',
        f"""Hola {nombre},

El pago de tu suscripción fue registrado correctamente.
Período: {suscripcion.periodo:%m/%Y}
Monto: ${suscripcion.monto}

Saludos,
Equipo BeautyGO""",
    )


def notificar_recordatorio_suscripcion(suscripcion):
    prestador = suscripcion.prestador
    usuario = getattr(prestador, 'usuario', None)
    if usuario is None:
        return False
    nombre = usuario.get_full_name() or usuario.get_username()
    return enviar_correo_seguro(
        getattr(usuario, 'email', ''),
        'Recordatorio: suscripción BeautyGO pendiente',
        f"""Hola {nombre},

La suscripción de tu perfil para {suscripcion.periodo:%m/%Y} continúa pendiente.
Monto: ${suscripcion.monto}
Recuerda regularizarla antes del cierre del mes.

Saludos,
Equipo BeautyGO""",
    )
