@echo off
echo Building BankStatementConverter...
rem Bundling both tessdata and poppler. This makes the EXE larger but self-contained.
pyinstaller --noconfirm --onefile --windowed --name "BankStatementConverter" --add-data "tessdata;tessdata" --add-data "poppler;poppler" --hidden-import "pandas" --hidden-import "openpyxl" --hidden-import "pytesseract" --hidden-import "pdf2image" --hidden-import "cv2" main.py
echo Build complete. executable is in "dist" folder.
pause
