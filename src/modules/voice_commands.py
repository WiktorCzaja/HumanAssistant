import re
import unicodedata
from datetime import datetime


def normalize(text):
    text = text.casefold().replace("ł", "l")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    return " ".join(text.split())


MODULES = {
    "moje leki": "Moje leki",
    "leki": "Moje leki",
    "kalendarz": "Kalendarz",
    "moje zdrowie": "Moje zdrowie",
    "zdrowie": "Moje zdrowie",
    "przypomnienia": "Przypomnienia",
    "moje dokumenty": "Moje dokumenty",
    "dokumenty": "Moje dokumenty",
    "pomoc opiekuna": "Pomoc opiekuna",
    "ustawienia": "Ustawienia",
}


def detect_query(command):
    words = set(command.split())

    if words & {
        "nie", "jutro", "wczoraj", "pojutrze",
        "odstaw", "odstawic", "zmien", "zmienic",
        "zwiekszyc", "zmniejszyc", "dawka",
        "dawke", "dawkowanie", "usun", "dodaj",
        "pominac", "podwoic", "ile", "czy"
    }:
        return None

    question = bool(words & {
        "jakie", "jaki", "kiedy", "ktorej",
        "podaj", "odczytaj", "co"
    })

    today = bool(words & {
        "dzis", "dzisiaj", "dzisiejsze"
    })

    medication = bool(words & {
        "lek", "leki", "lekow", "leku"
    })

    next_medication = bool(words & {
        "nastepny", "nastepne", "nastepnego",
        "kolejny", "kolejne", "kolejnego"
    })

    if medication:
        if next_medication and question:
            return "next"

        if question and (
            today or "przyjac" in words
        ):
            return "today"

    if "przypomnienia" in words and question:
        return "reminders"

    if question and today:
        if words & {
            "kalendarz", "kalendarzu",
            "wydarzenia", "zrobienia"
        }:
            return "calendar"

    return None


def interpret_command(text):
    command = normalize(text)

    if not command:
        return "reply", "Nie usłyszałem polecenia."

    for prefix in ("otworz ", "pokaz ", "uruchom "):
        if command.startswith(prefix):
            command = command[len(prefix):]
            break

    queries = {
        "jakie leki mam dzisiaj": "today",
        "jakie dzisiaj mam leki": "today",
        "jakie mam dzisiaj leki": "today",
        "jakie mam leki dzisiaj": "today",
        "jakie leki dzisiaj": "today",
        "jakie leki mam dzisiaj przyjac": "today",
        "jakie leki mam przyjac dzisiaj": "today",
        "jakie dzisiaj mam przyjac leki": "today",
        "podaj dzisiejsze leki": "today",
        "odczytaj dzisiejsze leki": "today",
        "kiedy mam przyjac nastepny lek": "next",
        "o ktorej mam nastepny lek": "next",
        "kiedy nastepny lek": "next",
        "jakie mam dzisiaj przypomnienia": "reminders",
        "jakie dzisiaj mam przypomnienia": "reminders",
        "co dzisiaj mam w kalendarzu": "calendar",
        "co dzisiaj mam do zrobienia": "calendar",
        "dzisiejsze leki": "today",
        "o ktorej mam przyjac leki": "today",
        "o ktorej mam leki": "today",
        "kiedy mam nastepny lek": "next",
        "nastepny lek": "next",
        "nastepne leki": "next",
        "jakie mam przypomnienia": "reminders",
        "odczytaj przypomnienia": "reminders",
        "co mam dzisiaj w kalendarzu": "calendar",
        "co mam dzisiaj do zrobienia": "calendar",
        "odczytaj kalendarz": "calendar",
    }

    query = queries.get(command)

    if query is None:
        query = detect_query(command)

    if query is not None:
        from modules.voice_information import (
            medication_information,
            reminder_information,
            calendar_information
        )

        try:
            if query == "reminders":
                reply = reminder_information()
            elif query == "calendar":
                reply = calendar_information()
            else:
                reply = medication_information(query)

            return "reply", reply

        except Exception:
            return "reply", (
                "Nie udało się odczytać harmonogramu. "
                "Sprawdź dane w odpowiednim module."
            )

    if set(command.split()) & {'godzina', 'godzine', 'data', 'date'}:
        command = ' '.join(w for w in command.split() if w not in ('teraz', 'obecnie', 'aktualnie', 'prosze'))

    if command in MODULES:
        return "open", MODULES[command]

    if command in (
        "ktora godzina",
        "ktora jest godzina",
        "powiedz mi ktora jest godzina",
        "powiedz mi ktora godzina",
        "jaki mamy czas",
        "powiedz godzine",
        "powiedz mi godzine",
        "aktualna godzina",
        "jaka jest godzina",
        "podaj godzine",
        "godzina",
    ):
        now = datetime.now()
        return "reply", f"Jest godzina {now:%H:%M}."

    if command in (
        "jaka jest data",
        "jaka jest dzisiaj data",
        "ktory dzisiaj jest dzien",
        "powiedz mi jaka jest data",
        "jaka dzisiaj data",
        "dzisiejsza data",
        "jaki mamy dzisiaj dzien",
        "jaki dzisiaj dzien",
        "podaj date",
        "data",
    ):
        now = datetime.now()
        return "reply", f"Dzisiaj jest {now:%d.%m.%Y}."

    if command in ("czesc", "witaj", "dzien dobry"):
        return "reply", "Witaj. W czym mogę Ci pomóc?"

    if command in ("pomoc", "co potrafisz", "polecenia"):
        return "reply", (
            "Mogę otwierać moduły programu "
            "podawać datę i godzinę, odczytywać "
            "harmonogram leków, przypomnienia i kalendarz."
        )

    if command in ("zamknij", "powrot", "do widzenia"):
        return "close", "Do zobaczenia."

    return "reply", (
        "Nie rozpoznaję tego polecenia. "
        "Spróbuj powiedzieć je jeszcze raz."
    )
