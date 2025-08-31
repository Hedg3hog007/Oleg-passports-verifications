# Полуавтоматическая сверка номеров с ручной проверкой для ненайденных пар

import os
import re
import shutil
import fitz  # PyMuPDF
import subprocess
from PyPDF2 import PdfMerger
from pdf2image import convert_from_path
import pytesseract
from tqdm import tqdm
import concurrent.futures

# Константы
PASSPORTS_DIR = 'passports'
VERIFICATIONS_DIR = 'split_verifications'
OUTPUT_DIR = 'output_soft'

# Define missing directories
SOFT_MATCH_DIR = os.path.join(OUTPUT_DIR, "Мягкая проверка")
NO_VERIFICATION_DIR = os.path.join(OUTPUT_DIR, "Паспорта без Поверки")
NO_PASSPORT_DIR = os.path.join(OUTPUT_DIR, "Поверка без паспортов")

POPPLER_PATH = r"C:\\Tools\\poppler-24.08.0\\Library\\bin"
TESSERACT_CMD = r"C:\\Program Files\Tesseract-OCR\tesseract.exe"
pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

passport_serial_pattern = re.compile(r'1\.7\s*Заводской номер:\s*[CcСс]?(\d{11,13})')
verification_serial_pattern = re.compile(r'[CcСс]?(\d{11,13})')

# Create output directories
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(SOFT_MATCH_DIR, exist_ok=True)
os.makedirs(NO_VERIFICATION_DIR, exist_ok=True)
os.makedirs(NO_PASSPORT_DIR, exist_ok=True)

soft_matched = []
unmatched_passports = {}  # серийник -> (путь, имя файла, категория)
unmatched_verifications = {}  # серийник -> (путь, имя файла)

def extract_passport_serial(pdf_path):
    """Извлекает серийный номер из паспорта."""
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
    """Создаёт индекс серийных номеров свидетельств."""
    index = {}
    files = os.listdir(VERIFICATIONS_DIR)
    file_paths = [os.path.join(VERIFICATIONS_DIR, filename) for filename in files]

    with concurrent.futures.ProcessPoolExecutor() as executor:
        results = list(tqdm(executor.map(extract_verification_serial, file_paths), total=len(file_paths), desc="Индексация поверок"))

    for filename, serial in zip(files, results):
        path = os.path.join(VERIFICATIONS_DIR, filename)
        if serial:
            index[serial] = path
            unmatched_verifications[serial] = (path, filename)
    return index

