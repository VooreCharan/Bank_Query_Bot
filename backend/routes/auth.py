from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models.user import db, User
from datetime import timedelta
import secrets
import uuid

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/guest', methods=['POST'])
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
