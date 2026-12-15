import os, sys
from lookup import get_user, normalize, BASE_DIR
from tts import make_greeting

OUT_DIR = os.path.join(BASE_DIR, "greetings")
os.makedirs(OUT_DIR, exist_ok=True)

def greet(caller_id):
    user = get_user(caller_id)
    if user:
        path = os.path.join(OUT_DIR, normalize(user["phone"]) + ".wav")
        text_name = user["name"]
    else:
        path = os.path.join(OUT_DIR, "unknown.wav")
        text_name = "and welcome to customer care"

    if not os.path.exists(path):
        make_greeting(text_name, path)
    return path

if __name__ == "__main__":
    print(greet(sys.argv[1]))