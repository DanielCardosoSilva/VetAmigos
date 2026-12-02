
"""Formulários Flask-WTF do VetAmigos."""

from datetime import datetime

from flask_wtf import FlaskForm

from wtforms import (
    SelectField,
    StringField,
    DateTimeLocalField,
    TextAreaField,
    SubmitField
)

from wtforms.validators import (
    DataRequired,
    Length,
    ValidationError
)


class ConsultaForm(FlaskForm):
    """Formulário de agendamento de consultas veterinárias."""

    animal_id = SelectField(
        "Animal",
        coerce=int,
        validators=[
            DataRequired(message="Selecione um animal.")
        ]
    )

    tutor = StringField(
        "Tutor",
        render_kw={"readonly": True}
    )

    data_hora = DateTimeLocalField(
        "Data e Hora",
        format="%Y-%m-%dT%H:%M",
        validators=[
            DataRequired(
                message="Selecione a data e hora da consulta."
            )
        ]
    )

    motivo = TextAreaField(
        "Motivo da Consulta",
        validators=[
            DataRequired(
                message="Indique o motivo da consulta."
            ),
            Length(
                min=5,
                max=1000,
                message="O motivo deve ter entre 5 e 1000 caracteres."
            )
        ]
    )

    submit = SubmitField("Agendar Consulta")

    def validate_data_hora(self, campo):
        """Impede agendamentos para datas passadas."""
        if campo.data and campo.data <= datetime.now():
            raise ValidationError(
                "A consulta deve ser agendada para uma data futura."
            )
