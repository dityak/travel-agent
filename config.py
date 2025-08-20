from dataclasses import dataclass

@dataclass
class Settings:
    DEMO_MODE: bool = True
    DEFAULT_EXPORT_DIR: str = "exports"
    DEFAULT_EXPORT_FORMAT: str = "PDF"  # PDF | CSV | EXCEL
    CURRENCY: str = "INR"

    
    LLM_ENABLED = True
    LLM_PROVIDER = "ollama"
    LLM_MODEL = "gpt-oss-20b"   # must match 'ollama list' tag on Ubuntu
    LLM_MAX_TOKENS = 700
    LLM_TEMPERATURE = 0.0
 # deterministic extraction

settings = Settings()
