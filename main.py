"""
app.py
Entry point for EcoWatch AI. Run with:  python app.py
"""
from app import create_app
from extensions import db

app = create_app()


@app.shell_context_processor
def make_shell_context():
    # Lets `flask shell` work with models pre-imported
    from app import models
    return {"db": db, "models": models}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
