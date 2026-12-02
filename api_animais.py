
"""API REST de gestão de animais do VetAmigos."""

from datetime import date
from math import isfinite

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import Animal, Cliente


animais_api = Blueprint(
    "animais_api",
    __name__,
    url_prefix="/api/animais"
)


def validar_dados(dados, criacao=False):
    """Valida e converte os campos recebidos em JSON."""
    if not isinstance(dados, dict) or not dados:
        return None, ("JSON inválido ou vazio.", 400)

    permitidos = {
        "nome", "especie", "raca",
        "data_nascimento", "peso", "cliente_id"
    }

    desconhecidos = set(dados) - permitidos

    if desconhecidos:
        return None, (
            "Campos desconhecidos: " + ", ".join(sorted(desconhecidos)),
            422
        )

    if criacao:
        for campo in ("nome", "especie"):
            if campo not in dados:
                return None, (f"Campo '{campo}' obrigatório.", 422)

    resultado = {}

    for campo in ("nome", "especie", "raca"):
        if campo not in dados:
            continue

        valor = dados[campo]

        if campo == "raca" and valor is None:
            resultado[campo] = None
            continue

        if not isinstance(valor, str):
            return None, (f"Campo '{campo}' inválido.", 422)

        valor = valor.strip()

        if not valor and campo != "raca":
            return None, (f"Campo '{campo}' obrigatório.", 422)

        limites = {"nome": 100, "especie": 50, "raca": 80}

        if len(valor) > limites[campo]:
            return None, (
                f"Campo '{campo}' excede o comprimento máximo.",
                422
            )

        resultado[campo] = valor or None

    if "data_nascimento" in dados:
        valor = dados["data_nascimento"]

        if valor is None:
            resultado["data_nascimento"] = None
        else:
            if not isinstance(valor, str):
                return None, ("Data de nascimento inválida.", 422)

            try:
                nascimento = date.fromisoformat(valor)
            except ValueError:
                return None, (
                    "Utilize AAAA-MM-DD na data de nascimento.",
                    422
                )

            if nascimento > date.today():
                return None, (
                    "A data de nascimento não pode ser futura.",
                    422
                )

            resultado["data_nascimento"] = nascimento

    if "peso" in dados:
        valor = dados["peso"]

        if valor is None:
            resultado["peso"] = None
        else:
            if isinstance(valor, bool):
                return None, ("Peso inválido.", 422)

            try:
                peso = float(valor)
            except (TypeError, ValueError, OverflowError):
                return None, ("Peso inválido.", 422)

            if not isfinite(peso) or peso <= 0:
                return None, (
                    "O peso deve ser superior a zero.",
                    422
                )

            resultado["peso"] = peso

    if "cliente_id" in dados:
        identificador = dados["cliente_id"]

        if identificador is None:
            resultado["cliente_id"] = None
        else:
            if (
                not isinstance(identificador, int)
                or isinstance(identificador, bool)
                or identificador <= 0
            ):
                return None, ("ID do cliente inválido.", 422)

            cliente = db.session.get(Cliente, identificador)

            if cliente is None:
                return None, ("O cliente indicado não existe.", 422)

            resultado["cliente_id"] = identificador

    return resultado, None


@animais_api.route("", methods=["GET"])
def listar_animais():
    """Devolve os animais ativos em formato JSON."""
    animais = (
        db.session.query(Animal)
        .filter_by(ativo=True)
        .order_by(Animal.id)
        .all()
    )

    return jsonify([animal.to_dict() for animal in animais]), 200


@animais_api.route("/<int:id>", methods=["GET"])
def obter_animal(id):
    """Obtém um animal ativo pelo seu identificador."""
    animal = db.get_or_404(Animal, id)

    if not animal.ativo:
        return jsonify({"erro": "Animal não encontrado."}), 404

    return jsonify(animal.to_dict()), 200


@animais_api.route("", methods=["POST"])
def criar_animal():
    """Valida e regista um novo animal."""
    dados = request.get_json(silent=True)

    atributos, erro = validar_dados(dados, criacao=True)

    if erro:
        mensagem, estado = erro
        return jsonify({"erro": mensagem}), estado

    animal = Animal(**atributos, ativo=True)

    try:
        db.session.add(animal)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "erro": "Não foi possível registar o animal."
        }), 422

    return jsonify(animal.to_dict()), 201


@animais_api.route("/<int:id>", methods=["PUT"])
def atualizar_animal(id):
    """Atualiza os campos permitidos de um animal ativo."""
    animal = db.get_or_404(Animal, id)

    if not animal.ativo:
        return jsonify({"erro": "Animal não encontrado."}), 404

    dados = request.get_json(silent=True)
    atributos, erro = validar_dados(dados)

    if erro:
        mensagem, estado = erro
        return jsonify({"erro": mensagem}), estado

    for campo, valor in atributos.items():
        setattr(animal, campo, valor)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "erro": "Não foi possível atualizar o animal."
        }), 422

    return jsonify(animal.to_dict()), 200


@animais_api.route("/<int:id>", methods=["DELETE"])
def apagar_animal(id):
    """Arquiva um animal sem eliminar o histórico clínico."""
    animal = db.get_or_404(Animal, id)

    if not animal.ativo:
        return jsonify({"erro": "Animal não encontrado."}), 404

    animal.ativo = False
    db.session.commit()

    return "", 204
