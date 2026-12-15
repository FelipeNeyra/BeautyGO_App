import re

from django import forms
from .models import CalificacionServicio, Cliente, Prestador, Servicio
from django.contrib.auth.forms import (
    AuthenticationForm,
    SetPasswordForm,
    UserCreationForm,
)
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
import magic

User = get_user_model()


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True

    def value_from_datadict(self, data, files, name):
        if hasattr(files, 'getlist'):
            return files.getlist(name)
        return files.get(name)


class MultipleFileField(forms.FileField):
    def clean(self, data, initial=None):
        if isinstance(data, (list, tuple)):
            if not data:
                if self.required:
                    raise forms.ValidationError(
                        'Adjunta al menos un documento.',
                        code='required',
                    )
                return []
            return data
        return super().clean(data, initial)


class CorreoAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label='Correo electrónico')

    def clean_username(self):
        email = self.cleaned_data['username']
        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return email
        except User.MultipleObjectsReturned:
            raise forms.ValidationError(
                'No es posible iniciar sesión con este correo.'
            )
        return user.get_username()


class BeautyGoSetPasswordForm(SetPasswordForm):
    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('new_password1')
        if password and self.user.check_password(password):
            self.add_error(
                'new_password1',
                ValidationError(
                    'La nueva contraseña debe ser distinta de la actual.',
                    code='password_unchanged',
                ),
            )
        return cleaned_data


# Formulario de Registro de Usuario (Base de Cuentas)
class RegistroForm(UserCreationForm):
    username = forms.CharField(label='Usuario')
    email = forms.EmailField(label='Correo electrónico')

    class Meta:
        model = User
        fields = ['username', 'email']

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Este correo ya está registrado')
        return email

class EditarUsuarioForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username', 'email']

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Este correo ya está registrado')
        return email


class TelephoneInput(forms.TextInput):
    input_type = 'tel'


# Formulario de Registro de Cliente
class RegistroClienteForm(forms.ModelForm):
    telefono = forms.CharField(
        max_length=20,
        label='Teléfono',
        widget=TelephoneInput(attrs={
            'pattern': r'^(\+?56)?9\d{8}$',
            'placeholder': 'Ej. +56912345678',
        }),
    )

    class Meta:
        model = Cliente
        fields = ['nombre', 'direccion_domicilio', 'telefono']

    def clean_telefono(self):
        telefono = re.sub(r'[\s-]', '', self.cleaned_data['telefono'])
        if not re.fullmatch(r'(?:\+?56)?9[0-9]{8}', telefono):
            raise forms.ValidationError(
                'Ingresa un número de teléfono chileno válido '
                '(ej. +56912345678 o 912345678).'
            )
        return telefono


