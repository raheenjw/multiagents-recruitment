import os
import io
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class VoiceEngine:
    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    async def transcribe_audio(self, audio_content: bytes, filename: str = "audio.wav") -> str:
        """
        Transcribe audio using OpenAI Whisper.
        """
        try:
            # Prepare the file-like object for Whisper
            audio_file = io.BytesIO(audio_content)
            audio_file.name = filename
            
            transcript = self.client.audio.transcriptions.create(
                model="whisper-1", 
                file=audio_file
            )
            return transcript.text
        except Exception as e:
            print(f"Error in transcription: {str(e)}")
            return f"Error: {str(e)}"

    async def text_to_speech(self, text: str) -> bytes:
        """
        Synthesize speech using OpenAI TTS.
        """
        try:
            response = self.client.audio.speech.create(
                model="tts-1",
                voice="alloy",  # Options: alloy, echo, fable, onyx, nova, shimmer
                input=text
            )
            
            # Return as bytes
            return response.content
        except Exception as e:
            print(f"Error in speech synthesis: {str(e)}")
            return b""

# Singleton instance
voice_engine = VoiceEngine()
