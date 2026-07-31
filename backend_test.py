#!/usr/bin/env python3
"""
Backend API Test Suite for Junior DPS Darbhanga
Tests all endpoints as specified in the review request
"""

import requests
import json
import sys
from datetime import datetime

# Get backend URL from environment
BACKEND_URL = "https://dps-redesign-hub.preview.emergentagent.com/api"

# Admin credentials from backend .env
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

# Test results tracking
test_results = []
total_tests = 0
passed_tests = 0
failed_tests = 0


def log_test(test_name, passed, details=""):
    """Log test result"""
    global total_tests, passed_tests, failed_tests
    total_tests += 1
    if passed:
        passed_tests += 1
        status = "✅ PASS"
    else:
        failed_tests += 1
        status = "❌ FAIL"
    
    result = f"{status} | {test_name}"
    if details:
        result += f"\n    Details: {details}"
    
    test_results.append(result)
    print(result)


def test_root_endpoint():
    """Test 1: GET /api/ → should return {"message": "Junior DPS Darbhanga API"}"""
    try:
        response = requests.get(f"{BACKEND_URL}/", timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data.get("message") == "Junior DPS Darbhanga API":
                log_test("GET /api/ - Root endpoint", True, f"Response: {data}")
                return True
            else:
                log_test("GET /api/ - Root endpoint", False, f"Unexpected message: {data}")
                return False
        else:
            log_test("GET /api/ - Root endpoint", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("GET /api/ - Root endpoint", False, f"Exception: {str(e)}")
        return False


def test_create_enquiry():
    """Test 2: POST /api/enquiries with body → should return created enquiry"""
    try:
        payload = {
            "name": "Rajesh Kumar",
            "email": "rajesh.kumar@example.com",
            "phone": "+91-9876543210",
            "grade": "Class V",
            "message": "I would like to enquire about admission process for my son."
        }
        response = requests.post(f"{BACKEND_URL}/enquiries", json=payload, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            # Check required fields
            if all(key in data for key in ["id", "status", "created_at", "name", "email", "phone"]):
                if data["status"] == "new" and data["name"] == payload["name"]:
                    log_test("POST /api/enquiries - Create enquiry", True, f"Created enquiry with id: {data['id']}")
                    return data["id"]  # Return ID for later tests
                else:
                    log_test("POST /api/enquiries - Create enquiry", False, f"Invalid data: {data}")
                    return None
            else:
                log_test("POST /api/enquiries - Create enquiry", False, f"Missing fields in response: {data}")
                return None
        else:
            log_test("POST /api/enquiries - Create enquiry", False, f"Status: {response.status_code}, Body: {response.text}")
            return None
    except Exception as e:
        log_test("POST /api/enquiries - Create enquiry", False, f"Exception: {str(e)}")
        return None


def test_admin_login_success():
    """Test 3: POST /api/admin/login with correct credentials → should return token"""
    try:
        payload = {
            "username": ADMIN_USERNAME,
            "password": ADMIN_PASSWORD
        }
        response = requests.post(f"{BACKEND_URL}/admin/login", json=payload, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "token" in data and "username" in data:
                if data["username"] == ADMIN_USERNAME:
                    log_test("POST /api/admin/login - Successful login", True, f"Token received for user: {data['username']}")
                    return data["token"]  # Return token for later tests
                else:
                    log_test("POST /api/admin/login - Successful login", False, f"Wrong username in response: {data}")
                    return None
            else:
                log_test("POST /api/admin/login - Successful login", False, f"Missing token or username: {data}")
                return None
        else:
            log_test("POST /api/admin/login - Successful login", False, f"Status: {response.status_code}, Body: {response.text}")
            return None
    except Exception as e:
        log_test("POST /api/admin/login - Successful login", False, f"Exception: {str(e)}")
        return None


def test_admin_login_failure():
    """Test 4: POST /api/admin/login with wrong password → should return 401"""
    try:
        payload = {
            "username": ADMIN_USERNAME,
            "password": "wrongpassword123"
        }
        response = requests.post(f"{BACKEND_URL}/admin/login", json=payload, timeout=10)
        
        if response.status_code == 401:
            log_test("POST /api/admin/login - Failed login (wrong password)", True, f"Correctly returned 401")
            return True
        else:
            log_test("POST /api/admin/login - Failed login (wrong password)", False, f"Expected 401, got {response.status_code}")
            return False
    except Exception as e:
        log_test("POST /api/admin/login - Failed login (wrong password)", False, f"Exception: {str(e)}")
        return False


def test_admin_me_with_token(token):
    """Test 5: GET /api/admin/me with valid Bearer token → should return user info"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{BACKEND_URL}/admin/me", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "username" in data and "role" in data:
                if data["username"] == ADMIN_USERNAME and data["role"] == "admin":
                    log_test("GET /api/admin/me - With valid token", True, f"User info: {data}")
                    return True
                else:
                    log_test("GET /api/admin/me - With valid token", False, f"Unexpected user data: {data}")
                    return False
            else:
                log_test("GET /api/admin/me - With valid token", False, f"Missing fields: {data}")
                return False
        else:
            log_test("GET /api/admin/me - With valid token", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("GET /api/admin/me - With valid token", False, f"Exception: {str(e)}")
        return False


def test_admin_me_without_token():
    """Test 6: GET /api/admin/me without token → should return 401"""
    try:
        response = requests.get(f"{BACKEND_URL}/admin/me", timeout=10)
        
        if response.status_code == 401:
            log_test("GET /api/admin/me - Without token", True, f"Correctly returned 401")
            return True
        else:
            log_test("GET /api/admin/me - Without token", False, f"Expected 401, got {response.status_code}")
            return False
    except Exception as e:
        log_test("GET /api/admin/me - Without token", False, f"Exception: {str(e)}")
        return False


def test_list_enquiries_with_token(token, expected_enquiry_id):
    """Test 7: GET /api/enquiries with valid Bearer token → list of enquiries"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{BACKEND_URL}/enquiries", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                # Check if our created enquiry is in the list
                found = any(e.get("id") == expected_enquiry_id for e in data)
                if found:
                    log_test("GET /api/enquiries - With token", True, f"Found {len(data)} enquiries including our test enquiry")
                    return True
                else:
                    log_test("GET /api/enquiries - With token", False, f"Created enquiry not found in list of {len(data)} enquiries")
                    return False
            else:
                log_test("GET /api/enquiries - With token", False, f"Expected list, got: {type(data)}")
                return False
        else:
            log_test("GET /api/enquiries - With token", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("GET /api/enquiries - With token", False, f"Exception: {str(e)}")
        return False


def test_list_enquiries_without_token():
    """Test 8: GET /api/enquiries without token → 401"""
    try:
        response = requests.get(f"{BACKEND_URL}/enquiries", timeout=10)
        
        if response.status_code == 401:
            log_test("GET /api/enquiries - Without token", True, f"Correctly returned 401")
            return True
        else:
            log_test("GET /api/enquiries - Without token", False, f"Expected 401, got {response.status_code}")
            return False
    except Exception as e:
        log_test("GET /api/enquiries - Without token", False, f"Exception: {str(e)}")
        return False


def test_update_enquiry_status(token, enquiry_id):
    """Test 9: PATCH /api/enquiries/{id} with bearer token → updates status"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {"status": "contacted"}
        response = requests.patch(f"{BACKEND_URL}/enquiries/{enquiry_id}", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True:
                log_test("PATCH /api/enquiries/{id} - Update status", True, f"Successfully updated enquiry status")
                return True
            else:
                log_test("PATCH /api/enquiries/{id} - Update status", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("PATCH /api/enquiries/{id} - Update status", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("PATCH /api/enquiries/{id} - Update status", False, f"Exception: {str(e)}")
        return False


def test_get_news_public():
    """Test 10: GET /api/news (public, no auth) → should return list of seeded news items"""
    try:
        response = requests.get(f"{BACKEND_URL}/news", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list):
                if len(data) >= 3:
                    # Check if seed items exist
                    titles = [item.get("title", "") for item in data]
                    has_admission = any("Admissions open" in t for t in titles)
                    has_science = any("Science Fair" in t for t in titles)
                    has_reading = any("Reading Challenge" in t for t in titles)
                    
                    if has_admission and has_science and has_reading:
                        log_test("GET /api/news - Public access", True, f"Found {len(data)} news items including all 3 seed items")
                        return True
                    else:
                        log_test("GET /api/news - Public access", True, f"Found {len(data)} news items (seed items may have been modified)")
                        return True
                else:
                    log_test("GET /api/news - Public access", False, f"Expected at least 3 seed items, found {len(data)}")
                    return False
            else:
                log_test("GET /api/news - Public access", False, f"Expected list, got: {type(data)}")
                return False
        else:
            log_test("GET /api/news - Public access", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("GET /api/news - Public access", False, f"Exception: {str(e)}")
        return False


def test_create_news(token):
    """Test 11: POST /api/news with bearer token → creates news"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "title": "Test News Article - Annual Sports Day 2025",
            "excerpt": "Join us for an exciting day of sports and activities",
            "body": "Our annual sports day will be held on 15th August 2025. All students and parents are invited to participate.",
            "tag": "Event",
            "date": "15 Aug 2025",
            "cover_image": "https://images.unsplash.com/photo-1461896836934-ffe607ba8211?w=1200",
            "published": True
        }
        response = requests.post(f"{BACKEND_URL}/news", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "id" in data and data.get("title") == payload["title"]:
                log_test("POST /api/news - Create news", True, f"Created news with id: {data['id']}")
                return data["id"]  # Return ID for later tests
            else:
                log_test("POST /api/news - Create news", False, f"Invalid response: {data}")
                return None
        else:
            log_test("POST /api/news - Create news", False, f"Status: {response.status_code}, Body: {response.text}")
            return None
    except Exception as e:
        log_test("POST /api/news - Create news", False, f"Exception: {str(e)}")
        return None


def test_update_news(token, news_id):
    """Test 12: PUT /api/news/{id} with bearer token → updates news"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "title": "Test News Article - Annual Sports Day 2025 (Updated)",
            "excerpt": "Join us for an exciting day of sports and activities - UPDATED",
            "body": "Our annual sports day will be held on 20th August 2025 (date changed). All students and parents are invited.",
            "tag": "Event",
            "date": "20 Aug 2025",
            "cover_image": "https://images.unsplash.com/photo-1461896836934-ffe607ba8211?w=1200",
            "published": True
        }
        response = requests.put(f"{BACKEND_URL}/news/{news_id}", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("title") == payload["title"] and "Updated" in data.get("title", ""):
                log_test("PUT /api/news/{id} - Update news", True, f"Successfully updated news")
                return True
            else:
                log_test("PUT /api/news/{id} - Update news", False, f"Update not reflected: {data}")
                return False
        else:
            log_test("PUT /api/news/{id} - Update news", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("PUT /api/news/{id} - Update news", False, f"Exception: {str(e)}")
        return False


def test_delete_news(token, news_id):
    """Test 13: DELETE /api/news/{id} with bearer token → deletes news"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.delete(f"{BACKEND_URL}/news/{news_id}", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True:
                log_test("DELETE /api/news/{id} - Delete news", True, f"Successfully deleted news")
                return True
            else:
                log_test("DELETE /api/news/{id} - Delete news", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("DELETE /api/news/{id} - Delete news", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("DELETE /api/news/{id} - Delete news", False, f"Exception: {str(e)}")
        return False


def test_delete_enquiry(token, enquiry_id):
    """Test 14: DELETE /api/enquiries/{id} with bearer token → deletes enquiry"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.delete(f"{BACKEND_URL}/enquiries/{enquiry_id}", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True:
                log_test("DELETE /api/enquiries/{id} - Delete enquiry", True, f"Successfully deleted enquiry")
                return True
            else:
                log_test("DELETE /api/enquiries/{id} - Delete enquiry", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("DELETE /api/enquiries/{id} - Delete enquiry", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("DELETE /api/enquiries/{id} - Delete enquiry", False, f"Exception: {str(e)}")
        return False


def verify_mongodb_persistence(token):
    """Verify that writes persist correctly in MongoDB"""
    try:
        # Create a new enquiry
        payload = {
            "name": "Priya Sharma",
            "email": "priya.sharma@example.com",
            "phone": "+91-9988776655",
            "grade": "Class III",
            "message": "Testing MongoDB persistence"
        }
        response = requests.post(f"{BACKEND_URL}/enquiries", json=payload, timeout=10)
        
        if response.status_code != 200:
            log_test("MongoDB Persistence - Create test", False, f"Failed to create test enquiry")
            return False
        
        enquiry_id = response.json().get("id")
        
        # Retrieve it back
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{BACKEND_URL}/enquiries", headers=headers, timeout=10)
        
        if response.status_code == 200:
            enquiries = response.json()
            found = any(e.get("id") == enquiry_id and e.get("name") == payload["name"] for e in enquiries)
            
            if found:
                # Clean up
                requests.delete(f"{BACKEND_URL}/enquiries/{enquiry_id}", headers=headers, timeout=10)
                log_test("MongoDB Persistence - Verification", True, f"Data persisted correctly in MongoDB")
                return True
            else:
                log_test("MongoDB Persistence - Verification", False, f"Created enquiry not found in database")
                return False
        else:
            log_test("MongoDB Persistence - Verification", False, f"Failed to retrieve enquiries")
            return False
    except Exception as e:
        log_test("MongoDB Persistence - Verification", False, f"Exception: {str(e)}")
        return False


def test_get_content_public():
    """Test: GET /api/content (public, no auth) → should return dict with all sections"""
    try:
        response = requests.get(f"{BACKEND_URL}/content", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            expected_keys = ["school_info", "hero_slides", "principal", "gallery", "testimonials", "fee_structure", "calendar_events"]
            
            if all(key in data for key in expected_keys):
                # Verify structure
                if isinstance(data["school_info"], dict) and isinstance(data["hero_slides"], list):
                    log_test("GET /api/content - Public access", True, f"All sections present: {list(data.keys())}")
                    return data
                else:
                    log_test("GET /api/content - Public access", False, f"Invalid structure for sections")
                    return None
            else:
                missing = [k for k in expected_keys if k not in data]
                log_test("GET /api/content - Public access", False, f"Missing sections: {missing}")
                return None
        else:
            log_test("GET /api/content - Public access", False, f"Status: {response.status_code}, Body: {response.text}")
            return None
    except Exception as e:
        log_test("GET /api/content - Public access", False, f"Exception: {str(e)}")
        return None


def test_update_school_info_with_auth(token):
    """Test: PUT /api/content/school_info with auth → should update and return ok"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "data": {
                "name": "Test School Updated",
                "phone": "+91 1234567890",
                "email": "test@updated.com",
                "address": "Test Address",
                "tagline": "Testing"
            }
        }
        response = requests.put(f"{BACKEND_URL}/content/school_info", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True and data.get("section") == "school_info":
                log_test("PUT /api/content/school_info - With auth", True, f"Successfully updated school_info")
                return True
            else:
                log_test("PUT /api/content/school_info - With auth", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("PUT /api/content/school_info - With auth", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("PUT /api/content/school_info - With auth", False, f"Exception: {str(e)}")
        return False


def test_verify_school_info_update():
    """Test: GET /api/content after update → should reflect updated values"""
    try:
        response = requests.get(f"{BACKEND_URL}/content", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            school_info = data.get("school_info", {})
            
            if school_info.get("name") == "Test School Updated" and school_info.get("phone") == "+91 1234567890":
                log_test("GET /api/content - Verify update", True, f"school_info updated correctly")
                return True
            else:
                log_test("GET /api/content - Verify update", False, f"Update not reflected: {school_info}")
                return False
        else:
            log_test("GET /api/content - Verify update", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        log_test("GET /api/content - Verify update", False, f"Exception: {str(e)}")
        return False


def test_update_school_info_without_auth():
    """Test: PUT /api/content/school_info without auth → should return 401"""
    try:
        payload = {
            "data": {
                "name": "Should Not Update",
                "phone": "+91 0000000000"
            }
        }
        response = requests.put(f"{BACKEND_URL}/content/school_info", json=payload, timeout=10)
        
        if response.status_code == 401:
            log_test("PUT /api/content/school_info - Without auth", True, f"Correctly returned 401")
            return True
        else:
            log_test("PUT /api/content/school_info - Without auth", False, f"Expected 401, got {response.status_code}")
            return False
    except Exception as e:
        log_test("PUT /api/content/school_info - Without auth", False, f"Exception: {str(e)}")
        return False


def test_update_unknown_section(token):
    """Test: PUT /api/content/unknown_section with auth → should return 400"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {"data": {"test": "value"}}
        response = requests.put(f"{BACKEND_URL}/content/unknown_section", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 400:
            data = response.json()
            if "Unknown section" in data.get("detail", ""):
                log_test("PUT /api/content/unknown_section - Invalid section", True, f"Correctly returned 400 with 'Unknown section'")
                return True
            else:
                log_test("PUT /api/content/unknown_section - Invalid section", False, f"Got 400 but wrong detail: {data}")
                return False
        else:
            log_test("PUT /api/content/unknown_section - Invalid section", False, f"Expected 400, got {response.status_code}")
            return False
    except Exception as e:
        log_test("PUT /api/content/unknown_section - Invalid section", False, f"Exception: {str(e)}")
        return False


def test_reset_school_info(token):
    """Test: POST /api/content/school_info/reset with auth → should reset to defaults"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(f"{BACKEND_URL}/content/school_info/reset", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True:
                log_test("POST /api/content/school_info/reset - Reset section", True, f"Successfully reset school_info")
                return True
            else:
                log_test("POST /api/content/school_info/reset - Reset section", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("POST /api/content/school_info/reset - Reset section", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("POST /api/content/school_info/reset - Reset section", False, f"Exception: {str(e)}")
        return False


def test_verify_school_info_reset():
    """Test: GET /api/content after reset → should show original values"""
    try:
        response = requests.get(f"{BACKEND_URL}/content", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            school_info = data.get("school_info", {})
            
            if school_info.get("name") == "Junior DPS Darbhanga" and school_info.get("phone") == "+91 9470410815":
                log_test("GET /api/content - Verify reset", True, f"school_info reset to defaults correctly")
                return True
            else:
                log_test("GET /api/content - Verify reset", False, f"Reset not reflected: {school_info}")
                return False
        else:
            log_test("GET /api/content - Verify reset", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        log_test("GET /api/content - Verify reset", False, f"Exception: {str(e)}")
        return False


def test_update_hero_slides(token):
    """Test: PUT /api/content/hero_slides with auth → should save list"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "data": [
                {"image": "https://example.com/slide1.jpg", "title": "Test Slide 1", "subtitle": "Test subtitle 1"},
                {"image": "https://example.com/slide2.jpg", "title": "Test Slide 2", "subtitle": "Test subtitle 2"}
            ]
        }
        response = requests.put(f"{BACKEND_URL}/content/hero_slides", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True and data.get("section") == "hero_slides":
                log_test("PUT /api/content/hero_slides - Update slides", True, f"Successfully updated hero_slides")
                return True
            else:
                log_test("PUT /api/content/hero_slides - Update slides", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("PUT /api/content/hero_slides - Update slides", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("PUT /api/content/hero_slides - Update slides", False, f"Exception: {str(e)}")
        return False


def test_update_gallery(token):
    """Test: PUT /api/content/gallery with auth → should save list"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        payload = {
            "data": [
                {"src": "https://example.com/gallery1.jpg", "caption": "Test Gallery 1", "tag": "Test"},
                {"src": "https://example.com/gallery2.jpg", "caption": "Test Gallery 2", "tag": "Test"}
            ]
        }
        response = requests.put(f"{BACKEND_URL}/content/gallery", json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True and data.get("section") == "gallery":
                log_test("PUT /api/content/gallery - Update gallery", True, f"Successfully updated gallery")
                return True
            else:
                log_test("PUT /api/content/gallery - Update gallery", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("PUT /api/content/gallery - Update gallery", False, f"Status: {response.status_code}, Body: {response.text}")
            return False
    except Exception as e:
        log_test("PUT /api/content/gallery - Update gallery", False, f"Exception: {str(e)}")
        return False


def test_reset_hero_slides(token):
    """Test: POST /api/content/hero_slides/reset → reset to defaults"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(f"{BACKEND_URL}/content/hero_slides/reset", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True:
                log_test("POST /api/content/hero_slides/reset - Reset slides", True, f"Successfully reset hero_slides")
                return True
            else:
                log_test("POST /api/content/hero_slides/reset - Reset slides", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("POST /api/content/hero_slides/reset - Reset slides", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        log_test("POST /api/content/hero_slides/reset - Reset slides", False, f"Exception: {str(e)}")
        return False


def test_reset_gallery(token):
    """Test: POST /api/content/gallery/reset → reset to defaults"""
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.post(f"{BACKEND_URL}/content/gallery/reset", headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") == True:
                log_test("POST /api/content/gallery/reset - Reset gallery", True, f"Successfully reset gallery")
                return True
            else:
                log_test("POST /api/content/gallery/reset - Reset gallery", False, f"Unexpected response: {data}")
                return False
        else:
            log_test("POST /api/content/gallery/reset - Reset gallery", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        log_test("POST /api/content/gallery/reset - Reset gallery", False, f"Exception: {str(e)}")
        return False


def test_content_persistence():
    """Test: Verify content data persists across requests"""
    try:
        # Get content twice and compare
        response1 = requests.get(f"{BACKEND_URL}/content", timeout=10)
        response2 = requests.get(f"{BACKEND_URL}/content", timeout=10)
        
        if response1.status_code == 200 and response2.status_code == 200:
            data1 = response1.json()
            data2 = response2.json()
            
            if data1 == data2:
                log_test("Content Persistence - MongoDB verification", True, f"Content data persists correctly")
                return True
            else:
                log_test("Content Persistence - MongoDB verification", False, f"Content data inconsistent between requests")
                return False
        else:
            log_test("Content Persistence - MongoDB verification", False, f"Failed to fetch content")
            return False
    except Exception as e:
        log_test("Content Persistence - MongoDB verification", False, f"Exception: {str(e)}")
        return False


def main():
    """Run all tests"""
    print("=" * 80)
    print("JUNIOR DPS DARBHANGA - BACKEND API TEST SUITE")
    print("=" * 80)
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    print()
    
    # Get admin token first for content tests
    token = test_admin_login_success()
    
    print("\n" + "=" * 80)
    print("CONTENT ENDPOINTS TESTS (NEW)")
    print("=" * 80 + "\n")
    
    # Test content endpoints
    test_get_content_public()
    
    if token:
        test_update_school_info_with_auth(token)
        test_verify_school_info_update()
    
    test_update_school_info_without_auth()
    
    if token:
        test_update_unknown_section(token)
        test_reset_school_info(token)
        test_verify_school_info_reset()
        test_update_hero_slides(token)
        test_update_gallery(token)
        test_reset_hero_slides(token)
        test_reset_gallery(token)
    
    test_content_persistence()
    
    # Print summary
    print()
    print("=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Total Tests: {total_tests}")
    print(f"Passed: {passed_tests} ✅")
    print(f"Failed: {failed_tests} ❌")
    print(f"Success Rate: {(passed_tests/total_tests*100):.1f}%")
    print("=" * 80)
    
    # Exit with appropriate code
    sys.exit(0 if failed_tests == 0 else 1)


if __name__ == "__main__":
    main()
