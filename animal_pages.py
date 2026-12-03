
"""Páginas web para gestão de animais do VetAmigos."""

import re
from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename

from api_animais import validar_dados
from extensions import db
from forms import AnimalFotoForm
from models import Animal, Cliente, Consulta, Utilizador
from web_permissoes import exigir_modulo


animais_paginas = Blueprint("animais_paginas", __name__)

EXTENSOES_PERMITIDAS = {
    "png", "jpg", "jpeg", "gif", "webp"
}

MAX_FOTO_BYTES = 5 * 1024 * 1024
MAX_PEDIDO_BYTES = 6 * 1024 * 1024

FOTO_DEFAULT = "default_animal.png"

PADRAO_FOTO = re.compile(
    r"^[0-9a-f]{32}\.(?:png|jpg|jpeg|gif|webp)$"
)


def pasta_fotografias():
    """Devolve a pasta privada das fotografias dos animais."""

    return (
        Path(current_app.instance_path)
        / "uploads"
        / "animais"
    )


def clientes_disponiveis():
    """Devolve os clientes disponíveis para associação."""

    return (
        db.session.execute(
            db.select(Cliente)
            .order_by(Cliente.nome, Cliente.id)
        )
        .scalars()
        .all()
    )


def dados_formulario():
    """Converte os campos HTML para o formato da API."""

    nascimento = request.form.get(
        "data_nascimento", ""
    ).strip()

    peso = request.form.get(
        "peso", ""
    ).strip()

    cliente_id = request.form.get(
        "cliente_id", ""
    ).strip()

    dados = {
        "nome": request.form.get("nome", "").strip(),
        "especie": request.form.get("especie", "").strip(),
        "raca": request.form.get("raca", "").strip() or None,
        "data_nascimento": nascimento or None,
        "peso": peso or None,
    }

    if (
        not cliente_id.isascii()
        or not cliente_id.isdigit()
    ):
        return None, "Selecione um proprietário válido."

    dados["cliente_id"] = int(cliente_id)

    return dados, None


def validar_formulario(criacao=False):
    """Reutiliza a validação da API REST de animais."""

    dados, erro = dados_formulario()

    if erro:
        return None, erro

    atributos, erro_api = validar_dados(
        dados,
        criacao=criacao,
    )

    if erro_api:
        return None, erro_api[0]

    if atributos.get("cliente_id") is None:
        return None, "O animal deve ter um proprietário."

    return atributos, None


def validar_tipo_imagem(conteudo, extensao):
    """Verifica assinaturas básicas dos formatos permitidos."""

    if extensao == "png":
        return conteudo.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

    if extensao in ("jpg", "jpeg"):
        return (
            conteudo.startswith(b"\xff\xd8\xff")
            and conteudo.endswith(b"\xff\xd9")
        )

    if extensao == "gif":
        return (
            conteudo.startswith(b"GIF87a")
            or conteudo.startswith(b"GIF89a")
        )

    if extensao == "webp":
        return (
            len(conteudo) >= 12
            and conteudo[:4] == b"RIFF"
            and conteudo[8:12] == b"WEBP"
        )

    return False


def guardar_foto(file_field):
    """Guarda uma fotografia com nome seguro e identificador único."""

    ficheiro = file_field.data

    if ficheiro is None or not ficheiro.filename:
        raise ValueError(
            "Não foi selecionada uma fotografia."
        )

    nome_original = secure_filename(
        ficheiro.filename
    )

    if (
        not nome_original
        or "." not in nome_original
    ):
        raise ValueError(
            "O nome da fotografia é inválido."
        )

    extensao = (
        nome_original.rsplit(".", 1)[-1].lower()
    )

    if extensao not in EXTENSOES_PERMITIDAS:
        raise ValueError(
            "Formato não permitido. "
            "Utilize PNG, JPG, JPEG, GIF ou WEBP."
        )

    conteudo = ficheiro.stream.read(
        MAX_FOTO_BYTES + 1
    )

    if not conteudo:
        raise ValueError(
            "A fotografia está vazia."
        )

    if len(conteudo) > MAX_FOTO_BYTES:
        raise ValueError(
            "A fotografia não pode ultrapassar 5 MB."
        )

    if not validar_tipo_imagem(
        conteudo,
        extensao,
    ):
        raise ValueError(
            "O conteúdo do ficheiro não corresponde "
            "ao formato de imagem selecionado."
        )

    pasta = pasta_fotografias()

    pasta.mkdir(
        parents=True,
        exist_ok=True,
    )

    nome_final = (
        f"{uuid4().hex}.{extensao}"
    )

    destino = pasta / nome_final

    with destino.open("xb") as saida:
        saida.write(conteudo)

    return nome_final


