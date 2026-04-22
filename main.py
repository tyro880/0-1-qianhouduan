import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont

from modules.main_panel import MainPanel
from modules.tray_icon import SystemTray
from modules.database import Database


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    
    font = QFont("Microsoft YaHei", 9)
    app.setFont(font)
    
    db = Database()
    db.init_db()
    
    main_panel = MainPanel(db)
    tray = SystemTray(main_panel, db)
    tray.show()
    
    main_panel.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
