
"""Extensões utilizadas pela aplicação web."""

from flask_sqlalchemy import SQLAlchemy

# Instância partilhada pelo modelo e pela aplicação Flask.
db = SQLAlchemy()
