from decimal import Decimal

from django.db import models
from django.conf import settings
from django.core.files.storage import storages
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    StepValueValidator,
)
from django.utils.text import slugify
from django.contrib.auth.models import User

def get_private_img_storage():
    return storages["default"]

def get_private_doc_storage():
    return storages["private_docs"]


def servicio_image_upload_to(instance, filename):
    service_name = slugify(instance.nombre) or 'servicio'
    return f'imagenes/{service_name}/{instance.pk}-{filename}'


def prestador_identification_upload_to(instance, filename):
    return f'documentos/{instance.get_usuario_email()}/{filename}'


def sanitary_certificate_upload_to(instance, filename):
    return f'documentos/{instance.get_prestador_email()}/{filename}'


# ---------- ACTORES PRINCIPALES ----------
class Cliente(models.Model):
    idcliente = models.AutoField(db_column='idCliente', primary_key=True)
    nombre = models.CharField(max_length=45, null=True, blank=True)
    correo = models.EmailField(
        max_length=254,
        unique=True,
        null=True,
        blank=True,
    )
    direccion_domicilio = models.CharField(max_length=45)
    telefono = models.CharField(max_length=12)
    nivel_acceso = models.CharField(
        max_length=10,
        default='cliente'
    )

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perfil_cliente',
        null=True,
        blank=True,
    )

    def __str__(self):
        return self.nombre or self.correo or f'Cliente {self.pk}'

    class Meta:
        db_table = 'cliente'


class Prestador(models.Model):
    idprestador = models.AutoField(db_column='idPrestador', primary_key=True)
    especialidad = models.CharField(max_length=45)
    servicios_ofrecidos = models.JSONField(default=list, blank=True)
    radio_cobertura = models.CharField(max_length=100)
    numero_certificacion_sanitaria = models.CharField(
        db_column='id_certificacion_sanitaria',
        max_length=45,
        null=True,
        blank=True,
    )
    estado_aprobacion = models.BooleanField(null=True, blank=True)
    activo = models.BooleanField(default=True)
    nivel_acceso = models.CharField(
            max_length=10,
            default='prestador'
        )

    usuario = models.OneToOneField(
            settings.AUTH_USER_MODEL,
            on_delete=models.CASCADE,
            related_name='perfil_prestador',
            null=True,
            blank=True,
        )

    def __init__(self, *args, **kwargs):
        if 'numCertificacion_sanitaria' in kwargs:
            legacy_value = kwargs.pop('numCertificacion_sanitaria')
            kwargs.setdefault('numero_certificacion_sanitaria', legacy_value)
        super().__init__(*args, **kwargs)

    def __str__(self):
        return f'Prestador {self.pk}'

    def get_usuario_email(self):
        return self.usuario.email

    cedula_identificacion = models.FileField(
        upload_to=prestador_identification_upload_to,
        storage=get_private_doc_storage,
        null=True,
        blank=True,
    )

    class Meta:
        db_table = 'prestador'

class DocumentoCertificacionSanitaria(models.Model):
    prestador = models.ForeignKey(
        Prestador,
        on_delete=models.CASCADE,
        related_name="documentoCertificacion",
    )

    def get_prestador_email(self):
            prestador_object = Prestador.objects.get(idprestador=self.prestador.idprestador)
            return prestador_object.usuario.email

    archivo = models.FileField(
        upload_to=sanitary_certificate_upload_to,
        storage=get_private_doc_storage,
    )
    fecha_subida = models.DateTimeField(auto_now_add=True)

    class Meta:
            db_table = 'documentocertificacionsanitaria'
    
class SuscripcionPrestador(models.Model):
    PENDIENTE = 'pendiente'
    PAGADA = 'pagada'
    ESTADOS = [
        (PENDIENTE, 'Pendiente'),
        (PAGADA, 'Pagada'),
    ]

    prestador = models.ForeignKey(
        Prestador,
        on_delete=models.CASCADE,
        related_name='suscripciones',
    )
    periodo = models.DateField()
    monto = models.PositiveIntegerField(default=5000)
    estado = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    fecha_pago = models.DateTimeField(null=True, blank=True)
    recordatorio_fin_periodo_enviado = models.BooleanField(default=False)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='suscripciones_registradas',
    )

    class Meta:
        db_table = 'suscripcion_prestador'
        constraints = [
            models.UniqueConstraint(
                fields=['prestador', 'periodo'],
                name='unique_suscripcion_prestador_periodo',
            )
        ]
        ordering = ['-periodo', 'prestador_id']

    def __str__(self):
        return f'{self.prestador} · {self.periodo:%Y-%m}'


class Administrador(models.Model):
    idadministrador = models.IntegerField(
        db_column='idAdministrador',
        primary_key=True)
    nivel_acceso = models.CharField(
                max_length=13,
                default='administrador'
            )

    usuario = models.OneToOneField(
                settings.AUTH_USER_MODEL,
                on_delete=models.CASCADE,
                related_name='perfil_administrador',
                null=True,
                blank=True,
            )

    def __str__(self):
            return f'Administrador {self.pk}'

    class Meta:
        db_table = 'administrador'


# ---------- RESERVAS Y SERVICIOS ----------
class Reserva(models.Model):
    idreserva = models.IntegerField(db_column='idReserva', primary_key=True)
    fecha = models.DateField()
    hora_bloque = models.DateTimeField()
    direccion_visita = models.CharField(max_length=45)
    estado = models.CharField(max_length=45)
    recordatorio_24h_enviado = models.BooleanField(default=False)
    cliente_idcliente = models.ForeignKey(
        Cliente,
        on_delete=models.CASCADE,
        db_column='cliente_idCliente')
    servicios = models.ManyToManyField(
        'Servicio',
        through='ReservaHasServicio',
        related_name='reservas')

    def __str__(self):
        return str(self.idreserva)

    class Meta:
        db_table = 'reserva'