def eliminar_foto_se_criada(nome):
    """Remove a fotografia nova se o registo falhar."""

    if (
        not nome
        or not PADRAO_FOTO.fullmatch(nome)
    ):
        return

    try:
        caminho = pasta_fotografias() / nome
        caminho.unlink(missing_ok=True)

    except OSError:
        current_app.logger.exception(
            "Não foi possível remover "
            "a fotografia após uma falha."
        )


def preparar_upload():
    """Valida o FileField do Flask-WTF.

    O token CSRF é validado no app.py pelo
    mecanismo já existente de _csrf_token.
    """

    request.max_content_length = MAX_PEDIDO_BYTES

    form_foto = AnimalFotoForm(
        meta={"csrf": False}
    )

    if not form_foto.validate():

        erros = [
            erro
            for mensagens in form_foto.errors.values()
            for erro in mensagens
        ]

        return None, (
            erros[0]
            if erros
            else "A fotografia enviada é inválida."
        )

    return form_foto, None


@animais_paginas.get("/animais")
@exigir_modulo("animal")
def listar_animais_pagina():
    """Lista animais ativos e arquivados."""

    animais = (
        db.session.execute(
            db.select(Animal)
            .order_by(
                Animal.nome,
                Animal.id,
            )
        )
        .scalars()
        .all()
    )

    return render_template(
        "animais/lista.html",
        animais=animais,
    )


@animais_paginas.get(
    "/animais/fotos/<nome_ficheiro>"
)
@exigir_modulo("animal")
def obter_foto_animal(nome_ficheiro):
    """Serve fotografias a funcionários autorizados."""

    if not PADRAO_FOTO.fullmatch(
        nome_ficheiro
    ):
        abort(404)

    return send_from_directory(
        pasta_fotografias(),
        nome_ficheiro,
        conditional=True,
    )


@animais_paginas.get(
    "/animais/<int:animal_id>"
)
@exigir_modulo("animal")
def detalhe_animal(animal_id):
    """Apresenta a ficha e o histórico clínico paginado."""

    animal = (
        db.session.execute(
            db.select(Animal)
            .options(
                joinedload(Animal.dono)
            )
            .where(
                Animal.id == animal_id
            )
        )
        .scalar_one_or_none()
    )

    if animal is None:
        abort(404)

    # -----------------------------------------
    # PAGINAÇÃO DAS CONSULTAS
    # -----------------------------------------

    pagina = request.args.get(
        "pagina",
        default=1,
        type=int,
    )

    if pagina < 1:
        pagina = 1

    paginacao = db.paginate(
        db.select(Consulta)
        .where(
            Consulta.animal_id == animal.id
        )
        .order_by(
            Consulta.horario.desc(),
            Consulta.id.desc(),
        ),
        page=pagina,
        per_page=5,
        error_out=False,
    )

    consultas = paginacao.items

    # -----------------------------------------
    # NOMES DOS MÉDICOS VETERINÁRIOS
    # -----------------------------------------

    ids_veterinarios = {
        consulta.veterinario_id
        for consulta in consultas
        if consulta.veterinario_id is not None
    }

    veterinarios_consultas = {}

    if ids_veterinarios:

        veterinarios = (
            db.session.execute(
                db.select(Utilizador)
                .where(
                    Utilizador.id.in_(
                        ids_veterinarios
                    )
                )
            )
            .scalars()
            .all()
        )

        veterinarios_consultas = {
            veterinario.id: veterinario.nome
            for veterinario in veterinarios
        }

    # -----------------------------------------
    # SEPARADOR ATIVO
    # -----------------------------------------

    abrir_consultas = (
        request.args.get("aba") == "consultas"
        or "pagina" in request.args
    )

    return render_template(
        "animais/detalhe.html",
        animal=animal,
        consultas=consultas,
        paginacao=paginacao,
        total_consultas=paginacao.total,
        abrir_consultas=abrir_consultas,
        foto_default=FOTO_DEFAULT,
        veterinarios_consultas=veterinarios_consultas,
    )