def process_single_passport(args):
    passport_path, filename, category, verification_index = args
    serial = extract_passport_serial(passport_path)
    result = {
        "serial": serial,
        "passport_path": passport_path,
        "filename": filename,
        "category": category,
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
    """Обрабатывает паспорта и создаёт объединённые файлы (асинхронно)."""
    unmatched = []
    matched = []
    matched_count = 0

    passport_tasks = []
    passport_info = []

    # Проходим по всем подпапкам в PASSPORTS_DIR
    for category in os.listdir(PASSPORTS_DIR):
        category_dir = os.path.join(PASSPORTS_DIR, category)
        if not os.path.isdir(category_dir):
            continue

        # Создаём соответствующую подпапку в выходной директории
        output_category_dir = os.path.join(OUTPUT_DIR, category)
        os.makedirs(output_category_dir, exist_ok=True)

        # Обрабатываем файлы в текущей категории
        for filename in os.listdir(category_dir):
            passport_path = os.path.join(category_dir, filename)
            passport_tasks.append((passport_path, filename, category, verification_index))
            passport_info.append((passport_path, filename, category, output_category_dir))

    results = []
    with concurrent.futures.ProcessPoolExecutor() as executor:
        for res in tqdm(executor.map(process_single_passport, passport_tasks), total=len(passport_tasks), desc="Обработка паспортов"):
            results.append(res)

    for res in results:
        passport_path = res["passport_path"]
        filename = res["filename"]
        category = res["category"]
        serial = res["serial"]
        output_category_dir = os.path.join(OUTPUT_DIR, category)
        if res["error"]:
            unmatched.append(res["error"])
            continue
        if not res["matched"]:
            unmatched_passports[serial] = (passport_path, filename, category)
            no_verification_category_dir = os.path.join(NO_VERIFICATION_DIR, category)
            os.makedirs(no_verification_category_dir, exist_ok=True)
            shutil.copy(passport_path, os.path.join(no_verification_category_dir, filename))
            continue

        verification_path = res["verification_path"]
        output_path = os.path.join(output_category_dir, filename)
        merger = PdfMerger()
        merger.append(passport_path)
        merger.append(verification_path)
        merger.write(output_path)
        merger.close()
        matched.append(f"{filename} <--> {os.path.basename(verification_path)}")
        matched_count += 1
        unmatched_verifications.pop(serial, None)

    # Проверяем оставшиеся свидетельства без паспортов
    for serial, (verification_path, verification_filename) in tqdm(unmatched_verifications.items(), desc="Проверка пропущенных поверок"):
        unmatched.append(f"{serial} — missing passport")
        new_filename = f"{serial}.pdf"
        shutil.copy(verification_path, os.path.join(NO_PASSPORT_DIR, new_filename))

    return unmatched, matched, matched_count

def soft_check():
    """Ручная проверка несовпадающих свидетельств."""
    for verification_serial, (verification_path, verification_filename) in tqdm(unmatched_verifications.items(), desc="Ручная проверка свидетельств"):
        try:
            subprocess.Popen([verification_path], shell=True)
        except Exception as e:
            print(f"Не удалось открыть файл {verification_filename}: {e}")
            continue

        extracted_serial = extract_verification_serial(verification_path) or ""
        print(f"Автораспознанный номер: {extracted_serial}")
        user_input = input(f"Введите номер с экрана для файла {verification_filename}: ").strip()

        if user_input in unmatched_passports:
            passport_path, passport_filename, category = unmatched_passports.pop(user_input)
            output_category_dir = os.path.join(SOFT_MATCH_DIR, category)
            os.makedirs(output_category_dir, exist_ok=True)
            output_path = os.path.join(output_category_dir, passport_filename)

            merger = PdfMerger()
            merger.append(passport_path)
            merger.append(verification_path)
            merger.write(output_path)
            merger.close()

            soft_matched.append(f"{passport_filename} <--> {verification_filename} (Manual match)")

            no_verification_path = os.path.join(NO_VERIFICATION_DIR, category, passport_filename)
            no_passport_path = os.path.join(NO_PASSPORT_DIR, verification_filename)
            if os.path.exists(no_verification_path):
                os.remove(no_verification_path)
            if os.path.exists(no_passport_path):
                os.remove(no_passport_path)

# Основной скрипт
if __name__ == "__main__":
    print("Извлечение серийных номеров из поверок...")
    verification_data = build_verification_index()

    print("Сопоставление и объединение...")
    unmatched_list, matched_list, matched_total = process_passports(verification_data)

    print("Запуск ручной проверки...")
    soft_check()

    with open(os.path.join(OUTPUT_DIR, "unmatched_serials.txt"), 'w', encoding='utf-8') as f:
        for line in unmatched_list:
            f.write(line + '\n')

    with open(os.path.join(OUTPUT_DIR, "matched_serials.txt"), 'w', encoding='utf-8') as f:
        for line in matched_list:
            f.write(line + '\n')

    with open(os.path.join(OUTPUT_DIR, "soft_matched_serials.txt"), 'w', encoding='utf-8') as f:
        for line in soft_matched:
            f.write(line + '\n')

    print(f"\nГотово. Успешно объединено: {matched_total}")
    print(f"Несовпадения записаны в файл: {os.path.join(OUTPUT_DIR, 'unmatched_serials.txt')}")
    print(f"Совпадения записаны в файл: {os.path.join(OUTPUT_DIR, 'matched_serials.txt')}")
    print(f"Ручные совпадения записаны в файл: {os.path.join(OUTPUT_DIR, 'soft_matched_serials.txt')}")