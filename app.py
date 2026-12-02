from dotenv import load_dotenv
from flask import Flask, render_template
from extensions import db
from models import Animal, Cliente, Consulta
from api_animais import animais_api

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = "chave-secreta-vetamigos-dev"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///vetamigos.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
app.register_blueprint(animais_api)


@app.route("/")
def index():
  total_animais = Animal.query.count()
  return render_template("index.html", total_animais=total_animais)


with app.app_context():
  db.create_all()


if __name__ == "__main__":
  app.run(debug=True)