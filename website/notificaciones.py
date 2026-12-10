from django.core.mail import send_mail


def enviar_correo_seguro(destinatario, asunto, mensaje):
    if not isinstance(destinatario, str) or not destinatario.strip():
        return

    try:
        send_mail(
            asunto,
            mensaje,
            None,
            [destinatario.strip()],
            fail_silently=False,
        )
    except Exception as e:
        print(f"Error enviando correo: {e}")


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


def notificar_reserva_creada(reserva):
    cliente = reserva.cliente_idcliente
    servicios = list(reserva.servicios.select_related(
        'prestador_idprestador__usuario',
    ))
    nombres_servicios = ', '.join(servicio.nombre for servicio in servicios)
    pago = reserva.pago_set.order_by('idpago').first()
    abono = pago.monto_total if pago else 'No registrado'
    metodo_pago = pago.metodo_pago if pago else 'No registrado'
    fecha = reserva.hora_bloque.strftime('%d/%m/%Y %H:%M')
    datos_reserva = (
        f"Reserva: {reserva.idreserva}\n"
        f"Fecha y hora: {fecha}\n"
        f"Dirección: {reserva.direccion_visita}\n"
        f"Servicios: {nombres_servicios or 'No especificados'}\n"
        f"Abono registrado: ${abono}\n"
        f"Método de pago: {metodo_pago}"
    )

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
    mensaje_cliente = f"""Hola {cliente.nombre or 'cliente'},

El estado de tu reserva {reserva.idreserva} fue actualizado a:
{estados_notificables[estado]}.

Fecha y hora: {fecha}
Dirección: {reserva.direccion_visita}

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
