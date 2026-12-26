"""Original, shared outline SVG icons."""
from PySide6.QtGui import QIcon,QPixmap
from PySide6.QtCore import QByteArray
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPainter

PATHS={
 'home':'M3 11 12 3l9 8M5 10v11h5v-7h4v7h5V10',
 'mic':'M9 4a3 3 0 0 1 6 0v8a3 3 0 0 1-6 0ZM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8',
 'control':'M7 8h10a5 5 0 0 1 5 5l-1 6-5-3H8l-5 3-1-6a5 5 0 0 1 5-5ZM7 10v5M5 12h4M16 11h1M18 14h1',
 'launch':'m13 2-8 12h7l-1 8 8-12h-7Z',
 'log':'M5 3h14v18H5ZM8 7h8M8 11h8M8 15h5',
 'settings':'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM9 3h6l1 3 3 1 2 5-2 5-3 1-1 3H9l-1-3-3-1-2-5 2-5 3-1Z'}

def icon(name,color='#555555'):
    data=f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="{PATHS.get(name,PATHS["log"])}" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pixmap=QPixmap(24,24);pixmap.fill(__import__('PySide6.QtCore',fromlist=['Qt']).Qt.transparent)
    painter=QPainter(pixmap);QSvgRenderer(QByteArray(data.encode())).render(painter);painter.end();return QIcon(pixmap)
