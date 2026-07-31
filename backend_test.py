#!/usr/bin/env python3
"""
Regression test for Junior DPS Darbhanga backend after switching admin auth
from Authorization Bearer header to httpOnly cookies.

Tests cookie-based authentication while maintaining backward compatibility with Bearer tokens.
"""

import requests
import sys
import json
from typing import Dict, Any

# Backend URL from frontend/.env
BASE_URL = "https://dps-redesign-hub.preview.emergentagent.com/api"
COOKIE_NAME = "jdps_admin"

# Test credentials
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

# Color codes for output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
RESET = '\033[0m'

test_results = []


def log_test(test_name: str, passed: bool, details: str = ""):
    """Log test result"""
    status = f"{GREEN}✓ PASS{RESET}" if passed else f"{RED}✗ FAIL{RESET}"
    print(f"{status} - {test_name}")
    if details:
        print(f"  {details}")
    test_results.append({"test": test_name, "passed": passed, "details": details})


def test_1_login_returns_cookie_and_token():
    """Test 1: POST /api/admin/login returns token in body AND sets httpOnly cookie"""
    print("\n" + "="*80)
    print("TEST 1: Login returns both token in body and httpOnly cookie")
    print("="*80)
    
    session = requests.Session()
    response = session.post(
        f"{BASE_URL}/admin/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    
    # Check status code
    if response.status_code != 200:
        log_test("Login status code", False, f"Expected 200, got {response.status_code}")
        return None, None
    log_test("Login status code", True, "Returns 200 OK")
    
    # Check response body has token and username
    try:
        data = response.json()
        has_token = "token" in data and isinstance(data["token"], str) and len(data["token"]) > 0
        has_username = "username" in data and data["username"] == ADMIN_USERNAME
        
        if has_token and has_username:
            log_test("Login response body", True, f"Contains token and username: {ADMIN_USERNAME}")
        else:
            log_test("Login response body", False, f"Missing token or username. Got: {data}")
            return None, None
    except Exception as e:
        log_test("Login response body", False, f"Failed to parse JSON: {e}")
        return None, None
    
    # Check Set-Cookie header contains jdps_admin with HttpOnly flag
    set_cookie_header = response.headers.get("Set-Cookie", "")
    has_cookie = COOKIE_NAME in set_cookie_header
    has_httponly = "HttpOnly" in set_cookie_header or "httponly" in set_cookie_header.lower()
    
    if has_cookie and has_httponly:
        log_test("Login sets httpOnly cookie", True, f"Set-Cookie header contains {COOKIE_NAME} with HttpOnly flag")
    else:
        log_test("Login sets httpOnly cookie", False, f"Set-Cookie: {set_cookie_header}")
        return None, None
    
    # Verify cookie is in session
    cookie_value = session.cookies.get(COOKIE_NAME)
    if cookie_value:
        log_test("Cookie stored in session", True, f"Cookie {COOKIE_NAME} present")
    else:
        log_test("Cookie stored in session", False, "Cookie not found in session")
        return None, None
    
    return session, data["token"]


def test_2_cookie_auth_admin_me(session: requests.Session):
    """Test 2: GET /api/admin/me works with cookie, no Authorization header"""
    print("\n" + "="*80)
    print("TEST 2: Cookie-based auth - GET /api/admin/me (no Bearer token)")
    print("="*80)
    
    # Make request WITHOUT Authorization header, relying only on cookie
    response = session.get(f"{BASE_URL}/admin/me")
    
    if response.status_code != 200:
        log_test("GET /api/admin/me with cookie", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if "username" in data and "role" in data:
            log_test("GET /api/admin/me with cookie", True, f"Returns user info: {data}")
            return True
        else:
            log_test("GET /api/admin/me with cookie", False, f"Missing username or role: {data}")
            return False
    except Exception as e:
        log_test("GET /api/admin/me with cookie", False, f"Failed to parse JSON: {e}")
        return False


def test_3_cookie_auth_enquiries(session: requests.Session):
    """Test 3: GET /api/enquiries works with cookie"""
    print("\n" + "="*80)
    print("TEST 3: Cookie-based auth - GET /api/enquiries")
    print("="*80)
    
    response = session.get(f"{BASE_URL}/enquiries")
    
    if response.status_code != 200:
        log_test("GET /api/enquiries with cookie", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if isinstance(data, list):
            log_test("GET /api/enquiries with cookie", True, f"Returns list of {len(data)} enquiries")
            return True
        else:
            log_test("GET /api/enquiries with cookie", False, f"Expected list, got: {type(data)}")
            return False
    except Exception as e:
        log_test("GET /api/enquiries with cookie", False, f"Failed to parse JSON: {e}")
        return False


def test_4_cookie_auth_news_all(session: requests.Session):
    """Test 4: GET /api/news/all works with cookie"""
    print("\n" + "="*80)
    print("TEST 4: Cookie-based auth - GET /api/news/all")
    print("="*80)
    
    response = session.get(f"{BASE_URL}/news/all")
    
    if response.status_code != 200:
        log_test("GET /api/news/all with cookie", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if isinstance(data, list):
            log_test("GET /api/news/all with cookie", True, f"Returns list of {len(data)} news items")
            return True
        else:
            log_test("GET /api/news/all with cookie", False, f"Expected list, got: {type(data)}")
            return False
    except Exception as e:
        log_test("GET /api/news/all with cookie", False, f"Failed to parse JSON: {e}")
        return False


def test_5_backward_compat_bearer_token(token: str):
    """Test 5: Backward compatibility - Bearer token still works without cookie"""
    print("\n" + "="*80)
    print("TEST 5: Backward compatibility - Bearer token auth (no cookie)")
    print("="*80)
    
    # Create new session without cookies
    fresh_session = requests.Session()
    headers = {"Authorization": f"Bearer {token}"}
    
    response = fresh_session.get(f"{BASE_URL}/admin/me", headers=headers)
    
    if response.status_code != 200:
        log_test("GET /api/admin/me with Bearer token", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if "username" in data and "role" in data:
            log_test("GET /api/admin/me with Bearer token", True, f"Bearer token still works: {data}")
            return True
        else:
            log_test("GET /api/admin/me with Bearer token", False, f"Missing username or role: {data}")
            return False
    except Exception as e:
        log_test("GET /api/admin/me with Bearer token", False, f"Failed to parse JSON: {e}")
        return False


def test_6_logout_clears_cookie(session: requests.Session):
    """Test 6: POST /api/admin/logout clears the cookie"""
    print("\n" + "="*80)
    print("TEST 6: Logout clears cookie")
    print("="*80)
    
    response = session.post(f"{BASE_URL}/admin/logout")
    
    # Check response
    if response.status_code != 200:
        log_test("Logout status code", False, f"Expected 200, got {response.status_code}")
        return False
    
    try:
        data = response.json()
        if data.get("ok") == True:
            log_test("Logout response body", True, "Returns {ok: true}")
        else:
            log_test("Logout response body", False, f"Expected {{ok: true}}, got: {data}")
            return False
    except Exception as e:
        log_test("Logout response body", False, f"Failed to parse JSON: {e}")
        return False
    
    # Check Set-Cookie header clears the cookie
    set_cookie_header = response.headers.get("Set-Cookie", "")
    cookie_cleared = (COOKIE_NAME in set_cookie_header and 
                     ("max-age=0" in set_cookie_header.lower() or 
                      "expires=" in set_cookie_header.lower()))
    
    if cookie_cleared:
        log_test("Logout clears cookie", True, f"Set-Cookie header clears {COOKIE_NAME}")
    else:
        log_test("Logout clears cookie", False, f"Set-Cookie: {set_cookie_header}")
        return False
    
    return True


def test_7_after_logout_no_auth():
    """Test 7: After logout, GET /api/admin/me with no cookie returns 401"""
    print("\n" + "="*80)
    print("TEST 7: After logout, no auth returns 401")
    print("="*80)
    
    # Create fresh session without cookies
    fresh_session = requests.Session()
    response = fresh_session.get(f"{BASE_URL}/admin/me")
    
    if response.status_code == 401:
        log_test("GET /api/admin/me without auth", True, "Returns 401 Unauthorized")
        return True
    else:
        log_test("GET /api/admin/me without auth", False, f"Expected 401, got {response.status_code}")
        return False


def test_8_no_auth_returns_401():
    """Test 8: GET /api/admin/me with no auth at all returns 401"""
    print("\n" + "="*80)
    print("TEST 8: No auth at all returns 401")
    print("="*80)
    
    response = requests.get(f"{BASE_URL}/admin/me")
    
    if response.status_code == 401:
        log_test("GET /api/admin/me with no auth", True, "Returns 401 Unauthorized")
        return True
    else:
        log_test("GET /api/admin/me with no auth", False, f"Expected 401, got {response.status_code}")
        return False


def test_9_content_endpoints_with_cookie():
    """Test 9: Content endpoints work with cookie auth"""
    print("\n" + "="*80)
    print("TEST 9: Content endpoints with cookie auth")
    print("="*80)
    
    # Login to get cookie
    session = requests.Session()
    login_response = session.post(
        f"{BASE_URL}/admin/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    
    if login_response.status_code != 200:
        log_test("Content endpoints - login", False, "Failed to login")
        return False
    
    # Test GET /api/content (public)
    response = session.get(f"{BASE_URL}/content")
    if response.status_code == 200:
        log_test("GET /api/content (public)", True, "Returns content")
    else:
        log_test("GET /api/content (public)", False, f"Expected 200, got {response.status_code}")
        return False
    
    # Test PUT /api/content/school_info with cookie
    test_data = {
        "data": {
            "name": "Junior DPS Darbhanga Test",
            "tagline": "Test Tagline",
            "phone": "+91 9470410815"
        }
    }
    response = session.put(f"{BASE_URL}/content/school_info", json=test_data)
    if response.status_code == 200:
        data = response.json()
        if data.get("ok") == True and data.get("section") == "school_info":
            log_test("PUT /api/content/school_info with cookie", True, "Updates content")
        else:
            log_test("PUT /api/content/school_info with cookie", False, f"Unexpected response: {data}")
            return False
    else:
        log_test("PUT /api/content/school_info with cookie", False, f"Expected 200, got {response.status_code}")
        return False
    
    # Test POST /api/content/school_info/reset with cookie
    response = session.post(f"{BASE_URL}/content/school_info/reset")
    if response.status_code == 200:
        data = response.json()
        if data.get("ok") == True:
            log_test("POST /api/content/school_info/reset with cookie", True, "Resets content")
        else:
            log_test("POST /api/content/school_info/reset with cookie", False, f"Unexpected response: {data}")
            return False
    else:
        log_test("POST /api/content/school_info/reset with cookie", False, f"Expected 200, got {response.status_code}")
        return False
    
    return True


def test_10_public_endpoints_no_auth():
    """Test 10: Public endpoints work without auth"""
    print("\n" + "="*80)
    print("TEST 10: Public endpoints work without auth")
    print("="*80)
    
    # Test POST /api/enquiries (public)
    enquiry_data = {
        "name": "Rajesh Kumar",
        "email": "rajesh.kumar@example.com",
        "phone": "+91 9876543210",
        "grade": "Class V",
        "message": "Interested in admission for my child for the upcoming academic year"
    }
    response = requests.post(f"{BASE_URL}/enquiries", json=enquiry_data)
    if response.status_code == 200:
        data = response.json()
        if "id" in data and data["name"] == "Rajesh Kumar":
            log_test("POST /api/enquiries (public)", True, "Creates enquiry without auth")
        else:
            log_test("POST /api/enquiries (public)", False, f"Unexpected response: {data}")
            return False
    else:
        log_test("POST /api/enquiries (public)", False, f"Expected 200, got {response.status_code}")
        return False
    
    # Test GET /api/news (public)
    response = requests.get(f"{BASE_URL}/news")
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list):
            log_test("GET /api/news (public)", True, f"Returns {len(data)} news items without auth")
        else:
            log_test("GET /api/news (public)", False, f"Expected list, got: {type(data)}")
            return False
    else:
        log_test("GET /api/news (public)", False, f"Expected 200, got {response.status_code}")
        return False
    
    return True


def print_summary():
    """Print test summary"""
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for r in test_results if r["passed"])
    total = len(test_results)
    
    print(f"\nTotal tests: {total}")
    print(f"{GREEN}Passed: {passed}{RESET}")
    print(f"{RED}Failed: {total - passed}{RESET}")
    
    if total - passed > 0:
        print(f"\n{RED}Failed tests:{RESET}")
        for r in test_results:
            if not r["passed"]:
                print(f"  - {r['test']}")
                if r["details"]:
                    print(f"    {r['details']}")
    
    print("\n" + "="*80)
    
    return passed == total


def main():
    """Run all tests"""
    print(f"\n{YELLOW}Starting regression tests for httpOnly cookie authentication{RESET}")
    print(f"Backend URL: {BASE_URL}")
    print(f"Cookie name: {COOKIE_NAME}")
    
    try:
        # Test 1: Login returns cookie and token
        session, token = test_1_login_returns_cookie_and_token()
        if not session or not token:
            print(f"\n{RED}Login test failed. Cannot proceed with remaining tests.{RESET}")
            return False
        
        # Test 2-4: Cookie-based auth
        test_2_cookie_auth_admin_me(session)
        test_3_cookie_auth_enquiries(session)
        test_4_cookie_auth_news_all(session)
        
        # Test 5: Backward compatibility with Bearer token
        test_5_backward_compat_bearer_token(token)
        
        # Test 6: Logout clears cookie
        test_6_logout_clears_cookie(session)
        
        # Test 7-8: No auth returns 401
        test_7_after_logout_no_auth()
        test_8_no_auth_returns_401()
        
        # Test 9: Content endpoints with cookie
        test_9_content_endpoints_with_cookie()
        
        # Test 10: Public endpoints work without auth
        test_10_public_endpoints_no_auth()
        
        # Print summary
        all_passed = print_summary()
        
        return all_passed
        
    except Exception as e:
        print(f"\n{RED}Test execution failed with error: {e}{RESET}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
