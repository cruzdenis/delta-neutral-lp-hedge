"""
Authentication module - handles user login, session management, and role-based access control.
"""
import bcrypt
import streamlit as st
from datetime import datetime, timedelta
from typing import Optional, Dict, Literal
from core.config import config

# User roles
UserRole = Literal["admin", "viewer"]

# Session timeout (in hours)
SESSION_TIMEOUT_HOURS = 24


class AuthManager:
    """Manages authentication and authorization for the application."""
    
    def __init__(self):
        """Initialize the authentication manager."""
        self.users = config.get_auth_users()
    
    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password using bcrypt."""
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    @staticmethod
    def verify_password(password: str, hashed: str) -> bool:
        """Verify a password against its hash."""
        try:
            return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
        except Exception:
            return False
    
    def authenticate(self, username: str, password: str) -> bool:
        """Authenticate a user with username and password."""
        if username not in self.users:
            return False
        
        hashed_password = self.users[username]
        return self.verify_password(password, hashed_password)
    
    def get_user_role(self, username: str) -> UserRole:
        """Get the role for a user. Admin if username is 'admin', otherwise viewer."""
        return "admin" if username == "admin" else "viewer"
    
    def login(self, username: str, password: str) -> bool:
        """
        Attempt to log in a user.
        Returns True if successful, False otherwise.
        """
        if self.authenticate(username, password):
            # Store session information
            st.session_state['authenticated'] = True
            st.session_state['username'] = username
            st.session_state['role'] = self.get_user_role(username)
            st.session_state['login_time'] = datetime.now()
            return True
        return False
    
    @staticmethod
    def logout():
        """Log out the current user."""
        for key in ['authenticated', 'username', 'role', 'login_time']:
            if key in st.session_state:
                del st.session_state[key]
    
    @staticmethod
    def is_authenticated() -> bool:
        """Check if a user is currently authenticated."""
        if not st.session_state.get('authenticated', False):
            return False
        
        # Check session timeout
        login_time = st.session_state.get('login_time')
        if login_time:
            elapsed = datetime.now() - login_time
            if elapsed > timedelta(hours=SESSION_TIMEOUT_HOURS):
                AuthManager.logout()
                return False
        
        return True
    
    @staticmethod
    def get_current_user() -> Optional[str]:
        """Get the currently authenticated username."""
        if AuthManager.is_authenticated():
            return st.session_state.get('username')
        return None
    
    @staticmethod
    def get_current_role() -> Optional[UserRole]:
        """Get the role of the currently authenticated user."""
        if AuthManager.is_authenticated():
            return st.session_state.get('role')
        return None
    
    @staticmethod
    def require_auth():
        """Decorator/guard to require authentication."""
        if not AuthManager.is_authenticated():
            st.warning("⚠️ Please log in to access this feature.")
            st.stop()
    
    @staticmethod
    def require_admin():
        """Decorator/guard to require admin role."""
        AuthManager.require_auth()
        if AuthManager.get_current_role() != "admin":
            st.error("❌ Admin access required for this action.")
            st.stop()
    
    @staticmethod
    def can_execute() -> bool:
        """Check if the current user can execute trades (admin only)."""
        return AuthManager.get_current_role() == "admin"
    
    @staticmethod
    def can_view() -> bool:
        """Check if the current user can view data (any authenticated user)."""
        return AuthManager.is_authenticated()


def render_login_page():
    """Render the login page UI."""
    st.title("🔐 Delta-Neutral LP Hedge")
    st.markdown("### Login")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        with st.form("login_form"):
            username = st.text_input("Username", key="login_username")
            password = st.text_input("Password", type="password", key="login_password")
            submit = st.form_submit_button("Login", use_container_width=True)
            
            if submit:
                auth_manager = AuthManager()
                if auth_manager.login(username, password):
                    st.success("✅ Login successful!")
                    st.rerun()
                else:
                    st.error("❌ Invalid username or password")
        
        st.markdown("---")
        st.caption("Default credentials: admin / admin")


# Utility function to generate password hash (for setup)
def generate_password_hash(password: str) -> str:
    """Generate a bcrypt hash for a password. Useful for setup."""
    return AuthManager.hash_password(password)


if __name__ == "__main__":
    # Example: Generate password hash
    print("Password hash for 'admin':", generate_password_hash("admin"))