class Servicio(models.Model):
    CATEGORIAS = [
        ('Peluquería', 'Peluquería'),
        ('Uñas', 'Uñas'),
        ('Faciales', 'Faciales'),
        ('Cejas', 'Cejas'),
        ('Pestañas', 'Pestañas'),
        ('Otros', 'Otros'),
    ]

    idservicio = models.IntegerField(db_column='idServicio', primary_key=True)
    categoria = models.CharField(
        max_length=30,
        choices=CATEGORIAS,
        blank=True,
        default='',
    )
    nombre = models.CharField(max_length=45)
    descripcion = models.TextField(max_length=500, blank=True, default='')
    duracion = models.IntegerField()
    precio_base = models.IntegerField()
    categoria_personalizada = models.CharField(
        max_length=30,
        blank=True,
        default='',
    )
    imagen_ejemplo = models.FileField(
        upload_to=servicio_image_upload_to,
        storage=get_private_img_storage,
        null=True,
        blank=True,
    )
    prestador_idprestador = models.ForeignKey(
        Prestador,
        on_delete=models.CASCADE,
        db_column='prestador_idPrestador',
        related_name='servicios',
    )
    liquidaciones = models.ManyToManyField(
        'Liquidacion',
        through='ServicioHasLiquidacion',
        related_name='servicios')

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = 'servicio'


class CalificacionServicio(models.Model):
    reserva = models.ForeignKey(
        Reserva,
        on_delete=models.CASCADE,
        related_name='calificaciones',
    )
    servicio = models.ForeignKey(
        Servicio,
        on_delete=models.CASCADE,
        related_name='calificaciones',
    )
    puntuacion = models.DecimalField(
        max_digits=2,
        decimal_places=1,
        validators=[
            MinValueValidator(
                Decimal('0.5'),
                message='La calificación mínima es de 0,5 estrellas.',
            ),
            MaxValueValidator(
                Decimal('5.0'),
                message='La calificación máxima es de 5 estrellas.',
            ),
            StepValueValidator(
                Decimal('0.5'),
                message='Selecciona incrementos de media estrella.',
            ),
        ],
    )
    comentario = models.TextField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'calificacion_servicio'
        constraints = [
            models.UniqueConstraint(
                fields=['reserva', 'servicio'],
                name='unique_calificacion_reserva_servicio',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(puntuacion__gte=Decimal('0.5'))
                    & models.Q(puntuacion__lte=Decimal('5.0'))
                ),
                name='calificacion_servicio_rango_valido',
            ),
        ]


class ServicioFavorito(models.Model):
    cliente = models.ForeignKey(
        Cliente,
        on_delete=models.CASCADE,
        related_name='servicios_favoritos',
    )
    servicio = models.ForeignKey(
        Servicio,
        on_delete=models.CASCADE,
        related_name='favoritos_clientes',
    )

    class Meta:
        db_table = 'servicio_favorito'
        constraints = [
            models.UniqueConstraint(
                fields=['cliente', 'servicio'],
                name='unique_cliente_servicio_favorito',
            ),
        ]


class ReservaHasServicio(models.Model):
    reserva = models.ForeignKey(
        Reserva,
        on_delete=models.CASCADE,
        db_column='reserva_idReserva')
    servicio = models.ForeignKey(
        Servicio,
        on_delete=models.CASCADE,
        db_column='servicio_idServicio')

    class Meta:
        db_table = 'reserva_has_servicio'
        constraints = [
            models.UniqueConstraint(
                fields=['reserva', 'servicio'],
                name='unique_reserva_servicio')
        ]

# ---------- LIQUIDACIONES ----------
class Liquidacion(models.Model):
    idliquidacion = models.IntegerField(
        db_column='idLiquidacion',
        primary_key=True)
    monto_bruto_total = models.IntegerField()
    porcentaje_comision = models.FloatField()
    monto_comision_spa = models.IntegerField()
    monto_neto_prestador = models.IntegerField()
    administrador_idadministrador = models.ForeignKey(
        Administrador,
        on_delete=models.CASCADE,
        db_column='administrador_idAdministrador')

    def __str__(self):
        return str(self.idliquidacion)

    class Meta:
        db_table = 'liquidacion'


class ServicioHasLiquidacion(models.Model):
    servicio = models.ForeignKey(
        Servicio,
        on_delete=models.CASCADE,
        db_column='servicio_idServicio')
    liquidacion = models.ForeignKey(
        Liquidacion,
        on_delete=models.CASCADE,
        db_column='liquidacion_idLiquidacion')

    class Meta:
        db_table = 'servicio_has_liquidacion'
        constraints = [
            models.UniqueConstraint(
                fields=['servicio', 'liquidacion'],
                name='unique_servicio_liquidacion')
        ]

# ---------- PAGOS ----------
class Pago(models.Model):
    idpago = models.IntegerField(db_column='idPago', primary_key=True)
    monto_total = models.IntegerField()
    metodo_pago = models.CharField(max_length=45)
    reserva_idreserva = models.ForeignKey(
        Reserva,
        on_delete=models.CASCADE,
        db_column='reserva_idReserva')

    def __str__(self):
        return str(self.idpago)

    class Meta:
        db_table = 'pago'