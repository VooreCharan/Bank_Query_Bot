from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity, verify_jwt_in_request,
)
from models.user import db, User, ChatSession
from datetime import timedelta
from collections import defaultdict, deque
import re
import secrets
import time
import uuid
from utils.rate_limit import rate_limit, client_ip

auth_bp = Blueprint('auth', __name__)

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
NAME_RE = re.compile(r'^[A-Za-z0-9_.\- ]{3,30}$')
ACCOUNT_TOKEN_DAYS = 30

# Simple in-memory throttle for failed logins: 8 failures per 15 minutes per IP+email
_FAILED = defaultdict(deque)
_MAX_FAILS, _WINDOW = 8, 15 * 60


def _too_many_attempts(key):
    attempts = _FAILED[key]
    now = time.time()
    while attempts and now - attempts[0] > _WINDOW:
        attempts.popleft()
    return len(attempts) >= _MAX_FAILS


def _current_guest():
    """Return the guest user making this request, if the request carries a guest token."""
    try:
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
    except Exception:
        return None
    if not identity:
        return None
    user = User.query.filter_by(public_id=identity).first()
    return user if user and user.is_guest else None


def _token_response(user, status):
    token = create_access_token(identity=user.public_id,
                                expires_delta=timedelta(days=ACCOUNT_TOKEN_DAYS))
    return jsonify({'access_token': token, 'user': user.to_dict()}), status


@auth_bp.route('/register', methods=['POST'])
@rate_limit('register', [(10, 3600)], by='ip')
def register():
    """Create an account. A guest's chats are kept: the guest is upgraded in place."""
    data = request.get_json(silent=True) or {}
    name = (data.get('username') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not NAME_RE.match(name):
        return jsonify({'error': 'Name must be 3-30 letters, numbers, spaces, dots, dashes or underscores.'}), 400
    if not EMAIL_RE.match(email) or email.endswith('@guest.local') or len(email) > 120:
        return jsonify({'error': 'Please enter a valid email address.'}), 400
    if len(password) < 8 or len(password) > 128:
        return jsonify({'error': 'Password must be at least 8 characters.'}), 400
    if not (re.search(r'[A-Za-z]', password) and re.search(r'\d', password)):
        return jsonify({'error': 'Password must contain at least one letter and one number.'}), 400

    if User.query.filter(db.func.lower(User.email) == email).first():
        return jsonify({'error': 'An account with this email already exists. Please sign in.'}), 409
    if User.query.filter(db.func.lower(User.username) == name.lower()).first():
        return jsonify({'error': 'That name is taken. Please choose another.'}), 409

    try:
        user = _current_guest()
        status = 200
        if user is None:
            user = User()
            db.session.add(user)
            status = 201
        user.username = name
        user.email = email
        user.set_password(password)
        db.session.commit()
        return _token_response(user, status)
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Could not create the account. Please try again.'}), 500


@auth_bp.route('/login', methods=['POST'])
@rate_limit('login', [(30, 900)], by='ip')
def login():
    """Sign in. Chats started as a guest on this device move to the account."""
    data = request.get_json(silent=True) or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    key = f"{client_ip()}|{email}"

    if _too_many_attempts(key):
        return jsonify({'error': 'Too many attempts. Please wait a few minutes and try again.'}), 429

    user = User.query.filter(db.func.lower(User.email) == email).first() if email else None
    if not user or user.is_guest or not user.check_password(password):
        _FAILED[key].append(time.time())
        return jsonify({'error': 'Invalid email or password.'}), 401
    _FAILED.pop(key, None)

    try:
        guest = _current_guest()
        if guest and guest.public_id != user.public_id:
            ChatSession.query.filter_by(user_id=guest.public_id)\
                .update({'user_id': user.public_id})
            db.session.commit()
    except Exception:
        db.session.rollback()

    return _token_response(user, 200)

@auth_bp.route('/guest', methods=['POST'])
@rate_limit('guest', [(30, 3600), (200, 86400)], by='ip')
def guest():
    """Create an anonymous guest user and return a JWT (no login required)."""
    try:
        guest_id = uuid.uuid4().hex
        user = User(username=f"guest-{guest_id[:12]}", email=f"{guest_id}@guest.local")
        user.set_password(secrets.token_urlsafe(32))

        db.session.add(user)
        db.session.commit()

        access_token = create_access_token(
            identity=user.public_id,
            expires_delta=timedelta(days=365)
        )

        return jsonify({
            'access_token': access_token,
            'user': user.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get user profile"""
    try:
        user_id = get_jwt_identity()
        user = User.query.filter_by(public_id=user_id).first()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        return jsonify({'user': user.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """Update user profile"""
    try:
        user_id = get_jwt_identity()
        user = User.query.filter_by(public_id=user_id).first()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        
        if 'preferred_language' in data:
            user.preferred_language = data['preferred_language']
        
        if 'selected_bank' in data:
            user.selected_bank = data['selected_bank']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
