"""Páginas HTML de animais (separadas da API REST)."""
from flask import Blueprint, abort, render_template
from flask_login import login_required
from sqlalchemy.orm import joinedload, selectinload
from extensions import db
from models import Animal

animais_paginas = Blueprint('animais_paginas', __name__)


@animais_paginas.get('/animais')
@login_required
def listar_animais_pagina():
    """Lista os animais, incluindo os arquivados para acesso ao histórico."""
    animais = db.session.execute(
        db.select(Animal).order_by(Animal.nome, Animal.id)
    ).scalars().all()
    return render_template('animais/lista.html', animais=animais)


@animais_paginas.get('/animais/<int:animal_id>')
@login_required
def detalhe_animal(animal_id):
    """Ficha completa do animal com consultas e proprietário."""
    animal = db.session.execute(
        db.select(Animal)
        .options(joinedload(Animal.dono), selectinload(Animal.consultas))
        .where(Animal.id == animal_id)
    ).scalar_one_or_none()
    if animal is None:
        abort(404)
    consultas = sorted(animal.consultas, key=lambda c: c.horario, reverse=True)
    return render_template('animais/detalhe.html', animal=animal, consultas=consultas)
