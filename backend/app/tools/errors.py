"""Transforme toute exception d'un outil en message lisible par le modèle."""
from __future__ import annotations

import functools
import logging

logger = logging.getLogger(__name__)


def erreurs_lisibles(fonction):
    @functools.wraps(fonction)
    def enveloppe(*args, **kwargs) -> str:
        try:
            return fonction(*args, **kwargs)
        except PermissionError as e:
            return f"Erreur de sécurité : {e}"
        except FileNotFoundError as e:
            return f"Erreur : fichier introuvable ({getattr(e, 'filename', None) or e})"
        except Exception as e:  # jamais d'exception qui arrête l'agent
            logger.exception("Erreur dans l'outil %s", fonction.__name__)
            return f"Erreur : {e}"

    return enveloppe
