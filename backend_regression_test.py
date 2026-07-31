#!/usr/bin/env python3
"""
Regression test for Junior DPS Darbhanga backend after frontend refactor.
Tests all key endpoints to ensure frontend changes didn't break backend functionality.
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
BLUE = '\033[94m'
RESET = '\033[0m'

test_results = []


def log_test(test_name: str, passed: bool, details: str = ""):
    """Log test result"""
    status = f"{GREEN}✓ PASS{RESET}" if passed else f"{RED}✗ FAIL{RESET}"
    print(f"{status} - {test_name}")
    if details:
        print(f"  {details}")
    test_results.append({"test": test_name, "passed": passed, "details": details})


def test_1_root_endpoint():
    """Test 1: GET /api/ returns 200 with hello message"""
    print("\n" + "="*80)
    print("TEST 1: GET /api/ - Root endpoint")
    print("="*80)
    
    response = requests.get(f"{BASE_URL}/")
    
    if response.status_code != 200:
        log_test("GET /api/ status code", False, f"Expected 200, got {response.status_code}")
        return False
    
    try:
        data = response.json()
        if "message" in data and "Junior DPS Darbhanga" in data["message"]:
            log_test("GET /api/ response", True, f"Returns correct message: {data['message']}")
            return True
        else:
            log_test("GET /api/ response", False, f"Unexpected response: {data}")
            return False
    except Exception as e:
        log_test("GET /api/ response", False, f"Failed to parse JSON: {e}")
        return False


def test_2_admin_login():
    """Test 2: POST /api/admin/login with correct creds returns token and sets HttpOnly cookie"""
    print("\n" + "="*80)
    print("TEST 2: POST /api/admin/login - Admin authentication")
    print("="*80)
    
    session = requests.Session()
    response = session.post(
        f"{BASE_URL}/admin/login",
        json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    
    # Check status code
    if response.status_code != 200:
        log_test("Login status code", False, f"Expected 200, got {response.status_code}")
        return None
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
            return None
    except Exception as e:
        log_test("Login response body", False, f"Failed to parse JSON: {e}")
        return None
    
    # Check Set-Cookie header contains jdps_admin with HttpOnly flag
    set_cookie_header = response.headers.get("Set-Cookie", "")
    has_cookie = COOKIE_NAME in set_cookie_header
    has_httponly = "HttpOnly" in set_cookie_header or "httponly" in set_cookie_header.lower()
    
    if has_cookie and has_httponly:
        log_test("Login sets httpOnly cookie", True, f"Set-Cookie header contains {COOKIE_NAME} with HttpOnly flag")
    else:
        log_test("Login sets httpOnly cookie", False, f"Set-Cookie: {set_cookie_header}")
        return None
    
    return session


def test_3_admin_me_with_cookie(session: requests.Session):
    """Test 3: GET /api/admin/me with cookie returns user info"""
    print("\n" + "="*80)
    print("TEST 3: GET /api/admin/me - Admin profile with cookie")
    print("="*80)
    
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


def test_4_get_content_public():
    """Test 4: GET /api/content (public) returns dict with all 8 sections including display and mobile_app"""
    print("\n" + "="*80)
    print("TEST 4: GET /api/content - Public content endpoint")
    print("="*80)
    
    response = requests.get(f"{BASE_URL}/content")
    
    if response.status_code != 200:
        log_test("GET /api/content status code", False, f"Expected 200, got {response.status_code}")
        return None
    log_test("GET /api/content status code", True, "Returns 200 OK")
    
    try:
        data = response.json()
        
        # Check if it's a dict
        if not isinstance(data, dict):
            log_test("GET /api/content response type", False, f"Expected dict, got {type(data)}")
            return None
        
        # Check for all required sections
        required_sections = [
            "school_info", "hero_slides", "principal", "gallery", 
            "testimonials", "fee_structure", "calendar_events", 
            "display", "mobile_app"
        ]
        
        missing_sections = [s for s in required_sections if s not in data]
        
        if missing_sections:
            log_test("GET /api/content sections", False, f"Missing sections: {missing_sections}")
            return None
        else:
            log_test("GET /api/content sections", True, f"All 9 sections present: {', '.join(required_sections)}")
        
        # Verify display section structure
        display = data.get("display", {})
        display_keys = ["logo_size", "logo_shape", "name_size", "name_color", "name_font", "tagline_size", "tagline_case", "hero_height", "gallery_size"]
        missing_display_keys = [k for k in display_keys if k not in display]
        
        if missing_display_keys:
            log_test("Display section structure", False, f"Missing keys: {missing_display_keys}")
        else:
            log_test("Display section structure", True, f"Display section has all required keys")
        
        # Verify mobile_app section structure
        mobile_app = data.get("mobile_app", {})
        mobile_app_keys = ["enabled", "headline", "subhead", "play_store_url", "app_store_url", "website_url", "screenshot", "features"]
        missing_mobile_app_keys = [k for k in mobile_app_keys if k not in mobile_app]
        
        if missing_mobile_app_keys:
            log_test("Mobile app section structure", False, f"Missing keys: {missing_mobile_app_keys}")
        else:
            log_test("Mobile app section structure", True, f"Mobile app section has all required keys")
        
        return data
        
    except Exception as e:
        log_test("GET /api/content response", False, f"Failed to parse JSON: {e}")
        return None


def test_5_update_display_section(session: requests.Session):
    """Test 5: PUT /api/content/display with cookie and specific body"""
    print("\n" + "="*80)
    print("TEST 5: PUT /api/content/display - Update display section")
    print("="*80)
    
    update_data = {
        "data": {
            "logo_size": "lg",
            "name_size": "xl",
            "logo_shape": "circle",
            "name_font": "poppins",
            "tagline_size": "lg",
            "tagline_case": "normal"
        }
    }
    
    response = session.put(f"{BASE_URL}/content/display", json=update_data)
    
    if response.status_code != 200:
        log_test("PUT /api/content/display status code", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if data.get("ok") == True and data.get("section") == "display":
            log_test("PUT /api/content/display response", True, f"Successfully updated display section: {data}")
            return True
        else:
            log_test("PUT /api/content/display response", False, f"Unexpected response: {data}")
            return False
    except Exception as e:
        log_test("PUT /api/content/display response", False, f"Failed to parse JSON: {e}")
        return False


def test_6_verify_display_update():
    """Test 6: GET /api/content again to verify display section reflects the update"""
    print("\n" + "="*80)
    print("TEST 6: GET /api/content - Verify display section update persisted")
    print("="*80)
    
    response = requests.get(f"{BASE_URL}/content")
    
    if response.status_code != 200:
        log_test("GET /api/content after update", False, f"Expected 200, got {response.status_code}")
        return False
    
    try:
        data = response.json()
        display = data.get("display", {})
        
        # Verify the updated values
        expected_values = {
            "logo_size": "lg",
            "name_size": "xl",
            "logo_shape": "circle",
            "name_font": "poppins",
            "tagline_size": "lg",
            "tagline_case": "normal"
        }
        
        mismatches = []
        for key, expected_value in expected_values.items():
            actual_value = display.get(key)
            if actual_value != expected_value:
                mismatches.append(f"{key}: expected '{expected_value}', got '{actual_value}'")
        
        if mismatches:
            log_test("Display section update verification", False, f"Mismatches: {', '.join(mismatches)}")
            return False
        else:
            log_test("Display section update verification", True, "All updated values persisted correctly")
            return True
            
    except Exception as e:
        log_test("Display section update verification", False, f"Failed to parse JSON: {e}")
        return False


def test_7_update_mobile_app_section(session: requests.Session):
    """Test 7: PUT /api/content/mobile_app with cookie and specific body"""
    print("\n" + "="*80)
    print("TEST 7: PUT /api/content/mobile_app - Update mobile app section")
    print("="*80)
    
    update_data = {
        "data": {
            "enabled": True,
            "headline": "Test",
            "play_store_url": "https://play.google.com/x",
            "subhead": "s",
            "app_store_url": "",
            "website_url": "",
            "screenshot": "",
            "features": ["a", "b"]
        }
    }
    
    response = session.put(f"{BASE_URL}/content/mobile_app", json=update_data)
    
    if response.status_code != 200:
        log_test("PUT /api/content/mobile_app status code", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if data.get("ok") == True and data.get("section") == "mobile_app":
            log_test("PUT /api/content/mobile_app response", True, f"Successfully updated mobile_app section: {data}")
            return True
        else:
            log_test("PUT /api/content/mobile_app response", False, f"Unexpected response: {data}")
            return False
    except Exception as e:
        log_test("PUT /api/content/mobile_app response", False, f"Failed to parse JSON: {e}")
        return False


def test_8_reset_display_section(session: requests.Session):
    """Test 8: POST /api/content/display/reset with cookie returns 200"""
    print("\n" + "="*80)
    print("TEST 8: POST /api/content/display/reset - Reset display section")
    print("="*80)
    
    response = session.post(f"{BASE_URL}/content/display/reset")
    
    if response.status_code != 200:
        log_test("POST /api/content/display/reset status code", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if data.get("ok") == True:
            log_test("POST /api/content/display/reset response", True, f"Successfully reset display section: {data}")
            
            # Verify reset by checking content again
            verify_response = requests.get(f"{BASE_URL}/content")
            if verify_response.status_code == 200:
                verify_data = verify_response.json()
                display = verify_data.get("display", {})
                
                # Check if values are back to defaults
                default_values = {
                    "logo_size": "md",
                    "name_size": "md",
                    "logo_shape": "circle",
                    "name_font": "fraunces",
                    "tagline_size": "md",
                    "tagline_case": "upper"
                }
                
                mismatches = []
                for key, default_value in default_values.items():
                    actual_value = display.get(key)
                    if actual_value != default_value:
                        mismatches.append(f"{key}: expected '{default_value}', got '{actual_value}'")
                
                if mismatches:
                    log_test("Display section reset verification", False, f"Not reset to defaults: {', '.join(mismatches)}")
                else:
                    log_test("Display section reset verification", True, "Display section reset to default values")
            
            return True
        else:
            log_test("POST /api/content/display/reset response", False, f"Unexpected response: {data}")
            return False
    except Exception as e:
        log_test("POST /api/content/display/reset response", False, f"Failed to parse JSON: {e}")
        return False


def test_9_create_enquiry_public():
    """Test 9: POST /api/enquiries (public) with sample enquiry returns 200"""
    print("\n" + "="*80)
    print("TEST 9: POST /api/enquiries - Create enquiry (public)")
    print("="*80)
    
    enquiry_data = {
        "name": "Priya Sharma",
        "email": "priya.sharma@example.com",
        "phone": "+91 9876543210",
        "grade": "Class III",
        "message": "I would like to know about the admission process for my daughter"
    }
    
    response = requests.post(f"{BASE_URL}/enquiries", json=enquiry_data)
    
    if response.status_code != 200:
        log_test("POST /api/enquiries status code", False, f"Expected 200, got {response.status_code}: {response.text}")
        return False
    
    try:
        data = response.json()
        if "id" in data and data["name"] == "Priya Sharma" and data["status"] == "new":
            log_test("POST /api/enquiries response", True, f"Enquiry created with id: {data['id']}")
            return True
        else:
            log_test("POST /api/enquiries response", False, f"Unexpected response: {data}")
            return False
    except Exception as e:
        log_test("POST /api/enquiries response", False, f"Failed to parse JSON: {e}")
        return False


def test_10_get_news_public():
    """Test 10: GET /api/news (public) returns list"""
    print("\n" + "="*80)
    print("TEST 10: GET /api/news - Public news listing")
    print("="*80)
    
    response = requests.get(f"{BASE_URL}/news")
    
    if response.status_code != 200:
        log_test("GET /api/news status code", False, f"Expected 200, got {response.status_code}")
        return False
    
    try:
        data = response.json()
        if isinstance(data, list):
            log_test("GET /api/news response", True, f"Returns list of {len(data)} news items")
            
            # Verify seeded news items are present
            if len(data) >= 3:
                log_test("Seeded news items", True, f"At least 3 seeded news items present")
            else:
                log_test("Seeded news items", False, f"Expected at least 3 seeded items, got {len(data)}")
            
            return True
        else:
            log_test("GET /api/news response", False, f"Expected list, got {type(data)}")
            return False
    except Exception as e:
        log_test("GET /api/news response", False, f"Failed to parse JSON: {e}")
        return False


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
    else:
        print(f"\n{GREEN}All tests passed! Backend is working correctly after frontend refactor.{RESET}")
    
    print("\n" + "="*80)
    
    return passed == total


def main():
    """Run all regression tests"""
    print(f"\n{YELLOW}Starting regression tests for Junior DPS Darbhanga backend{RESET}")
    print(f"{BLUE}Testing after frontend refactor to ensure no backend breakage{RESET}")
    print(f"Backend URL: {BASE_URL}")
    
    try:
        # Test 1: Root endpoint
        test_1_root_endpoint()
        
        # Test 2: Admin login
        session = test_2_admin_login()
        if not session:
            print(f"\n{RED}Login test failed. Cannot proceed with authenticated tests.{RESET}")
            # Continue with public tests
        else:
            # Test 3: Admin profile with cookie
            test_3_admin_me_with_cookie(session)
        
        # Test 4: Get content (public)
        content_data = test_4_get_content_public()
        
        if session:
            # Test 5: Update display section
            test_5_update_display_section(session)
            
            # Test 6: Verify display update persisted
            test_6_verify_display_update()
            
            # Test 7: Update mobile_app section
            test_7_update_mobile_app_section(session)
            
            # Test 8: Reset display section
            test_8_reset_display_section(session)
        
        # Test 9: Create enquiry (public)
        test_9_create_enquiry_public()
        
        # Test 10: Get news (public)
        test_10_get_news_public()
        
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
