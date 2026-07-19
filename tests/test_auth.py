import unittest
import sys
import os

# Append project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import engine, Base
from services.auth_service import register_user, authenticate_user, reset_password

class TestAuthModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Enforce table creation on engine connection
        Base.metadata.create_all(bind=engine)

    def test_user_lifecycle(self):
        email = "test_lifecycle@company.com"
        password = "securePassword123"
        role = "Manager"
        
        # 1. Register User
        reg_res = register_user(email, password, role)
        self.assertIsNotNone(reg_res)
        self.assertEqual(reg_res["email"], email)
        self.assertEqual(reg_res["role"], role)
        
        # 2. Authenticate User (Success)
        auth_res = authenticate_user(email, password)
        self.assertIsNotNone(auth_res)
        self.assertEqual(auth_res["role"], role)
        
        # 3. Authenticate User (Failure - Incorrect PW)
        auth_fail = authenticate_user(email, "wrongPassword")
        self.assertIsNone(auth_fail)
        
        # 4. Forgot Password / Reset PW
        new_pw = "newPassword456"
        reset_success = reset_password(email, new_pw)
        self.assertTrue(reset_success)
        
        # 5. Authenticate with new password
        auth_new = authenticate_user(email, new_pw)
        self.assertIsNotNone(auth_new)
        
        # 6. Authenticate with old password (should fail)
        auth_old = authenticate_user(email, password)
        self.assertIsNone(auth_old)

if __name__ == "__main__":
    unittest.main()
