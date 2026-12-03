
"""Formulários Flask-WTF do VetAmigos."""

from datetime import datetime

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    DateTimeLocalField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)


class AnimalFotoForm(FlaskForm):
    """Validação da fotografia no registo e edição de animais."""

    foto = FileField(
        "Fotografia do animal",
        validators=[
            Optional(),
            FileAllowed(
                ["png", "jpg", "jpeg", "gif", "webp"],
                message=(
                    "A fotografia deve ser PNG, JPG, JPEG, GIF ou WEBP."
                ),
            ),
        ],
    )


class ConsultaForm(FlaskForm):
    """Formulário de agendamento de consultas veterinárias."""

    animal_id = SelectField(
        "Animal",
        coerce=int,
        validators=[
            DataRequired(message="Selecione um animal."),
        ],
    )

    tutor = StringField(
        "Tutor",
        validators=[
            DataRequired(message="O tutor é obrigatório."),
            Length(max=100),
        ],
    )

    veterinario_id = SelectField(
        "Médico Veterinário responsável",
        coerce=int,
        validators=[
            DataRequired(
                message="Selecione um Médico Veterinário."
            ),
            NumberRange(
                min=1,
                message="Selecione um Médico Veterinário válido."
            ),
        ],
    )

    data_hora = DateTimeLocalField(
        "Data e Hora",
        format="%Y-%m-%dT%H:%M",
        validators=[
            DataRequired(
                message="Indique a data e hora da consulta."
            ),
        ],
    )

    motivo = TextAreaField(
        "Motivo da Consulta",
        validators=[
            DataRequired(
                message="Indique o motivo da consulta."
            ),
            Length(
                min=3,
                max=5000,
                message="O motivo deve ter entre 3 e 5000 caracteres.",
            ),
        ],
    )

    submit = SubmitField("Agendar Consulta")

    def validate_data_hora(self, campo):
        """Impede agendamentos para datas passadas."""

        if campo.data is None:
            return

        if campo.data <= datetime.now():
            raise ValidationError(
                "A consulta deve ser agendada para uma data futura."
            )
