# Проверка повторяющихся серийных номеров в паспортах

import os
import re
import shutil
import fitz  # PyMuPDF
from PyPDF2 import PdfMerger
from pdf2image import convert_from_path
import pytesseract
from tqdm import tqdm
from collections import Counter
import concurrent.futures

# Константы
PASSPORTS_DIR = 'passports'
VERIFICATIONS_DIR = 'split_verifications'
OUTPUT_DIR = 'data_validation'
BAD_VERIFICATION_DIR = f'{OUTPUT_DIR}\\Странные Поверки'
BAD_PASSPORT_DIR = f'{OUTPUT_DIR}\\Странные Паспорта'
POPPLER_PATH = r"C:\\Tools\\poppler-24.08.0\\Library\\bin"
TESSERACT_CMD = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

# Регулярные выражения (только цифры)
passport_serial_pattern = re.compile(r'1\.7\s*Заводской номер:\s*[CcСс]?(\d{11,13})')
verification_serial_pattern = re.compile(r'[CcСс]?(\d{11,13})')

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(BAD_VERIFICATION_DIR, exist_ok=True)
os.makedirs(BAD_PASSPORT_DIR, exist_ok=True)

def extract_passport_serial(pdf_path):
    doc = fitz.open(pdf_path)
    text = doc[0].get_text()
    doc.close()
    match = passport_serial_pattern.search(text)
    return match.group(1) if match else None

def extract_verification_serial_scan(pdf_path):
    pages = convert_from_path(pdf_path, dpi=300, poppler_path=POPPLER_PATH)
    for page in pages:
        text = pytesseract.image_to_string(page, lang="rus")
        match = verification_serial_pattern.search(text)
        if match:
            return match.group(1)
    return None

def extract_verification_serial_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    text = doc[0].get_text()
    doc.close()
    match = verification_serial_pattern.search(text)
    return match.group(1) if match else None

def build_verification_index():
    index = {}
    files = os.listdir(VERIFICATIONS_DIR)
    file_paths = [os.path.join(VERIFICATIONS_DIR, filename) for filename in files]

    with concurrent.futures.ProcessPoolExecutor() as executor:
        results = list(tqdm(
            executor.map(extract_verification_serial_pdf, file_paths),
            total=len(file_paths),
            desc="Индексация поверок"
        ))

    for filename, serial in zip(files, results):
        path = os.path.join(VERIFICATIONS_DIR, filename)
        if serial:
            index[serial] = path
    return index

def is_valid_serial(serial):
    """Проверяет, что серийный номер состоит только из 11-13 цифр."""
    return serial is not None and serial.isdigit() and 11 <= len(serial) <= 13

def find_duplicate_passport_serials():
    serial_to_files = {}
    for filename in os.listdir(PASSPORTS_DIR):
        if filename.lower().endswith('.pdf'):
            pdf_path = os.path.join(PASSPORTS_DIR, filename)
            serial = extract_passport_serial(pdf_path)
            if serial:
                serial_to_files.setdefault(serial, []).append(filename)
    duplicates = {s: files for s, files in serial_to_files.items() if len(files) > 1}
    if duplicates:
        print("Дубликаты серийных номеров паспортов:")
        with open(os.path.join(OUTPUT_DIR, "duplicate_passport_serials.txt"), "w", encoding="utf-8") as f:
            for serial, files in duplicates.items():
                line = f"Серийный номер: {serial} — файлы: {', '.join(files)}"
                print(line)
                f.write(line + "\n")
        print(f"Результаты записаны в {os.path.join(OUTPUT_DIR, 'duplicate_passport_serials.txt')}")
    else:
        print("Дубликаты серийных номеров не найдены.")

def find_duplicate_verification_serials():
    serial_to_files = {}
    bad_files = set()
    files = [f for f in os.listdir(VERIFICATIONS_DIR) if f.lower().endswith('.pdf')]
    file_paths = [os.path.join(VERIFICATIONS_DIR, filename) for filename in files]

    # Асинхронно извлекаем серийники
    with concurrent.futures.ProcessPoolExecutor() as executor:
        results = list(tqdm(
            executor.map(extract_verification_serial_pdf, file_paths),
            total=len(file_paths),
            desc="Проверка серийников поверок"
        ))

    for filename, serial in zip(files, results):
        if not is_valid_serial(serial):
            bad_files.add(filename)
        else:
            serial_to_files.setdefault(serial, []).append(filename)

    # Дубликаты
    duplicates = {s: flist for s, flist in serial_to_files.items() if len(flist) > 1}
    for flist in duplicates.values():
        bad_files.update(flist)

    # Копируем все плохие свидетельства
    for filename in bad_files:
        src = os.path.join(VERIFICATIONS_DIR, filename)
        dst = os.path.join(BAD_VERIFICATION_DIR, filename)
        shutil.copy(src, dst)

    # Логируем
    if duplicates or bad_files:
        with open(os.path.join(OUTPUT_DIR, "bad_verification_serials.txt"), "w", encoding="utf-8") as f:
            for serial, flist in duplicates.items():
                line = f"Дубликат серийного номера: {serial} — файлы: {', '.join(flist)}"
                print(line)
                f.write(line + "\n")
            for filename in bad_files:
                if filename not in [item for sublist in duplicates.values() for item in sublist]:
                    line = f"Некорректный серийный номер в файле: {filename}"
                    print(line)
                    f.write(line + "\n")
        print(f"Проблемные свидетельства скопированы в {BAD_VERIFICATION_DIR}")
    else:
        print("Дубликаты или некорректные серийные номера свидетельств не найдены.")

def find_bad_passports():
    bad_files = set()
    files = [f for f in os.listdir(PASSPORTS_DIR) if f.lower().endswith('.pdf')]
    serial_to_files = {}

    file_paths = [os.path.join(PASSPORTS_DIR, filename) for filename in files]

    # Асинхронно извлекаем серийники паспортов
    with concurrent.futures.ProcessPoolExecutor() as executor:
        results = list(tqdm(
            executor.map(extract_passport_serial, file_paths),
            total=len(file_paths),
            desc="Проверка серийников паспортов"
        ))

    for filename, serial in zip(files, results):
        if not is_valid_serial(serial):
            bad_files.add(filename)
        else:
            serial_to_files.setdefault(serial, []).append(filename)
    # Дубликаты
    duplicates = {s: flist for s, flist in serial_to_files.items() if len(flist) > 1}
    for flist in duplicates.values():
        bad_files.update(flist)
    # Копируем все плохие паспорта
    for filename in bad_files:
        src = os.path.join(PASSPORTS_DIR, filename)
        dst = os.path.join(BAD_PASSPORT_DIR, filename)
        shutil.copy(src, dst)
    # Логируем
    if duplicates or bad_files:
        with open(os.path.join(OUTPUT_DIR, "bad_passport_serials.txt"), "w", encoding="utf-8") as f:
            for serial, flist in duplicates.items():
                line = f"Дубликат серийного номера: {serial} — файлы: {', '.join(flist)}"
                print(line)
                f.write(line + "\n")
            for filename in bad_files:
                if filename not in [item for sublist in duplicates.values() for item in sublist]:
                    line = f"Некорректный серийный номер в файле: {filename}"
                    print(line)
                    f.write(line + "\n")
        print(f"Проблемные паспорта скопированы в {BAD_PASSPORT_DIR}")
    else:
        print("Дубликаты или некорректные серийные номера паспортов не найдены.")

if __name__ == "__main__":
    find_bad_passports()
    find_duplicate_verification_serials()