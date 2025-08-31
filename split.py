# Функция разбиения пдф-файла по 1 странице

import os
from PyPDF2 import PdfReader, PdfWriter

# Константы для путей к директориям
VERIFICATIONS_DIR = 'verifications'
SPLIT_VERIFICATIONS_DIR = 'split_verifications'

# Создание выходной директории, если её нет
os.makedirs(SPLIT_VERIFICATIONS_DIR, exist_ok=True)

def split_verification_certificates():
    # Проходим по всем файлам в директории свидетельств
    for filename in os.listdir(VERIFICATIONS_DIR):
        verification_path = os.path.join(VERIFICATIONS_DIR, filename)
        
        # Открываем PDF-файл
        with open(verification_path, "rb") as file:
            reader = PdfReader(file)
            
            # Разделяем каждую страницу на отдельный файл
            for i, page in enumerate(reader.pages):
                # Повернуть страницу на 270 градусов по часовой стрелке
                # page.rotate(270)
                output_filename = f"{os.path.splitext(filename)[0]}_page_{i + 1}.pdf"
                output_path = os.path.join(SPLIT_VERIFICATIONS_DIR, output_filename)
                
                # Создаём новый PDF-файл с одной страницей
                writer = PdfWriter()
                writer.add_page(page)
                
                # Сохраняем файл
                with open(output_path, "wb") as output_file:
                    writer.write(output_file)
                
                print(f"Создан файл: {output_filename}")

# Основная функция
def main():
    print("Шаг 2: Разделение свидетельств о поверке...")
    split_verification_certificates()

if __name__ == "__main__":
    main()