"""
User Authentication Module
Handles user registration, login, password hashing, and MFA
"""

import sqlite3
import hashlib
import secrets
import time
import os
from datetime import datetime, timedelta
from typing import Optional, Tuple
import pyotp


class AuthManager:
    """Manages user authentication, registration, and MFA"""

    def __init__(self, db_file: str = None):
        if db_file is None:
            db_file = os.path.join(os.path.dirname(__file__), '..', 'Database', 'finance_data.db')
        self.db_file = db_file
        self._init_tables()

    def _get_connection(self):
        """Get database connection"""
        return sqlite3.connect(self.db_file)

    def _init_tables(self):
        """Initialize user management tables"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    phone TEXT,
                    mfa_enabled INTEGER DEFAULT 0,
                    mfa_secret TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP,
                    is_active INTEGER DEFAULT 1,
                    failed_login_attempts INTEGER DEFAULT 0,
                    locked_until TIMESTAMP
                )
            ''')

            # Sessions table for token management
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    is_valid INTEGER DEFAULT 1,
                    ip_address TEXT,
                    user_agent TEXT,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')

            # MFA backup codes
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS mfa_backup_codes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    code_hash TEXT NOT NULL,
                    is_used INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    used_at TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')

            # Password reset tokens
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS password_reset_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token TEXT UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    is_used INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')

            conn.commit()

    @staticmethod
    def hash_password(password: str, salt: str = None) -> Tuple[str, str]:
        """Hash password with SHA256 and salt"""
        if salt is None:
            salt = secrets.token_hex(32)
        salted = f"{salt}{password}"
        hash_obj = hashlib.sha256(salted.encode())
        return hash_obj.hexdigest(), salt

    @staticmethod
    def verify_password(password: str, stored_hash: str, salt: str) -> bool:
        """Verify password against stored hash"""
        computed_hash, _ = AuthManager.hash_password(password, salt)
        return secrets.compare_digest(computed_hash, stored_hash)

    def register_user(self, username: str, email: str, password: str, phone: str = None) -> dict:
        """Register a new user"""
        # Validate inputs
        if not username or len(username) < 3:
            return {"success": False, "error": "Username must be at least 3 characters"}
        if not email or "@" not in email:
            return {"success": False, "error": "Invalid email address"}
        if not password or len(password) < 8:
            return {"success": False, "error": "Password must be at least 8 characters"}

        # Hash password
        password_hash, salt = self.hash_password(password)
        # Store salt with hash (salt:hash format)
        stored_password = f"{salt}:{password_hash}"

        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO users (username, email, password_hash, phone)
                    VALUES (?, ?, ?, ?)
                ''', (username.lower(), email.lower(), stored_password, phone))
                conn.commit()
                return {
                    "success": True,
                    "user_id": cursor.lastrowid,
                    "message": "User registered successfully"
                }
        except sqlite3.IntegrityError as e:
            if "username" in str(e):
                return {"success": False, "error": "Username already exists"}
            elif "email" in str(e):
                return {"success": False, "error": "Email already registered"}
            return {"success": False, "error": "Registration failed"}

    def login(self, username_or_email: str, password: str) -> dict:
        """Authenticate user and return session token"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Find user by username or email
            cursor.execute('''
                SELECT id, username, email, password_hash, mfa_enabled, is_active,
                       failed_login_attempts, locked_until
                FROM users
                WHERE username = ? OR email = ?
            ''', (username_or_email.lower(), username_or_email.lower()))

            user = cursor.fetchone()
            if not user:
                return {"success": False, "error": "Invalid credentials"}

            user_id, username, email, stored_password, mfa_enabled, is_active, failed_attempts, locked_until = user

            # Check if account is locked
            if locked_until:
                lock_time = datetime.fromisoformat(locked_until)
                if datetime.now() < lock_time:
                    return {"success": False, "error": f"Account locked. Try again after {locked_until}"}
                else:
                    # Unlock account
                    cursor.execute('UPDATE users SET locked_until = NULL, failed_login_attempts = 0 WHERE id = ?', (user_id,))

            if not is_active:
                return {"success": False, "error": "Account is deactivated"}

            # Verify password
            salt, password_hash = stored_password.split(":")
            if not self.verify_password(password, password_hash, salt):
                # Increment failed attempts
                new_attempts = failed_attempts + 1
                if new_attempts >= 5:
                    lock_time = datetime.now() + timedelta(minutes=15)
                    cursor.execute('UPDATE users SET failed_login_attempts = ?, locked_until = ? WHERE id = ?',
                                   (new_attempts, lock_time.isoformat(), user_id))
                else:
                    cursor.execute('UPDATE users SET failed_login_attempts = ? WHERE id = ?', (new_attempts, user_id))
                conn.commit()
                return {"success": False, "error": "Invalid credentials"}

            # Reset failed attempts on successful password
            cursor.execute('UPDATE users SET failed_login_attempts = 0, locked_until = NULL WHERE id = ?', (user_id,))

            # Check if MFA is required
            if mfa_enabled:
                # Generate temporary token for MFA verification
                temp_token = secrets.token_urlsafe(32)
                expires = datetime.now() + timedelta(minutes=5)
                cursor.execute('''
                    INSERT INTO user_sessions (user_id, token, expires_at, is_valid)
                    VALUES (?, ?, ?, 0)
                ''', (user_id, f"mfa_{temp_token}", expires.isoformat()))
                conn.commit()
                return {
                    "success": True,
                    "mfa_required": True,
                    "mfa_token": temp_token,
                    "message": "MFA verification required"
                }

            # Create session
            session_token = secrets.token_urlsafe(64)
            expires = datetime.now() + timedelta(days=7)
            cursor.execute('''
                INSERT INTO user_sessions (user_id, token, expires_at)
                VALUES (?, ?, ?)
            ''', (user_id, session_token, expires.isoformat()))

            # Update last login
            cursor.execute('UPDATE users SET last_login = ? WHERE id = ?', (datetime.now().isoformat(), user_id))
            conn.commit()

            return {
                "success": True,
                "token": session_token,
                "user": {
                    "id": user_id,
                    "username": username,
                    "email": email
                },
                "expires_at": expires.isoformat()
            }

    def verify_mfa(self, mfa_token: str, otp_code: str) -> dict:
        """Verify MFA code and complete login"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Find pending MFA session
            cursor.execute('''
                SELECT s.id, s.user_id, s.expires_at, u.mfa_secret
                FROM user_sessions s
                JOIN users u ON s.user_id = u.id
                WHERE s.token = ? AND s.is_valid = 0
            ''', (f"mfa_{mfa_token}",))

            session = cursor.fetchone()
            if not session:
                return {"success": False, "error": "Invalid or expired MFA session"}

            session_id, user_id, expires_at, mfa_secret = session

            # Check expiration
            if datetime.now() > datetime.fromisoformat(expires_at):
                cursor.execute('DELETE FROM user_sessions WHERE id = ?', (session_id,))
                conn.commit()
                return {"success": False, "error": "MFA session expired"}

            # Verify OTP
            totp = pyotp.TOTP(mfa_secret)
            if not totp.verify(otp_code, valid_window=1):
                # Check backup codes
                code_hash, _ = self.hash_password(otp_code)
                cursor.execute('''
                    SELECT id FROM mfa_backup_codes
                    WHERE user_id = ? AND code_hash = ? AND is_used = 0
                ''', (user_id, code_hash))
                backup = cursor.fetchone()
                if backup:
                    cursor.execute('UPDATE mfa_backup_codes SET is_used = 1, used_at = ? WHERE id = ?',
                                   (datetime.now().isoformat(), backup[0]))
                else:
                    return {"success": False, "error": "Invalid MFA code"}

            # Delete temporary session and create real one
            cursor.execute('DELETE FROM user_sessions WHERE id = ?', (session_id,))

            session_token = secrets.token_urlsafe(64)
            expires = datetime.now() + timedelta(days=7)
            cursor.execute('''
                INSERT INTO user_sessions (user_id, token, expires_at)
                VALUES (?, ?, ?)
            ''', (user_id, session_token, expires.isoformat()))

            # Get user info
            cursor.execute('SELECT username, email FROM users WHERE id = ?', (user_id,))
            username, email = cursor.fetchone()

            cursor.execute('UPDATE users SET last_login = ? WHERE id = ?', (datetime.now().isoformat(), user_id))
            conn.commit()

            return {
                "success": True,
                "token": session_token,
                "user": {
                    "id": user_id,
                    "username": username,
                    "email": email
                },
                "expires_at": expires.isoformat()
            }

    def enable_mfa(self, user_id: int) -> dict:
        """Enable MFA for a user and return setup info"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Get user
            cursor.execute('SELECT username, email, mfa_enabled FROM users WHERE id = ?', (user_id,))
            user = cursor.fetchone()
            if not user:
                return {"success": False, "error": "User not found"}

            username, email, mfa_enabled = user
            if mfa_enabled:
                return {"success": False, "error": "MFA already enabled"}

            # Generate secret
            secret = pyotp.random_base32()

            # Generate backup codes
            backup_codes = []
            for _ in range(10):
                code = secrets.token_hex(4).upper()
                backup_codes.append(code)
                code_hash, salt = self.hash_password(code)
                cursor.execute('''
                    INSERT INTO mfa_backup_codes (user_id, code_hash)
                    VALUES (?, ?)
                ''', (user_id, f"{salt}:{code_hash}"))

            # Store secret (not enabled yet until verified)
            cursor.execute('UPDATE users SET mfa_secret = ? WHERE id = ?', (secret, user_id))
            conn.commit()

            # Generate provisioning URI for authenticator app
            totp = pyotp.TOTP(secret)
            provisioning_uri = totp.provisioning_uri(email, issuer_name="Finance Dashboard")

            return {
                "success": True,
                "secret": secret,
                "provisioning_uri": provisioning_uri,
                "backup_codes": backup_codes,
                "message": "Scan QR code with authenticator app, then verify with a code"
            }

    def confirm_mfa_setup(self, user_id: int, otp_code: str) -> dict:
        """Confirm MFA setup by verifying first code"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute('SELECT mfa_secret, mfa_enabled FROM users WHERE id = ?', (user_id,))
            result = cursor.fetchone()
            if not result:
                return {"success": False, "error": "User not found"}

            mfa_secret, mfa_enabled = result
            if mfa_enabled:
                return {"success": False, "error": "MFA already enabled"}
            if not mfa_secret:
                return {"success": False, "error": "MFA setup not started"}

            # Verify code
            totp = pyotp.TOTP(mfa_secret)
            if not totp.verify(otp_code, valid_window=1):
                return {"success": False, "error": "Invalid code"}

            # Enable MFA
            cursor.execute('UPDATE users SET mfa_enabled = 1, updated_at = ? WHERE id = ?',
                           (datetime.now().isoformat(), user_id))
            conn.commit()

            return {"success": True, "message": "MFA enabled successfully"}

    def disable_mfa(self, user_id: int, password: str) -> dict:
        """Disable MFA for a user"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute('SELECT password_hash FROM users WHERE id = ?', (user_id,))
            result = cursor.fetchone()
            if not result:
                return {"success": False, "error": "User not found"}

            stored_password = result[0]
            salt, password_hash = stored_password.split(":")
            if not self.verify_password(password, password_hash, salt):
                return {"success": False, "error": "Invalid password"}

            cursor.execute('''
                UPDATE users SET mfa_enabled = 0, mfa_secret = NULL, updated_at = ?
                WHERE id = ?
            ''', (datetime.now().isoformat(), user_id))
            cursor.execute('DELETE FROM mfa_backup_codes WHERE user_id = ?', (user_id,))
            conn.commit()

            return {"success": True, "message": "MFA disabled"}

    def validate_session(self, token: str) -> dict:
        """Validate session token and return user info"""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute('''
                SELECT s.user_id, s.expires_at, u.username, u.email, u.is_active
                FROM user_sessions s
                JOIN users u ON s.user_id = u.id
                WHERE s.token = ? AND s.is_valid = 1
            ''', (token,))

            session = cursor.fetchone()
            if not session:
                return {"valid": False, "error": "Invalid session"}

            user_id, expires_at, username, email, is_active = session

            if datetime.now() > datetime.fromisoformat(expires_at):
                cursor.execute('UPDATE user_sessions SET is_valid = 0 WHERE token = ?', (token,))
                conn.commit()
                return {"valid": False, "error": "Session expired"}

            if not is_active:
                return {"valid": False, "error": "Account deactivated"}

            return {
                "valid": True,
                "user": {
                    "id": user_id,
                    "username": username,
                    "email": email
                }
            }

    def logout(self, token: str) -> dict:
        """Invalidate session token"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE user_sessions SET is_valid = 0 WHERE token = ?', (token,))
            conn.commit()
            return {"success": True, "message": "Logged out"}

    def get_user_profile(self, user_id: int) -> dict:
        """Get user profile information"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, username, email, phone, mfa_enabled, created_at, last_login
                FROM users WHERE id = ?
            ''', (user_id,))
            user = cursor.fetchone()
            if not user:
                return None
            return {
                "id": user[0],
                "username": user[1],
                "email": user[2],
                "phone": user[3],
                "mfa_enabled": bool(user[4]),
                "created_at": user[5],
                "last_login": user[6]
            }

    def update_phone(self, user_id: int, phone: str) -> dict:
        """Update user phone number"""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE users SET phone = ?, updated_at = ? WHERE id = ?',
                           (phone, datetime.now().isoformat(), user_id))
            conn.commit()
            return {"success": True, "message": "Phone updated"}

    def change_password(self, user_id: int, current_password: str, new_password: str) -> dict:
        """Change user password"""
        if not new_password or len(new_password) < 8:
            return {"success": False, "error": "New password must be at least 8 characters"}

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT password_hash FROM users WHERE id = ?', (user_id,))
            result = cursor.fetchone()
            if not result:
                return {"success": False, "error": "User not found"}

            stored_password = result[0]
            salt, password_hash = stored_password.split(":")
            if not self.verify_password(current_password, password_hash, salt):
                return {"success": False, "error": "Current password is incorrect"}

            new_hash, new_salt = self.hash_password(new_password)
            cursor.execute('UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?',
                           (f"{new_salt}:{new_hash}", datetime.now().isoformat(), user_id))

            # Invalidate all sessions
            cursor.execute('UPDATE user_sessions SET is_valid = 0 WHERE user_id = ?', (user_id,))
            conn.commit()

            return {"success": True, "message": "Password changed. Please log in again."}
