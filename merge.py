# Объединение двух файлов

import os
from PyPDF2 import PdfMerger
FILE_ONE = r"E:\Oleg\Program\output_soft\Паспорта без Поверки\PDF Паспорта\11-TZT-11501-C.pdf"
FILE_TWO = r"E:\Oleg\Program\data_validation\Странные Поверки\5433-5389+5726_page_42.pdf"


new_filename = '11-TZT-11501-C.pdf'
output_path = os.path.join(r'E:\\Oleg\\Program', new_filename)
merger = PdfMerger()
merger.append(FILE_ONE)
merger.append(FILE_TWO)
merger.write(output_path)
merger.close()