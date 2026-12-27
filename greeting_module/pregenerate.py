import csv, os
from greet import greet
from lookup import BASE_DIR

with open(os.path.join(BASE_DIR, "users.csv"), newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        print("made:", greet(row["phone"]))

print("made:", greet("0000000000"))