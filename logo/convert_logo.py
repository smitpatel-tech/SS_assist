import sys
from PyQt5.QtWidgets import QApplication
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtGui import QImage, QPainter
from PIL import Image

def main():
    app = QApplication(sys.argv)
    
    # Render SVG to PNG
    renderer = QSvgRenderer("screenshot_organizer_logo.svg")
    image = QImage(1024, 1024, QImage.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    image.save("logo.png")
    
    # Convert PNG to ICO using Pillow
    img = Image.open("logo.png")
    img.save("logo.ico", format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32)])
    print("Conversion successful: logo.png and logo.ico created.")

if __name__ == "__main__":
    main()
