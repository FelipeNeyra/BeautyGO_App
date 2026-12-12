import calendar
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from website.constants import MONTHLY_SUBSCRIPTION_PRICE
from website.models import Prestador, Reserva, SuscripcionPrestador
from website.notificaciones import (
    notificar_recordatorio_reserva,
    notificar_recordatorio_suscripcion,
)


class Command(BaseCommand):
    help = 'Envía recordatorios de reservas y suscripciones pendientes.'

    def handle(self, *args, **options):
        del args, options
        enviados_reserva = self._enviar_recordatorios_reserva()
        enviados_suscripcion = self._enviar_recordatorios_suscripcion()
        self.stdout.write(self.style.SUCCESS(
            'Recordatorios enviados: '
            f'{enviados_reserva} de reservas, '
            f'{enviados_suscripcion} de suscripciones.'
        ))

    def _enviar_recordatorios_reserva(self):
        ahora = timezone.now()
        inicio = ahora + timedelta(hours=23, minutes=30)
        fin = ahora + timedelta(hours=24, minutes=30)
        reservation_ids = list(Reserva.objects.filter(
            hora_bloque__gte=inicio,
            hora_bloque__lt=fin,
            estado='Confirmada',
            recordatorio_24h_enviado=False,
        ).values_list('pk', flat=True))
        enviados = 0

        for reservation_id in reservation_ids:
            with transaction.atomic():
                reserva = Reserva.objects.select_for_update().get(
                    pk=reservation_id,
                )
                if (
                    reserva.recordatorio_24h_enviado
                    or reserva.estado != 'Confirmada'
                ):
                    continue
                if not notificar_recordatorio_reserva(reserva):
                    self.stderr.write(
                        f'No se pudo completar el recordatorio de la reserva '
                        f'{reserva.pk}; se volverá a intentar en la próxima '
                        'ejecución.'
                    )
                    continue
                reserva.recordatorio_24h_enviado = True
                reserva.save(update_fields=['recordatorio_24h_enviado'])
                enviados += 1

        return enviados

    def _enviar_recordatorios_suscripcion(self):
        hoy = timezone.localdate()
        ultimo_dia = calendar.monthrange(hoy.year, hoy.month)[1]
        if hoy.day < ultimo_dia - 2:
            return 0

        periodo = hoy.replace(day=1)
        prestadores = list(Prestador.objects.filter(
            estado_aprobacion=True,
            activo=True,
            usuario__isnull=False,
        ).order_by('pk'))
        enviados = 0

        for prestador in prestadores:
            with transaction.atomic():
                suscripcion, _ = SuscripcionPrestador.objects.get_or_create(
                    prestador=prestador,
                    periodo=periodo,
                    defaults={'monto': MONTHLY_SUBSCRIPTION_PRICE},
                )
                suscripcion = SuscripcionPrestador.objects.select_for_update().get(
                    pk=suscripcion.pk,
                )
                if (
                    suscripcion.estado != SuscripcionPrestador.PENDIENTE
                    or suscripcion.recordatorio_fin_periodo_enviado
                ):
                    continue
                if not notificar_recordatorio_suscripcion(suscripcion):
                    self.stderr.write(
                        f'No se pudo completar el recordatorio de suscripción '
                        f'del prestador {prestador.pk}; se volverá a intentar '
                        'en la próxima ejecución.'
                    )
                    continue
                suscripcion.recordatorio_fin_periodo_enviado = True
                suscripcion.save(
                    update_fields=['recordatorio_fin_periodo_enviado'],
                )
                enviados += 1

        return enviados
