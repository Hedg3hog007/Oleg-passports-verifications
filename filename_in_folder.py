import os

# Путь к папке с файлами
folder_path = 'split_verifications'

# Путь к текстовому файлу, куда будут записаны названия файлов
output_file = 'file_list.txt'

# Получаем список файлов в папке
try:
    files = os.listdir(folder_path)
except FileNotFoundError:
    print(f"Папка '{folder_path}' не найдена.")
    exit(1)

# Открываем текстовый файл для записи
with open(output_file, 'w', encoding='utf-8') as f:
    # Записываем названия файлов, каждый на новой строке
    for file_name in files:
        f.write(file_name + '\n')

print(f"Названия файлов успешно записаны в '{output_file}'.")