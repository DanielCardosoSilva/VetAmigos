from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Length

class ConsultaForm(FlaskForm):
    nome_animal = StringField("Nome do Animal", validators=[DataRequired(), Length(min=2)])
    tutor = StringField("Nome do Tutor", validators=[DataRequired(), Length(min=2)])
    data_hora = StringField("Data e Hora", validators=[DataRequired()])
    motivo = TextAreaField("Motivo", validators=[DataRequired()])
    submit = SubmitField("Guardar")