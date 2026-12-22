
import os
from io import BytesIO

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL_NAME = "whisper-large-v3-turbo"
MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB


def transcribe_audio(
    audio_data: bytes,
    filename: str,
) -> str:
    """
    Transcrit un fichier audio avec Groq Whisper.
    Retourne le texte reconnu dans la langue prononcée.
    """

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError(
            "La variable GROQ_API_KEY est absente du fichier .env."
        )

    if not audio_data:
        raise ValueError("Le fichier audio est vide.")

    if len(audio_data) > MAX_FILE_SIZE:
        raise ValueError(
            "Le fichier audio dépasse 25 MB. "
            "Veuillez utiliser un fichier plus court ou compressé."
        )

    client = Groq(
        api_key=api_key,
        timeout=120.0,
        max_retries=2,
    )

    audio_file = (
        filename,
        BytesIO(audio_data),
    )

    try:
        result = client.audio.transcriptions.create(
            file=audio_file,
            model=MODEL_NAME,
            response_format="json",
            temperature=0.0,
            # Pas de language imposé :
            # Whisper détecte automatiquement la langue.
            # Cela permet de conserver le mélange derja/français.
        )

        transcription = result.text.strip()

        if not transcription:
            raise ValueError(
                "Aucune parole n'a été détectée dans l'audio."
            )

        return transcription

    except Exception as e:
        raise RuntimeError(
            f"Erreur pendant la transcription audio : {str(e)}"
        ) from e
