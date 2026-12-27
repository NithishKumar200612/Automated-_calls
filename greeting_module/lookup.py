import csv, os, re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def normalize(number):
    digits = re.sub(r"\D", "", number)
    return digits[-10:]

def get_user(caller_id, path=None):
    path = path or os.path.join(BASE_DIR, "users.csv")
    key = normalize(caller_id)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if normalize(row["phone"]) == key:
                return row
    return None