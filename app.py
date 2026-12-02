from forms import ConsultaForm

app.config["SECRET_KEY"] = "..."

@app.route("/consultas/novo", methods=["GET", "POST"])
def consultas_novo():
    form = ConsultaForm()
    if form.validate_on_submit():
        # Criar o objecto e guardar na BD
        novo = Consulta(
            nome_animal=form.nome_animal.data,
            tutor=form.tutor.data,
            data_hora=form.data_hora.data,
            motivo=form.motivo.data
        )
        db.session.add(novo)
        db.session.commit()
        flash("Consulta Agendada com Sucesso!")
        return redirect(url_for("index"))
    return render_template("consultas/novo.html", form=form)