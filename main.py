import os
import re
import shutil
import fitz  # PyMuPDF
from PyPDF2 import PdfMerger
from pdf2image import convert_from_path
import pytesseract
from tqdm import tqdm
import concurrent.futures

# Константы
PASSPORTS_DIR = 'passports'
VERIFICATIONS_DIR = 'split_verifications'
OUTPUT_DIR = 'output'
NO_VERIFICATION_DIR = f'{OUTPUT_DIR}\\Паспорта без Поверки'
NO_PASSPORT_DIR = f'{OUTPUT_DIR}\\Поверка без паспортов'
LOG_FILE = f'{OUTPUT_DIR}\\unmatched_serials.txt'
MATCHED_LOG_FILE = f'{OUTPUT_DIR}\\matched_serials.txt'
POPPLER_PATH = r"C:\\Tools\\poppler-24.08.0\\Library\\bin"
TESSERACT_CMD = r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

# Регулярные выражения (только цифры)
passport_serial_pattern = re.compile(r'1\.7\s*Заводской номер:\s*[CcСс]?(\d{11,13})')
verification_serial_pattern = re.compile(r'[CcСс]?(\d{11,13})')

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(NO_VERIFICATION_DIR, exist_ok=True)
os.makedirs(NO_PASSPORT_DIR, exist_ok=True)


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

def extract_verification_serial(pdf_path):
    if "Проммаштест" in pdf_path:
        index = extract_verification_serial_scan(pdf_path)
    else: 
        index = extract_verification_serial_pdf(pdf_path)
    return index

def build_verification_index():
    index = {}
    files = os.listdir(VERIFICATIONS_DIR)
    file_paths = [os.path.join(VERIFICATIONS_DIR, filename) for filename in files]

    with concurrent.futures.ProcessPoolExecutor() as executor:
        results = list(tqdm(
            executor.map(extract_verification_serial, file_paths),
            total=len(file_paths),
            desc="Индексация поверок"
        ))

    for filename, serial in zip(files, results):
        path = os.path.join(VERIFICATIONS_DIR, filename)
        if serial:
            index[serial] = path
    return index

def process_single_passport(args):
    passport_path, filename, verification_index = args
    serial = extract_passport_serial(passport_path)
    result = {
        "serial": serial,
        "passport_path": passport_path,
        "filename": filename,
        "matched": False,
        "verification_path": None,
        "error": None
    }
    if not serial:
        result["error"] = f"UNKNOWN_SERIAL in passport: {filename}"
        return result

    if serial not in verification_index:
        return result

    verification_path = verification_index[serial]
    result["matched"] = True
    result["verification_path"] = verification_path
    return result

def process_passports(verification_index):
    unmatched = []
    matched = []
    matched_count = 0
    passport_files = os.listdir(PASSPORTS_DIR)
    found_passport_serials = set()

    passport_tasks = [(os.path.join(PASSPORTS_DIR, filename), filename, verification_index) for filename in passport_files]

    results = []
    with concurrent.futures.ProcessPoolExecutor() as executor:
        for res in tqdm(executor.map(process_single_passport, passport_tasks), total=len(passport_tasks), desc="Обработка паспортов"):
            results.append(res)

    for res in results:
        passport_path = res["passport_path"]
        filename = res["filename"]
        serial = res["serial"]
        if res["error"]:
            unmatched.append(res["error"])
            continue

        found_passport_serials.add(serial)

        if not res["matched"]:
            unmatched.append(f"{filename} -> {serial} — missing verification")
            shutil.copy(passport_path, os.path.join(NO_VERIFICATION_DIR, filename))
            continue

        verification_path = res["verification_path"]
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