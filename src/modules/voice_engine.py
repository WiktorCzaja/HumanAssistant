import json
from pathlib import Path


MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "models"
    / "vosk-model-small-pl-0.22"
)


class VoiceEngine:

    def __init__(self):
        self.model = None
        self.voice = None

    def load_model(self):
        if self.model is None:
            from vosk import Model, SetLogLevel

            if not MODEL_PATH.is_dir():
                raise FileNotFoundError(
                    "Brak polskiego modelu mowy."
                )

            SetLogLevel(-1)
            self.model = Model(str(MODEL_PATH))

    def listen(self, seconds=15, on_ready=None):
        import time
        import numpy as np
        import sounddevice as sd
        from vosk import KaldiRecognizer

        if not 1 <= seconds <= 30:
            raise ValueError("Nieprawidlowy czas nagrania.")

        self.load_model()

        device = sd.query_devices(kind="input")
        import sys
        if sys.platform == 'win32':
            for api in sd.query_hostapis():
                if 'WASAPI' in api['name']:
                    idx = api['default_input_device']
                    if idx >= 0:
                        try:
                            candidate = sd.query_devices(idx)
                            sd.check_input_settings(device=idx, channels=1, dtype='int16', samplerate=candidate['default_samplerate'])
                            device = candidate
                        except sd.PortAudioError:
                            pass
                    break
        rate = int(device["default_samplerate"])

        recognizer = KaldiRecognizer(self.model, rate)

        blocksize = int(rate * 0.1)
        silence_limit = 0.8
        threshold = 0.008

        speech_detected = False
        last_voice = None
        results = []
        partial = ''

        import queue
        audio_queue = queue.Queue(maxsize=256)

        def callback(indata, frames, timing, status):
            try:
                audio_queue.put_nowait((indata.copy(), bool(status.input_overflow)))
            except queue.Full:
                raise sd.CallbackAbort

        with sd.InputStream(
            device=device['index'],
            samplerate=rate,
            blocksize=0,
            channels=1,
            dtype='float32',
            callback=callback
        ) as stream:

            if on_ready is not None:
                on_ready()

            started = time.monotonic()

            while time.monotonic() - started < seconds:

                samples, overflowed = audio_queue.get(timeout=2)
                data = (np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes()

                if overflowed:
                    raise RuntimeError("Przepelnienie bufora audio.")

                rms = float(
                    np.sqrt(np.mean(samples ** 2))
                )

                now = time.monotonic()

                if rms >= threshold:
                    speech_detected = True
                    last_voice = now

                if recognizer.AcceptWaveform(bytes(data)):
                    result = json.loads(
                        recognizer.Result()
                    ).get("text", "")

                    if result:
                        results.append(result)

                partial = json.loads(
                    recognizer.PartialResult()
                ).get('partial', '')

                if (
                    (partial or results)
                    and speech_detected
                    and last_voice is not None
                    and now - last_voice >= silence_limit
                ):
                    break

                if (
                    not (partial or results)
                    and now - started >= 10
                ):
                    break

        final = json.loads(
            recognizer.FinalResult()
        ).get("text", "")

        if final:
            results.append(final)

        return " ".join(results)

    def load_voice(self):
        from piper import PiperVoice

        if self.voice is None:
            model = (
                MODEL_PATH.parent
                / "piper"
                / "pl_PL-gosia-medium.onnx"
            )

            if not model.is_file():
                raise FileNotFoundError(
                    "Brak polskiego modelu Piper."
                )

            self.voice = PiperVoice.load(str(model))

    def prepare(self):
        self.load_model()
        self.load_voice()

    def speak(self, text):
        import numpy as np
        import sounddevice as sd

        text = str(text).strip()

        if not text:
            return

        import re
        from num2words import num2words

        def say_time(m):
            h, minute = map(int, m.groups())

            hours = (
                "zero,pierwsza,druga,trzecia,czwarta,"
                "piąta,szósta,siódma,ósma,dziewiąta,"
                "dziesiąta,jedenasta,dwunasta,trzynasta,"
                "czternasta,piętnasta,szesnasta,"
                "siedemnasta,osiemnasta,dziewiętnasta,"
                "dwudziesta,dwudziesta pierwsza,"
                "dwudziesta druga,dwudziesta trzecia"
            ).split(",")

            if minute == 0:
                return hours[h]

            minutes = {1: 'jedna', 2: 'dwie'}.get(minute, num2words(minute, lang='pl'))
            unit = 'minuta' if minute == 1 else 'minuty' if minute % 10 in (2,3,4) and minute % 100 not in (12,13,14) else 'minut'
            return hours[h] + ' i ' + minutes + ' ' + unit

        def say_date(m):
            from datetime import date
            day, month, year = map(int, m.groups())
            try:
                date(year, month, day)
            except ValueError:
                return m.group(0)
            months = 'stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia'.split()
            days = 'pierwszy drugi trzeci czwarty piąty szósty siódmy ósmy dziewiąty dziesiąty jedenasty dwunasty trzynasty czternasty piętnasty szesnasty siedemnasty osiemnasty dziewiętnasty dwudziesty'.split()
            d = days[day-1] if day <= 20 else 'dwudziesty ' + days[day-21] if day < 30 else 'trzydziesty' if day == 30 else 'trzydziesty pierwszy'
            units = 'pierwszego drugiego trzeciego czwartego piątego szóstego siódmego ósmego dziewiątego'.split()
            teens = 'dziesiątego jedenastego dwunastego trzynastego czternastego piętnastego szesnastego siedemnastego osiemnastego dziewiętnastego'.split()
            tens = 'dwudziestego trzydziestego czterdziestego pięćdziesiątego sześćdziesiątego siedemdziesiątego osiemdziesiątego dziewięćdziesiątego'.split()
            y = year % 100
            if year == 2000:
                year_text = 'dwutysięcznego roku'
            elif 2001 <= year <= 2099:
                ending = units[y-1] if y < 10 else teens[y-10] if y < 20 else tens[y//10-2] + (' ' + units[y%10-1] if y%10 else '')
                year_text = 'dwa tysiące ' + ending + ' roku'
            else:
                year_text = num2words(year, lang='pl')
            return d + ' ' + months[month-1] + ', ' + year_text

        text = re.sub('\\b([0-9]{2})\\.([0-9]{2})\\.([0-9]{4})\\b', say_date, text)

        text = re.sub(
            r"\b([01]?[0-9]|2[0-3]):([0-5][0-9])\b",
            say_time, text
        )

        self.load_voice()

        from piper import SynthesisConfig
        from modules.accessibility import load_preferences

        prefs = load_preferences()

        volume = prefs["voice_volume"] / 100
        speed = prefs["voice_speed"] / 100

        if volume == 0:
            return

        config = SynthesisConfig(
            volume=volume,
            length_scale=1.0 / speed
        )

        chunks = iter(
            self.voice.synthesize(text, syn_config=config)
        )
        first = next(chunks, None)

        if first is None:
            return

        rate = first.sample_rate

        def write_chunk(stream, chunk):
            if chunk.sample_rate != rate:
                raise RuntimeError(
                    "Niezgodna czestotliwosc audio."
                )

            audio = np.asarray(
                chunk.audio_float_array,
                dtype=np.float32
            ).reshape(-1, 1)

            stream.write(audio)

        with sd.OutputStream(
            samplerate=rate,
            channels=1,
            dtype="float32",
            latency="high"
        ) as stream:

            write_chunk(stream, first)

            for chunk in chunks:
                write_chunk(stream, chunk)

    def close(self):
        self.model = None
        self.voice = None
