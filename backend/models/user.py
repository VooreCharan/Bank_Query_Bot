from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import uuid

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(50), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    preferred_language = db.Column(db.String(10), default='en')
    selected_bank = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @property
    def is_guest(self):
        # Guests are created by /auth/guest with a placeholder @guest.local email
        return (self.email or '').endswith('@guest.local')

    def to_dict(self):
        return {
            'public_id': self.public_id,
            'is_guest': self.is_guest,
            'username': self.username,
            'email': self.email,
            'preferred_language': self.preferred_language,
            'selected_bank': self.selected_bank,
            'created_at': self.created_at.isoformat()
        }

class ChatSession(db.Model):
    __tablename__ = 'chat_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(50), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(50), db.ForeignKey('users.public_id'), nullable=False)
    bank_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    title = db.Column(db.String(120))  # set when the user renames the chat
    pinned = db.Column(db.Boolean, default=False)
    
    def to_dict(self):
        return {
            'session_id': self.session_id,
            'title': self.title,
            'pinned': bool(self.pinned),
            'user_id': self.user_id,
            'bank_name': self.bank_name,
            'created_at': self.created_at.isoformat()
        }


class ChatMessage(db.Model):
    """One message in a chat session (user question or bot reply)."""
    __tablename__ = 'chat_messages'

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(50), db.ForeignKey('chat_sessions.session_id'), nullable=False, index=True)
    role = db.Column(db.String(10), nullable=False)  # 'user' or 'bot'
    content = db.Column(db.Text, nullable=False)
    sources = db.Column(db.Text)  # JSON-encoded list
    bank_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    feedback = db.Column(db.SmallInteger)  # bot replies: 1 helpful, -1 not helpful

    def to_dict(self):
        import json
        try:
            sources = json.loads(self.sources) if self.sources else []
        except ValueError:
            sources = []
        return {
            'id': self.id,
            'role': self.role,
            'content': self.content,
            'sources': sources,
            'bank_name': self.bank_name,
            'feedback': self.feedback,
            'created_at': self.created_at.isoformat() + 'Z',
        }


class ChatDocument(db.Model):
    """A PDF/text file a user uploaded to ask questions about. Only its text is kept."""
    __tablename__ = 'chat_documents'

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(50), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(50), db.ForeignKey('users.public_id'), nullable=False, index=True)
    filename = db.Column(db.String(160), nullable=False)
    text = db.Column(db.Text, nullable=False)
    pages = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.public_id,
            'filename': self.filename,
            'pages': self.pages,
            'characters': len(self.text or ''),
            'created_at': self.created_at.isoformat() + 'Z',
        }
