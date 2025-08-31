import os
from rapidfuzz import fuzz
from tqdm import tqdm

TARGET = "4000041154242"
VERIFICATIONS_DIR = "output2904\\Поверка без паспортов"
OUTPUT_FILE = "top_matches.txt"

def extract_serial_from_filename(filename):
    return os.path.splitext(filename)[0]

def main():
    scores = []
    files = os.listdir(VERIFICATIONS_DIR)

    for filename in tqdm(files, desc="Сравнение с целевым номером"):
        serial = extract_serial_from_filename(filename)
        score = fuzz.partial_ratio(TARGET, serial)
        scores.append((score, filename, serial))

    scores.sort(reverse=True)
    top_n = max(1, len(scores) // 10)
    top_matches = scores[:top_n]

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for score, filename, serial in top_matches:
            f.write(f"{filename} — {serial} — {score}%\n")

    print(f"Сохранено {len(top_matches)} совпадений в {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
