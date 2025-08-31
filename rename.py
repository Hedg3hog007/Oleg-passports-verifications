import os
import shutil
from pdf2image import convert_from_path
import pytesseract
import re
from tqdm import tqdm

# Константы
SOURCE_DIR = 'split_verifications'
OUTPUT_DIR = 'verification_renamed'
UNMATCHED_DIR = os.path.join(OUTPUT_DIR, 'unmatched')
LOG_FILE = f'{OUTPUT_DIR}\\matched_serials.txt'
UNMATHED_LOG = f'{OUTPUT_DIR}\\unmatched_serials.txt'
LOSTED_LOG = f'{OUTPUT_DIR}\\losted_serials.txt'
POPPLER_PATH = r"C:\Tools\poppler-24.08.0\Library\bin"
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

# Регулярка: 12 или 13 цифр после буквы С/с (опциональной)
serial_pattern = re.compile(r'[CcСс]?(\d{10,13})')

# Создаём выходные папки
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(UNMATCHED_DIR, exist_ok=True)

losted = []
renamed = []
unmatched = []

def extract_serial_number_from_pdf(pdf_path):
    """Извлекает серийный номер с помощью OCR"""
    pages = convert_from_path(pdf_path, dpi=300, poppler_path=POPPLER_PATH)
    for page in pages:
        text = pytesseract.image_to_string(page, lang='rus')
        match = serial_pattern.search(text)
        if match:
            return match.group(1)
    return None

def rename_verifications():
    files = os.listdir(SOURCE_DIR)
    for filename in files:
        losted.append((filename))

    for filename in tqdm(files, desc="Переименование свидетельств"):
        source_path = os.path.join(SOURCE_DIR, filename)
        serial = extract_serial_number_from_pdf(source_path)

        if serial:
            new_filename = f"{serial}.pdf"
            target_path = os.path.join(OUTPUT_DIR, new_filename)
            renamed.append((filename))
            losted.remove((filename))
        else:
            target_path = os.path.join(UNMATCHED_DIR, filename)
            unmatched.append((filename))
            losted.remove((filename))

        shutil.copy(source_path, target_path)

if __name__ == "__main__":
    rename_verifications()
    print("\nГотово: файлы переименованы и разложены по папкам.")

    for i in range (len(renamed)):
        with open(LOG_FILE, 'a', encoding='utf-8') as log_file:
            log_file.write(f"{renamed[i][0]} -> {renamed[i][1]}\n")

    for i in range (len(unmatched)):
        with open(UNMATHED_LOG, 'a', encoding='utf-8') as log_file:
            log_file.write(f"{unmatched[i]}\n")

    for i in range (len(losted)):
        with open(LOSTED_LOG, 'a', encoding='utf-8') as log_file:
            log_file.write(f"{losted[i]}\n")
