import requests
import sys
import json
import os
from datetime import datetime
import tempfile

class ChatAppAPITester:
    def __init__(self, base_url="https://chatwave-web.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = None
        self.user_id = None
        self.username = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if files:
                # Remove Content-Type for file uploads
                headers.pop('Content-Type', None)
                
            if method == 'GET':
                response = requests.get(url, headers=headers)
            elif method == 'POST':
                if files:
                    response = requests.post(url, files=files, data=data, headers=headers)
                else:
                    response = requests.post(url, json=data, headers=headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers)

            success = response.status_code == expected_status
            
            if success:
                print(f"   Status: {response.status_code} ✅")
                try:
                    response_data = response.json()
                    self.log_test(name, True)
                    return True, response_data
                except:
                    self.log_test(name, True)
                    return True, {}
            else:
                error_msg = f"Expected {expected_status}, got {response.status_code}"
                try:
                    error_detail = response.json()
                    error_msg += f" - {error_detail}"
                except:
                    error_msg += f" - {response.text}"
                
                print(f"   Status: {response.status_code} ❌")
                print(f"   Error: {error_msg}")
                self.log_test(name, False, error_msg)
                return False, {}

        except Exception as e:
            error_msg = f"Request failed: {str(e)}"
            print(f"   Exception: {error_msg}")
            self.log_test(name, False, error_msg)
            return False, {}

    def test_user_registration(self):
        """Test user registration"""
        timestamp = datetime.now().strftime('%H%M%S')
        test_user = {
            "email": f"testuser{timestamp}@example.com",
            "username": f"testuser{timestamp}",
            "password": "TestPass123!"
        }
        
        success, response = self.run_test(
            "User Registration",
            "POST",
            "auth/register",
            200,
            data=test_user
        )
        
        if success and 'access_token' in response:
            self.token = response['access_token']
            self.user_id = response['user']['id']
            self.username = response['user']['username']
            print(f"   Registered user: {self.username}")
            return True
        return False

    def test_user_login(self):
        """Test user login with existing credentials"""
        # First register a user
        timestamp = datetime.now().strftime('%H%M%S')
        register_data = {
            "email": f"logintest{timestamp}@example.com",
            "username": f"logintest{timestamp}",
            "password": "TestPass123!"
        }
        
        # Register
        success, _ = self.run_test(
            "Register for Login Test",
            "POST",
            "auth/register",
            200,
            data=register_data
        )
        
        if not success:
            return False
        
        # Now test login
        login_data = {
            "email": register_data["email"],
            "password": register_data["password"]
        }
        
        success, response = self.run_test(
            "User Login",
            "POST",
            "auth/login",
            200,
            data=login_data
        )
        
        return success and 'access_token' in response

    def test_get_current_user(self):
        """Test getting current user info"""
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "auth/me",
            200
        )
        
        return success and 'id' in response

    def test_search_users(self):
        """Test user search functionality"""
        success, response = self.run_test(
            "Search Users",
            "GET",
            f"users/search?q=test",
            200
        )
        
        return success and isinstance(response, list)

    def test_create_direct_conversation(self):
        """Test creating a direct conversation"""
        # First, search for users to get another user ID
        success, users = self.run_test(
            "Search Users for Conversation",
            "GET",
            "users/search?q=test",
            200
        )
        
        if not success or not users:
            # Create another user for testing
            timestamp = datetime.now().strftime('%H%M%S')
            other_user = {
                "email": f"otheruser{timestamp}@example.com",
                "username": f"otheruser{timestamp}",
                "password": "TestPass123!"
            }
            
            success, response = self.run_test(
                "Create Other User for Conversation",
                "POST",
                "auth/register",
                200,
                data=other_user
            )
            
            if success:
                other_user_id = response['user']['id']
            else:
                return False
        else:
            other_user_id = users[0]['id']
        
        # Create direct conversation
        conv_data = {
            "type": "direct",
            "participant_ids": [other_user_id]
        }
        
        success, response = self.run_test(
            "Create Direct Conversation",
            "POST",
            "conversations",
            200,
            data=conv_data
        )
        
        if success and 'id' in response:
            self.conversation_id = response['id']
            return True
        return False

    def test_create_group_conversation(self):
        """Test creating a group conversation"""
        # Create another user for group
        timestamp = datetime.now().strftime('%H%M%S')
        group_user = {
            "email": f"groupuser{timestamp}@example.com",
            "username": f"groupuser{timestamp}",
            "password": "TestPass123!"
        }
        
        success, response = self.run_test(
            "Create User for Group",
            "POST",
            "auth/register",
            200,
            data=group_user
        )
        
        if not success:
            return False
        
        group_user_id = response['user']['id']
        
        # Create group conversation
        conv_data = {
            "type": "group",
            "name": f"Test Group {timestamp}",
            "participant_ids": [group_user_id]
        }
        
        success, response = self.run_test(
            "Create Group Conversation",
            "POST",
            "conversations",
            200,
            data=conv_data
        )
        
        if success and 'id' in response:
            self.group_conversation_id = response['id']
            return True
        return False

    def test_get_conversations(self):
        """Test getting user's conversations"""
        success, response = self.run_test(
            "Get Conversations",
            "GET",
            "conversations",
            200
        )
        
        return success and isinstance(response, list)

    def test_send_text_message(self):
        """Test sending a text message"""
        if not hasattr(self, 'conversation_id'):
            print("   Skipping - no conversation available")
            return False
        
        message_data = {
            "conversation_id": self.conversation_id,
            "content": f"Test message from {self.username} at {datetime.now()}"
        }
        
        success, response = self.run_test(
            "Send Text Message",
            "POST",
            "messages",
            200,
            data=message_data
        )
        
        if success and 'id' in response:
            self.message_id = response['id']
            return True
        return False

    def test_get_messages(self):
        """Test getting messages from a conversation"""
        if not hasattr(self, 'conversation_id'):
            print("   Skipping - no conversation available")
            return False
        
        success, response = self.run_test(
            "Get Messages",
            "GET",
            f"messages/{self.conversation_id}",
            200
        )
        
        return success and isinstance(response, list)

    def test_poll_messages(self):
        """Test polling for new messages"""
        if not hasattr(self, 'conversation_id'):
            print("   Skipping - no conversation available")
            return False
        
        success, response = self.run_test(
            "Poll Messages",
            "GET",
            f"messages/poll/{self.conversation_id}",
            200
        )
        
        return success and isinstance(response, list)

    def test_file_upload(self):
        """Test file upload functionality"""
        # Create a temporary test file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("This is a test file for upload")
            temp_file_path = f.name
        
        try:
            with open(temp_file_path, 'rb') as f:
                files = {'file': ('test.txt', f, 'text/plain')}
                
                success, response = self.run_test(
                    "File Upload",
                    "POST",
                    "upload",
                    200,
                    files=files
                )
                
                if success and 'file_url' in response:
                    self.uploaded_file_url = response['file_url']
                    self.uploaded_file_name = response['file_name']
                    self.uploaded_file_type = response['file_type']
                    return True
                return False
        finally:
            # Clean up temp file
            os.unlink(temp_file_path)

    def test_send_file_message(self):
        """Test sending a message with file attachment"""
        if not hasattr(self, 'conversation_id') or not hasattr(self, 'uploaded_file_url'):
            print("   Skipping - no conversation or uploaded file available")
            return False
        
        message_data = {
            "conversation_id": self.conversation_id,
            "content": "Here's a test file",
            "file_url": self.uploaded_file_url,
            "file_name": self.uploaded_file_name,
            "file_type": self.uploaded_file_type
        }
        
        success, response = self.run_test(
            "Send File Message",
            "POST",
            "messages",
            200,
            data=message_data
        )
        
        return success and 'id' in response

    def test_get_uploaded_file(self):
        """Test accessing uploaded file"""
        if not hasattr(self, 'uploaded_file_url'):
            print("   Skipping - no uploaded file available")
            return False
        
        # Extract filename from URL
        filename = self.uploaded_file_url.split('/')[-1]
        
        success, _ = self.run_test(
            "Get Uploaded File",
            "GET",
            f"uploads/{filename}",
            200
        )
        
        return success

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 Starting Chat App API Tests")
        print("=" * 50)
        
        # Authentication tests
        if not self.test_user_registration():
            print("❌ Registration failed - stopping tests")
            return False
        
        if not self.test_user_login():
            print("❌ Login test failed")
        
        if not self.test_get_current_user():
            print("❌ Get current user failed")
        
        # User search tests
        self.test_search_users()
        
        # Conversation tests
        self.test_create_direct_conversation()
        self.test_create_group_conversation()
        self.test_get_conversations()
        
        # Message tests
        self.test_send_text_message()
        self.test_get_messages()
        self.test_poll_messages()
        
        # File upload tests
        self.test_file_upload()
        self.test_send_file_message()
        self.test_get_uploaded_file()
        
        # Print results
        print("\n" + "=" * 50)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("⚠️  Some tests failed")
            print("\nFailed tests:")
            for result in self.test_results:
                if not result['success']:
                    print(f"  - {result['test']}: {result['details']}")
            return False

def main():
    tester = ChatAppAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())