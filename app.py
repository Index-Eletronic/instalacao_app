from instalacao_app.db import init_db
from instalacao_app.ui.main_window import run

def main():
    init_db()
    run()

if __name__ == "__main__":
    main()