# Formulario de Registro de Prestador
class RegistroPrestadorForm(forms.ModelForm):
    OTRO_SERVICIO = 'otro'
    MAX_CERTIFICATION_DOCUMENTS = 5
    CEDULA_EXTENSIONS = {'.jpg', '.jpeg', '.png'}
    CERTIFICATION_EXTENSIONS = {'.pdf', '.docx'}

    servicios_ofrecidos = forms.MultipleChoiceField(
        choices=[
            *[
                category
                for category in Servicio.CATEGORIAS
                if category[0] != 'Otros'
            ],
            (OTRO_SERVICIO, 'Otro'),
        ],
        label='Servicios que quieres ofrecer',
        required=False,
        widget=forms.CheckboxSelectMultiple(
            attrs={'class': 'provider-service-options'},
        ),
    )
    especialidad_personalizada = forms.CharField(
        max_length=45,
        required=False,
        label='¿Qué otro servicio ofreces?',
        widget=forms.TextInput(attrs={
            'class': 'provider-form-control',
            'placeholder': 'Escribe el servicio que ofreces',
        }),
    )
    especialidad = forms.CharField(widget=forms.HiddenInput, required=False)
    cedula_identificacion = forms.FileField(
        label='Cédula de identidad',
        help_text='Adjunta una imagen JPG o PNG.',
        widget=forms.ClearableFileInput(attrs={
            'class': 'provider-form-control',
            'accept': '.jpg,.jpeg,.png,image/jpeg,image/png',
        }),
    )
    documentos_certificacion = MultipleFileField(
        label='Documentos de certificación sanitaria',
        help_text='Puedes adjuntar hasta 5 archivos PDF o DOCX.',
        widget=MultipleFileInput(attrs={
            'class': 'provider-form-control',
            'multiple': True,
            'accept': '.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        }),
        required=True,
    )

    class Meta:
        model = Prestador
        fields = [
            'servicios_ofrecidos',
            'especialidad',
            'radio_cobertura',
            'cedula_identificacion',
        ]

    def __init__(self, *args, **kwargs):
        if args and args[0] is not None:
            data = args[0]
            if (
                'servicios_ofrecidos' not in data
                and data.get('especialidad')
            ):
                data = data.copy()
                data.setlist(
                    'servicios_ofrecidos',
                    [data.get('especialidad')],
                )
                args = (data, *args[1:])
        elif kwargs.get('data') is not None:
            data = kwargs['data']
            if (
                'servicios_ofrecidos' not in data
                and data.get('especialidad')
            ):
                data = data.copy()
                data.setlist(
                    'servicios_ofrecidos',
                    [data.get('especialidad')],
                )
                kwargs['data'] = data

        super().__init__(*args, **kwargs)
        if self.instance.pk and not self.is_bound:
            self.initial['servicios_ofrecidos'] = (
                self.instance.servicios_ofrecidos
                or [self.instance.especialidad]
            )

        self.fields['radio_cobertura'].label = 'Comuna o sector'
        self.fields['radio_cobertura'].widget.attrs.update({
            'class': 'provider-form-control',
            'placeholder': 'Ej. Copiapó',
            'pattern': r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ ]+',
        })

    def _validate_magic_extension(self, uploaded_file, allowed_extensions, allowed_mimes):
        name = (uploaded_file.name or '').lower()
        extension = '.' + name.rsplit('.', 1)[-1] if '.' in name else ''
        if extension not in allowed_extensions:
            raise forms.ValidationError(
                'La extensión del archivo no está admitida.'
            )

        try:
            uploaded_file.seek(0)
            detected_mime = magic.Magic(mime=True).from_buffer(
                uploaded_file.read(4096)
            )
            uploaded_file.seek(0)
        except (magic.MagicException, OSError):
            detected_mime = None

        if detected_mime not in allowed_mimes:
            raise forms.ValidationError(
                'El contenido del archivo no corresponde con su extensión.'
            )

    def clean_cedula_identificacion(self):
        cedula = self.cleaned_data.get('cedula_identificacion')
        if cedula:
            self._validate_magic_extension(
                cedula,
                self.CEDULA_EXTENSIONS,
                {'image/jpeg', 'image/png'},
            )
        return cedula

    def clean_documentos_certificacion(self):
        documents = self.files.getlist('documentos_certificacion')
        if not documents:
            raise forms.ValidationError(
                'Adjunta al menos un documento de certificación sanitaria.'
            )
        if len(documents) > self.MAX_CERTIFICATION_DOCUMENTS:
            raise forms.ValidationError(
                'Límite de documentos sobrepasado: puedes adjuntar hasta 5.'
            )
        for document in documents:
            self._validate_magic_extension(
                document,
                self.CERTIFICATION_EXTENSIONS,
                {
                    'application/pdf',
                    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                    'application/zip',
                },
            )
        return documents

    def clean(self):
        cleaned_data = super().clean()
        selected_services = cleaned_data.get('servicios_ofrecidos', [])
        if not selected_services:
            self.add_error(
                'servicios_ofrecidos',
                'Debes seleccionar al menos una categoría de servicio para postular.',
            )
        offered_services = [
            service
            for service in selected_services
            if service != self.OTRO_SERVICIO
        ]

        if self.OTRO_SERVICIO in selected_services:
            especialidad_personalizada = cleaned_data.get(
                'especialidad_personalizada', ''
            ).strip()
            if not especialidad_personalizada:
                self.add_error(
                    'especialidad_personalizada',
                    'Escribe el servicio que ofreces.',
                )
            else:
                offered_services.append(especialidad_personalizada)

        if offered_services:
            cleaned_data['servicios_ofrecidos'] = offered_services
            cleaned_data['especialidad'] = offered_services[0]

        return cleaned_data

    def clean_radio_cobertura(self):
        radio_cobertura = self.cleaned_data['radio_cobertura']
        if not re.fullmatch(
            r'[A-Za-zÁÉÍÓÚÜÑáéíóúüñ ]+',
            radio_cobertura,
        ):
            raise forms.ValidationError(
                'Ingresa un nombre de comuna o sector válido (solo letras y espacios).'
            )
        return radio_cobertura


class ServicioForm(forms.ModelForm):
    OTRA_CATEGORIA = 'Otros'
    MAX_IMAGE_SIZE = 500 * 1024
    DURACIONES = (
        (30, '30 min'),
        (45, '45 min'),
        (60, '60 min'),
        (90, '90 min'),
        (120, '120 min'),
    )
    categoria = forms.ChoiceField(
        choices=[('', 'Selecciona una categoría'), *Servicio.CATEGORIAS],
        label='Categoría',
        widget=forms.Select(attrs={'class': 'provider-form-control'}),
        error_messages={
            'required': 'Selecciona una categoría.',
            'invalid_choice': 'Selecciona una categoría válida.',
        },
    )
    categoria_personalizada = forms.CharField(
        max_length=30,
        required=False,
        label='¿Qué tipo de servicio vas a publicar?',
        widget=forms.TextInput(attrs={
            'class': 'provider-form-control',
            'placeholder': 'Ej. Maquillaje artístico, depilación',
        }),
    )
    nombre = forms.CharField(
        max_length=45,
        label='Nombre del servicio',
        widget=forms.TextInput(attrs={
            'class': 'provider-form-control',
            'placeholder': 'Ej. Manicure permanente',
        }),
        error_messages={'required': 'Ingresa el nombre del servicio.'},
    )
    descripcion = forms.CharField(
        max_length=500,
        label='Descripción del servicio',
        widget=forms.Textarea(attrs={
            'class': 'provider-form-control',
            'rows': 3,
            'placeholder': 'Describe qué incluye el servicio.',
        }),
        error_messages={'required': 'Ingresa una descripción del servicio.'},
    )
    duracion = forms.TypedChoiceField(
        choices=DURACIONES,
        coerce=int,
        label='Duración',
        widget=forms.Select(attrs={'class': 'provider-form-control'}),
        error_messages={
            'required': 'Selecciona una duración.',
            'invalid_choice': 'Selecciona una duración válida.',
        },
    )
    precio_base = forms.IntegerField(
        min_value=1000,
        max_value=2147483647,
        label='Precio (CLP)',
        widget=forms.NumberInput(attrs={
            'class': 'provider-form-control',
            'min': 1000,
            'step': 1000,
            'placeholder': '25.000',
        }),
        error_messages={
            'required': 'Ingresa el precio del servicio.',
            'min_value': 'El precio mínimo es $1.000 CLP.',
            'max_value': 'El precio supera el máximo permitido.',
            'invalid': 'Ingresa un precio válido en pesos chilenos.',
        },
    )
    imagen_ejemplo = forms.FileField(
        required=False,
        label='Imagen del servicio',
        help_text=(
            'Opcional. Si no adjuntas una imagen, se mostrará una imagen '
            'genérica. Formatos JPG o PNG, máximo 500 KB.'
        ),
        widget=forms.ClearableFileInput(attrs={
            'class': 'provider-form-control',
            'accept': '.jpg,.jpeg,.png,image/jpeg,image/png',
        }),
    )

    class Meta:
        model = Servicio
        fields = [
            'categoria',
            'categoria_personalizada',
            'nombre',
            'descripcion',
            'duracion',
            'precio_base',
            'imagen_ejemplo',
        ]

    def clean_imagen_ejemplo(self):
        uploaded_images = self.files.getlist('imagen_ejemplo')
        if len(uploaded_images) > 1:
            raise forms.ValidationError(
                'Límite de documentos sobrepasado: solo puedes adjuntar una imagen.'
            )

        image = self.cleaned_data.get('imagen_ejemplo')
        if not image:
            return image
        if image.size > self.MAX_IMAGE_SIZE:
            raise forms.ValidationError(
                'La imagen supera el tamaño máximo permitido de 500 KB.'
            )

        filename = (image.name or '').lower()
        extension = '.' + filename.rsplit('.', 1)[-1] if '.' in filename else ''
        if extension not in {'.jpg', '.jpeg', '.png'}:
            raise forms.ValidationError(
                'La extensión del archivo no está admitida. Usa JPG o PNG.'
            )

        try:
            image.seek(0)
            mime_type = magic.Magic(mime=True).from_buffer(image.read(4096))
            image.seek(0)
        except (magic.MagicException, OSError):
            raise forms.ValidationError(
                'No fue posible verificar el formato de la imagen.'
            )
        if mime_type not in {'image/jpeg', 'image/png'}:
            raise forms.ValidationError(
                'La extensión del archivo no está admitida. Usa JPG o PNG.'
            )
        return image

    def clean_categoria_personalizada(self):
        return self.cleaned_data['categoria_personalizada'].strip()

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('categoria') == self.OTRA_CATEGORIA:
            if not cleaned_data.get('categoria_personalizada'):
                self.add_error(
                    'categoria_personalizada',
                    'Indica qué tipo de servicio vas a publicar.',
                )
        else:
            cleaned_data['categoria_personalizada'] = ''
        return cleaned_data

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        if not nombre:
            raise forms.ValidationError('Ingresa el nombre del servicio.')
        return nombre

    def clean_descripcion(self):
        descripcion = self.cleaned_data['descripcion'].strip()
        if not descripcion:
            raise forms.ValidationError('Ingresa una descripción del servicio.')
        return descripcion


class CalificacionServicioForm(forms.ModelForm):
    class Meta:
        model = CalificacionServicio
        fields = ['puntuacion', 'comentario']
        widgets = {
            'puntuacion': forms.HiddenInput(),
            'comentario': forms.Textarea(attrs={
                'rows': 3,
                'maxlength': 500,
                'placeholder': '¿Cómo fue tu experiencia? (opcional)',
            }),
        }

    def clean_comentario(self):
        return self.cleaned_data['comentario'].strip()
