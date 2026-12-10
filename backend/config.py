import os
from urllib.parse import quote, unquote
from dotenv import load_dotenv

load_dotenv()


def normalize_database_url(url):
    """Make a pasted Postgres URL safe to use.

    - 'postgres://' (Heroku/Supabase style) becomes 'postgresql://' for SQLAlchemy.
    - A password containing '@', '#', '/', ':' etc. is percent-encoded, so
      'postgresql://user:p@ss#1@host:5432/db' works as pasted. The host is
      taken after the LAST '@', the password is everything after the first ':'.
    """
    url = (url or '').strip().strip('"').strip("'")
    if not url:
        return 'sqlite:///banking_chatbot.db'
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    if not url.startswith('postgresql') or '://' not in url:
        return url
    scheme, rest = url.split('://', 1)
    if '@' not in rest:
        return url
    credentials, host_part = rest.rsplit('@', 1)
    user, sep, password = credentials.partition(':')
    if not sep:
        return url
    # unquote first so an already-encoded password isn't encoded twice
    safe_password = quote(unquote(password), safe='')
    return f"{scheme}://{user}:{safe_password}@{host_part}"

class Config:
    # Flask
    SECRET_KEY = os.getenv('SECRET_KEY', 'your-secret-key-change-in-production')
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.getenv('DATABASE_URL'))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # uploads: 5 MB file + form overhead
    # Hosted Postgres drops idle connections: check each one before use
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True, 'pool_recycle': 280}
    
    # JWT
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'jwt-secret-key-change-in-production')
    JWT_ACCESS_TOKEN_EXPIRES = 86400  # 24 hours
    
    # Supabase
    SUPABASE_URL = os.getenv('SUPABASE_URL')
    SUPABASE_KEY = os.getenv('SUPABASE_KEY')
    
    # Google Gemini
    
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    
    # APIs
    SERPER_API_KEY = os.getenv('SERPER_API_KEY')
    JINA_API_KEY = os.getenv('JINA_API_KEY')
    # Mappls (MapmyIndia) places search: optional, better bank/ATM coverage in India
    MAPPLS_API_KEY = os.getenv('MAPPLS_API_KEY')
    
    # Vector DB
    EMBEDDING_DIMENSION = 768
    COLLECTION_NAME = "banking_chatbot_memory"
