# Автоматическая сверка номер по серийнику из паспорта и названию файла поверки

import os
import re
import shutil
import fitz  # PyMuPDF
from PyPDF2 import PdfMerger
from pdf2image import convert_from_path
import pytesseract
from tqdm import tqdm

# Константы
PASSPORTS_DIR = 'output_soft\\Паспорта без Поверки'
VERIFICATIONS_DIR = 'verification_renamed'
OUTPUT_DIR = 'output_filename'
NO_VERIFICATION_DIR = f'{OUTPUT_DIR}\\Паспорта без Поверки'
NO_PASSPORT_DIR = f'{OUTPUT_DIR}\\Поверка без паспортов'
LOG_FILE = f'{OUTPUT_DIR}\\unmatched_serials.txt'
MATCHED_LOG_FILE = f'{OUTPUT_DIR}\\matched_serials.txt'
POPPLER_PATH = r"C:\\Tools\\poppler-24.08.0\\Library\\bin"
TESSERACT_CMD = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

# Регулярные выражения (только цифры)
passport_serial_pattern = re.compile(r'1\.7\s*Заводской номер:\s*[CcСс]?(\d{10,13})')
verification_serial_pattern = re.compile(r'[CcСс]?(\d{10,13})')

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(NO_VERIFICATION_DIR, exist_ok=True)
os.makedirs(NO_PASSPORT_DIR, exist_ok=True)


def extract_passport_serial(pdf_path):
    doc = fitz.open(pdf_path)
    text = doc[0].get_text()
    doc.close()
    match = passport_serial_pattern.search(text)
    return match.group(1) if match else None

def extract_verification_serial(pdf_path):
    # pages = convert_from_path(pdf_path, dpi=300, poppler_path=POPPLER_PATH)
    # for page in pages:
    #     text = pytesseract.image_to_string(page, lang="rus")
    #     match = verification_serial_pattern.search(text)
    #     if match:
    #         return match.group(1)
    # return None
    return os.path.splitext(os.path.basename(pdf_path))[0]

def build_verification_index():
    index = {}
    files = os.listdir(VERIFICATIONS_DIR)
    for filename in tqdm(files, desc="Индексация поверок"):
        path = os.path.join(VERIFICATIONS_DIR, filename)
        serial = extract_verification_serial(path)
        if serial:
            index[serial] = path
    return index

def process_passports(verification_index):
    unmatched = []
    matched = []
    matched_count = 0
    passport_files = os.listdir(PASSPORTS_DIR)
    found_passport_serials = set()

    for filename in tqdm(passport_files, desc="Обработка паспортов"):
        passport_path = os.path.join(PASSPORTS_DIR, filename)
        serial = extract_passport_serial(passport_path)

        if not serial:
            unmatched.append(f"UNKNOWN_SERIAL in passport: {filename}")
            continue

        found_passport_serials.add(serial)

        if serial not in verification_index:
            unmatched.append(f"{serial} — missing verification")
            shutil.copy(passport_path, os.path.join(NO_VERIFICATION_DIR, filename))
            continue

        verification_path = verification_index[serial]
        output_path = os.path.join(OUTPUT_DIR, filename)

        merger = PdfMerger()
        merger.append(passport_path)
        merger.append(verification_path)
        merger.write(output_path)
        merger.close()

        matched.append(f"{filename} <--> {serial}")
        matched_count += 1

    # Обратная проверка: есть поверки без паспортов
    for serial, verification_path in tqdm(verification_index.items(), desc="Проверка пропущенных поверок"):
        if serial not in found_passport_serials:
            unmatched.append(f"{serial} — missing passport")
            new_filename = f"{serial}.pdf"
            shutil.copy(verification_path, os.path.join(NO_PASSPORT_DIR, new_filename))


    return unmatched, matched, matched_count

# Основной скрипт
if __name__ == "__main__":
    print("Извлечение серийных номеров из поверок...")
    verification_data = build_verification_index()

    print("Сопоставление и объединение...")
    unmatched_list, matched_list, matched_total = process_passports(verification_data)

    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        for line in unmatched_list:
            f.write(line + '\n')

    with open(MATCHED_LOG_FILE, 'w', encoding='utf-8') as f:
        for line in matched_list:
            f.write(line + '\n')

    print(f"\nГотово. Успешно объединено: {matched_total}")
    print(f"Несовпадения записаны в файл: {LOG_FILE}")
    print(f"Совпадения записаны в файл: {MATCHED_LOG_FILE}")