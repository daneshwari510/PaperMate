from dotenv import load_dotenv
load_dotenv()
import os
import httpx
import asyncio

async def test():
    api_key = os.getenv("ELEVEN_LABS_API_KEY")
    print(f"API Key present: {bool(api_key)}")
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json"
    }
    data = {
        "text": "Hello world",
        "model_id": "eleven_turbo_v2_5",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }
    async with httpx.AsyncClient() as client:
        print("Sending request...")
        res = await client.post(
            "https://api.elevenlabs.io/v1/text-to-speech/EXAVITQu4vr4xnSDxMaL",
            headers=headers,
            json=data,
            timeout=30.0
        )
        print(res.status_code)
        print(res.text[:200])

asyncio.run(test())
