"""Remet le scénario de démonstration à zéro : python -m app.reset_demo"""
import shutil

from app.settings import base_dir, preparer_workspace, workspace_dir


def main() -> None:
    preparer_workspace()
    data = workspace_dir() / "data"
    for fichier in (data / "resultats.xlsx", data / "archives" / "notes_M2GL.xlsx"):
        fichier.unlink(missing_ok=True)
    shutil.copy2(base_dir() / "notes_M2GL.xlsx", data / "notes_M2GL.xlsx")
    print(f"Scénario réinitialisé dans {data}")


if __name__ == "__main__":
    main()
