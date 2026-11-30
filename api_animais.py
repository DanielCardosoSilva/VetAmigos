from flask import Blueprint, jsonify, request
from extensions import db
from models import Animal

animais_api = Blueprint("animais_api", __name__, url_prefix="/api/animais")


@animais_api.route("", methods=["GET"])
def listar_animais():
  animais = Animal.query.all()
  return jsonify([animal.to_dict() for animal in animais]), 200


@animais_api.route("/<int:id>", methods=["GET"])
def obter_animal(id):
  animal = Animal.query.get_or_404(id)
  return jsonify(animal.to_dict()), 200


@animais_api.route("", methods=["POST"])
def criar_animal():
  dados = request.get_json(silent=True)
  if not dados:
    return jsonify({"erro": "JSON inválido ou em falta"}), 400

  campos_obrigatorios = ["nome", "especie", "raca"]
  for campo in campos_obrigatorios:
    valor = dados.get(campo)
    if valor is None or (isinstance(valor, str) and not valor.strip()):
      return jsonify({"erro": f"Campo '{campo}' obrigatório"}), 422

  campos_permitidos = {
      "nome",
      "especie",
      "raca",
      "data_nascimento",
      "dataNascimento",
      "nif_dono",
      "nifDono",
      "peso",
  }
  payload = {k: v for k, v in dados.items() if k in campos_permitidos}

  animal = Animal(**payload)
  db.session.add(animal)
  db.session.commit()
  return jsonify(animal.to_dict()), 201


@animais_api.route("/<int:id>", methods=["PUT"])
def atualizar_animal(id):
  animal = Animal.query.get_or_404(id)
  dados = request.get_json(silent=True)
  if not dados:
    return jsonify({"erro": "JSON inválido ou em falta"}), 400

  campos_atualizaveis = [
      "nome",
      "especie",
      "raca",
      "data_nascimento",
      "dataNascimento",
      "nif_dono",
      "nifDono",
      "peso",
  ]
  for campo in campos_atualizaveis:
    if campo in dados and hasattr(animal, campo):
      setattr(animal, campo, dados[campo])

  db.session.commit()
  return jsonify(animal.to_dict()), 200


@animais_api.route("/<int:id>", methods=["DELETE"])
def apagar_animal(id):
  animal = Animal.query.get_or_404(id)
  db.session.delete(animal)
  db.session.commit()
  return "", 204