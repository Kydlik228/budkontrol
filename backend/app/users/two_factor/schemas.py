from pydantic import BaseModel, Field


class TwoFactorSetupOut(BaseModel):
    """Дані для підключення застосунку: QR-код або ключ для ручного введення."""
    secret: str = Field(description="Ключ, який вставляють у Google Authenticator вручну")
    qr: str = Field(description="Той самий ключ як QR-код (SVG). Його показує сайт, у Swagger не потрібен")
