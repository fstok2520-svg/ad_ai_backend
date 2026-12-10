import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

# تحميل متغيرات البيئة من ملف .env
load_dotenv()

# مجلد حفظ الصور المولّدة داخل المشروع
GENERATED_IMAGES_DIR = Path("generated_images")
GENERATED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

# قاموس لترجمة اسم الباليت لوصف لوني واضح للنموذج
PALETTE_DESCRIPTIONS = {
    "sky_blue": "soft sky blue, airy light cyan, and clean bright tones",
    "baby_pink": "soft pastel baby pink, gentle blush, and delicate light accents",
    "light_silver": "sleek light silver, metallic mist grey, and crisp minimal highlights",
    "deep_burgundy": "rich deep burgundy, dark wine red, and refined high-contrast tones",
}


def get_gemini_client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing in .env")
    return genai.Client(api_key=api_key)


def generate_image_file(prompt: str, palette_name: str, output_filename: str) -> str:
    """
    يولّد صورة باستخدام Gemini API ويحفظها داخل مجلد generated_images.
    يرجع مسار الصورة المحفوظة كنص.
    """
    client = get_gemini_client()

    palette_hint = PALETTE_DESCRIPTIONS.get(
        palette_name.strip().lower(),
        f"color palette inspired by {palette_name}",
    )

    full_prompt = (
        f"{prompt.strip()}. "
        f"Visual style and color palette: {palette_hint}. "
        f"High quality, clean composition."
    )
    try:
            response = client.models.generate_content(
                model="gemini-2.5-flash-image",
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )

            output_path = GENERATED_IMAGES_DIR / output_filename

            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    image_bytes = part.inline_data.data
                    output_path.write_bytes(image_bytes)
                    return str(output_path)

            raise RuntimeError("لم يتم إرجاع بيانات صورة من النموذج.")
    except Exception as e:
        raise RuntimeError(f"فشل توليد الصورة من خدمة الذكاء الاصطناعي: {e}") from e
        