@animais_paginas.route(
    "/animais/novo",
    methods=["GET", "POST"],
)
@exigir_modulo("animal")
def novo_animal():
    """Regista um animal, opcionalmente com fotografia."""

    clientes = clientes_disponiveis()

    if request.method == "POST":

        form_foto, erro_foto = preparar_upload()

        atributos, erro = validar_formulario(
            criacao=True
        )

        if erro_foto:

            flash(
                erro_foto,
                "warning",
            )

        elif erro:

            flash(
                erro,
                "warning",
            )

        else:

            nome_nova_foto = None

            try:

                if form_foto.foto.data:

                    nome_nova_foto = guardar_foto(
                        form_foto.foto
                    )

                animal = Animal(
                    **atributos,
                    ativo=True,
                )

                if nome_nova_foto:
                    animal.foto = nome_nova_foto

                db.session.add(animal)
                db.session.commit()

            except ValueError as erro_upload:

                db.session.rollback()

                eliminar_foto_se_criada(
                    nome_nova_foto
                )

                flash(
                    str(erro_upload),
                    "warning",
                )

            except (SQLAlchemyError, OSError):

                db.session.rollback()

                eliminar_foto_se_criada(
                    nome_nova_foto
                )

                current_app.logger.exception(
                    "Erro ao registar animal "
                    "com fotografia."
                )

                flash(
                    "Não foi possível registar o animal.",
                    "danger",
                )

            else:

                flash(
                    "Animal guardado com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "animais_paginas.detalhe_animal",
                        animal_id=animal.id,
                    )
                )

    return render_template(
        "animais/formulario.html",
        animal=None,
        clientes=clientes,
        titulo="Novo animal",
    )


@animais_paginas.route(
    "/animais/<int:animal_id>/editar",
    methods=["GET", "POST"],
)
@exigir_modulo("animal")
def editar_animal(animal_id):
    """Atualiza os dados de um animal ativo."""

    animal = db.get_or_404(
        Animal,
        animal_id,
    )

    if not animal.ativo:

        abort(
            403,
            description=(
                "Não é possível editar "
                "um animal arquivado."
            ),
        )

    clientes = clientes_disponiveis()

    if request.method == "POST":

        form_foto, erro_foto = preparar_upload()

        atributos, erro = validar_formulario()

        if erro_foto:

            flash(
                erro_foto,
                "warning",
            )

        elif erro:

            flash(
                erro,
                "warning",
            )

        else:

            nome_nova_foto = None

            try:

                if form_foto.foto.data:

                    nome_nova_foto = guardar_foto(
                        form_foto.foto
                    )

                for campo, valor in atributos.items():
                    setattr(
                        animal,
                        campo,
                        valor,
                    )

                if nome_nova_foto:
                    animal.foto = nome_nova_foto

                db.session.commit()

            except ValueError as erro_upload:

                db.session.rollback()

                eliminar_foto_se_criada(
                    nome_nova_foto
                )

                flash(
                    str(erro_upload),
                    "warning",
                )

            except (SQLAlchemyError, OSError):

                db.session.rollback()

                eliminar_foto_se_criada(
                    nome_nova_foto
                )

                current_app.logger.exception(
                    "Erro ao atualizar animal "
                    "com fotografia."
                )

                flash(
                    "Não foi possível atualizar o animal.",
                    "danger",
                )

            else:

                flash(
                    "Animal guardado com sucesso!",
                    "success",
                )

                return redirect(
                    url_for(
                        "animais_paginas.detalhe_animal",
                        animal_id=animal.id,
                    )
                )

    return render_template(
        "animais/formulario.html",
        animal=animal,
        clientes=clientes,
        titulo="Editar animal",
    )


@animais_paginas.post(
    "/animais/<int:animal_id>/arquivar"
)
@exigir_modulo("animal")
def arquivar_animal(animal_id):
    """Arquiva um animal sem eliminar o histórico clínico."""

    animal = db.get_or_404(
        Animal,
        animal_id,
    )

    if not animal.ativo:

        flash(
            "Este animal já está arquivado.",
            "warning",
        )

        return redirect(
            url_for(
                "animais_paginas.listar_animais_pagina"
            )
        )

    animal.ativo = False

    try:

        db.session.commit()

    except SQLAlchemyError:

        db.session.rollback()

        flash(
            "Não foi possível arquivar o animal.",
            "danger",
        )

    else:

        flash(
            "Animal arquivado com sucesso. "
            "O histórico clínico foi preservado.",
            "success",
        )

    return redirect(
        url_for(
            "animais_paginas.listar_animais_pagina"
        )
    )


@animais_paginas.post(
    "/animais/<int:animal_id>/reativar"
)
@exigir_modulo("animal")
def reativar_animal(animal_id):
    """Reativa um animal arquivado, preservando os seus dados."""

    animal = db.get_or_404(
        Animal,
        animal_id,
    )

    if animal.ativo:

        flash(
            "Este animal já está ativo.",
            "warning",
        )

        return redirect(
            url_for(
                "animais_paginas.listar_animais_pagina"
            )
        )

    animal.ativo = True

    try:

        db.session.commit()

    except SQLAlchemyError:

        db.session.rollback()

        flash(
            "Não foi possível reativar o animal.",
            "danger",
        )

    else:

        flash(
            "Animal reativado com sucesso!",
            "success",
        )

    return redirect(
        url_for(
            "animais_paginas.listar_animais_pagina"
        )
    )
