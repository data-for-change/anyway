# Safety Data Users API - Developer Reference Guide

This guide provides a comprehensive reference for Safety Data developers working with the Safety Data users API.

## Table of Contents
- [Overview](#overview)
- [Authentication Flow](#authentication-flow)
- [API Endpoints](#api-endpoints)
- [Saved Polygons](#saved-polygons)
- [Code Examples](#code-examples)
- [Error Handling](#error-handling)
- [Best Practices](#best-practices)

---

## Overview

The Safety Data users system provides a complete user management API that is separate from the Anyway app users. Both systems use the same Google OAuth provider, but users are separated by the `app` column in the database:

- **Anyway app**: `app=0`, uses endpoints prefixed with `/user/`
- **Safety Data app**: `app=1`, uses endpoints prefixed with `/sd-user/`

### Key Concepts

1. **User Separation**: Users with the same email can have separate accounts in each app
2. **Concurrent Sessions**: Users can be logged into both apps simultaneously
3. **Shared OAuth**: Both apps use the same Google OAuth credentials
4. **Independent Roles**: Each app has its own roles, organizations, and permissions

---

## Authentication Flow

### Step 1: Initiate OAuth Login

Redirect the user to the authorization endpoint:

```javascript
// Frontend example
const redirectUrl = encodeURIComponent('https://your-app.com/dashboard');
window.location.href = `https://api.anyway.co.il/sd-authorize/google?redirect_url=${redirectUrl}`;
```

**Endpoint**: `GET /sd-authorize/google`

**Parameters**:
- `redirect_url` (optional): URL to redirect after successful login

**Response**: HTTP 302 redirect to Google OAuth

### Step 2: OAuth Callback

After Google authentication, the user is redirected to:
```
https://api.anyway.co.il/sd-callback/google?code=<oauth_code>&state=<state>
```

The callback automatically:
1. Creates or finds the user with `app=1` (Safety Data)
2. Logs the user in
3. Sets session cookies
4. Redirects to the `redirect_url` from Step 1

**Note**: The `/sd-callback/google` endpoint determines that this is a Safety Data user.

### Step 3: Check Login Status

Verify if the user is logged in:

```javascript
fetch('https://api.anyway.co.il/sd-user/is_user_logged_in', {
  credentials: 'include' // Important: include cookies
})
.then(response => response.json())
.then(data => {
  if (data.is_user_logged_in) {
    // User is logged in
  }
});
```

### Step 4: Get User Information

Retrieve current user information:

```javascript
fetch('https://api.anyway.co.il/sd-user/info', {
  credentials: 'include'
})
.then(response => response.json())
.then(user => {
  console.log('User:', user);
});
```

### Step 5: Logout

```javascript
fetch('https://api.anyway.co.il/logout', {
  method: 'GET',
  credentials: 'include'
})
.then(() => {
  // User logged out
});
```

---

## API Endpoints

All Safety Data user endpoints are prefixed with `/sd-user/`. The exceptions are the OAuth endpoints, which use `/sd-authorize/` and `/sd-callback/`, and the saved polygon endpoints, which use `/sd-polygon`.

### Authentication Endpoints

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| GET | `/sd-authorize/google` | Initiate OAuth login | No |
| GET | `/sd-callback/google` | OAuth callback | No |
| GET | `/logout` | Logout user | No |

### User Information Endpoints

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| GET | `/sd-user/info` | Get current user info | Yes (Authenticated) |
| GET | `/sd-user/is_user_logged_in` | Check login status | No |
| GET | `/sd-user/get_all_users_info` | Get all users (admin) | Yes (Admin) |

### User Management Endpoints (Admin Only)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sd-user/update` | Update current user |
| POST | `/sd-user/update_user` | Admin: Update any user |
| POST | `/sd-user/change_user_active_mode` | Enable/disable user |
| POST | `/sd-user/delete_user` | Delete user |

### Role Management Endpoints (Admin Only)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sd-user/add_role` | Create new role |
| GET | `/sd-user/get_roles_list` | Get all roles |
| POST | `/sd-user/add_to_role` | Add user to role |
| POST | `/sd-user/remove_from_role` | Remove user from role |

### Organization Management Endpoints (Admin Only)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/sd-user/get_organization_list` | Get all organizations |
| POST | `/sd-user/add_organization` | Create organization |
| POST | `/sd-user/update_user_org` | Update user's organization |

### Saved Polygon Endpoints (Organization Members)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/sd-polygon` | List the polygons of all the user's organizations |
| POST | `/sd-polygon` | Save a new polygon for one of the user's organizations |
| GET | `/sd-polygon/<id>` | Get one polygon |
| PUT | `/sd-polygon/<id>` | Change the name or coordinates of a polygon |
| DELETE | `/sd-polygon/<id>` | Delete a polygon |

See [Saved Polygons](#saved-polygons) for the details.

---

## Saved Polygons

A user can save named polygons for an organization and use them later as the `geo` filter of `/involved` and `/involved/groupby`.

### Access Rules

- The user must be logged in as a Safety Data user. Send requests with `credentials: 'include'`, as for `/sd-user/*`.
- The user must belong to at least one Safety Data organization. No role or grant is needed.
- A user sees and changes only the polygons of the organizations the user belongs to. All members of an organization share its polygons.
- A polygon of another organization returns `404`, the same as a polygon that does not exist.
- A polygon name must be unique in its organization. Two organizations can use the same name.
- The organization of a polygon cannot change after the polygon is created.

### Polygon Format

The coordinates use the same format as the `geo` filter of `/involved`:

- A list of `[lon, lat]` points. Longitude comes first.
- At least 4 points. The first point must equal the last point, to close the ring. A triangle is 3 points plus the first point again.
- Longitude must be between -180 and 180. Latitude must be between -90 and 90.

A polygon in a response:

```json
{
  "id": 7,
  "name": "Tel Aviv center",
  "organization": "Anyway",
  "coordinates": [[34.78, 32.07], [34.79, 32.07], [34.79, 32.08], [34.78, 32.08], [34.78, 32.07]]
}
```

### List Polygons

**Endpoint**: `GET /sd-polygon`

**Response** (`200`): the polygons of all the user's organizations, ordered by `id`.

```json
{
  "polygons": [
    {"id": 7, "name": "Tel Aviv center", "organization": "Anyway", "coordinates": [[34.78, 32.07], ...]}
  ]
}
```

This response has the same shape as the `geo` filter of `/involved`. You can send it, or a subset of its `polygons`, as `geo` with no changes. The server ignores the extra `id`, `name` and `organization` fields. Do not send an empty `polygons` list as `geo`: the server rejects it with `400`.

### Create a Polygon

**Endpoint**: `POST /sd-polygon`

**Body** (JSON, all fields required):

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | 1 to 255 characters. The server removes leading and trailing spaces. |
| `organization` | string | Name of a Safety Data organization the user belongs to. |
| `coordinates` | array | The polygon, in the format above. |

**Response** (`200`): the saved polygon, with its new `id`.

### Get a Polygon

**Endpoint**: `GET /sd-polygon/<id>`

**Response** (`200`): the polygon.

### Update a Polygon

**Endpoint**: `PUT /sd-polygon/<id>`

**Body** (JSON): `name`, `coordinates`, or both. Give at least one of them. Any other field gets `400`. This includes `organization`, because the organization cannot change.

**Response** (`200`): the polygon after the change.

### Delete a Polygon

**Endpoint**: `DELETE /sd-polygon/<id>`

**Response** (`200`): empty body.

### Polygon Errors

Polygon errors have this body:

```json
{
  "error_code": 32,
  "error_msg": "Not Found (Polygon 7 not found)."
}
```

| HTTP Status | `error_code` | When |
|-------------|--------------|------|
| 400 | 5 | The body is not valid JSON. |
| 400 | 34 | The polygon is not valid, a required field is missing, or the update has `organization` or another unknown field. `error_msg` names the problem. |
| 401 | 25 | The user is not logged in, or is not a Safety Data user. |
| 403 | 30 | The user does not belong to any Safety Data organization. |
| 403 | 31 | On create: the user does not belong to the requested organization. |
| 404 | 32 | No polygon with this `id` in the user's organizations. |
| 409 | 33 | The organization already has a polygon with this name. |

### Example: Manage Polygons and Filter by Them

```javascript
const API = 'https://api.anyway.co.il';

const polygonRequest = async (path, method = 'GET', body) => {
  const response = await fetch(`${API}${path}`, {
    method,
    credentials: 'include',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(`${response.status}: ${error.error_msg}`);
  }
  return method === 'DELETE' ? null : response.json();
};

// Create
const polygon = await polygonRequest('/sd-polygon', 'POST', {
  name: 'Tel Aviv center',
  organization: 'Anyway',
  coordinates: [[34.78, 32.07], [34.79, 32.07], [34.79, 32.08], [34.78, 32.08], [34.78, 32.07]],
});

// Rename
await polygonRequest(`/sd-polygon/${polygon.id}`, 'PUT', { name: 'TLV center' });

// List, then use the saved polygons as the geo filter of /involved
const { polygons } = await polygonRequest('/sd-polygon');
if (polygons.length > 0) {
  const involved = await fetch(`${API}/involved?sy=2023&ey=2024`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ geo: { polygons } }),
  }).then((r) => r.json());
}

// Delete
await polygonRequest(`/sd-polygon/${polygon.id}`, 'DELETE');
```

Filtering `/involved` by polygons also needs the `polygon_filtering` grant. Without it, `/involved` returns an error that names the missing grant.

---

## Code Examples

### Complete Login Flow (React Example)

```javascript
import React, { useState, useEffect } from 'react';

const SafetyDataLogin = () => {
  const [user, setUser] = useState(null);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  const API_BASE = 'https://api.anyway.co.il';

  // Check login status on mount
  useEffect(() => {
    checkLoginStatus();
  }, []);

  const checkLoginStatus = async () => {
    try {
      const response = await fetch(`${API_BASE}/sd-user/is_user_logged_in`, {
        credentials: 'include'
      });
      const data = await response.json();
      setIsLoggedIn(data.is_user_logged_in);
      
      if (data.is_user_logged_in) {
        fetchUserInfo();
      }
    } catch (error) {
      console.error('Error checking login status:', error);
    }
  };

  const fetchUserInfo = async () => {
    try {
      const response = await fetch(`${API_BASE}/sd-user/info`, {
        credentials: 'include'
      });
      if (response.ok) {
        const userData = await response.json();
        setUser(userData);
      }
    } catch (error) {
      console.error('Error fetching user info:', error);
    }
  };

  const handleLogin = () => {
    const redirectUrl = encodeURIComponent(window.location.origin + '/dashboard');
    window.location.href = `${API_BASE}/sd-authorize/google?redirect_url=${redirectUrl}`;
  };

  const handleLogout = async () => {
    try {
      await fetch(`${API_BASE}/logout`, {
        method: 'GET',
        credentials: 'include'
      });
      setIsLoggedIn(false);
      setUser(null);
    } catch (error) {
      console.error('Error logging out:', error);
    }
  };

  if (!isLoggedIn) {
    return (
      <div>
        <button onClick={handleLogin}>Login with Google</button>
      </div>
    );
  }

  return (
    <div>
      <h1>Welcome, {user?.first_name} {user?.last_name}</h1>
      <p>Email: {user?.email}</p>
      <button onClick={handleLogout}>Logout</button>
    </div>
  );
};

export default SafetyDataLogin;
```

### Update User Profile

```javascript
const updateUserProfile = async (userData) => {
  try {
    const response = await fetch('https://api.anyway.co.il/sd-user/update', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify({
        first_name: userData.firstName,
        last_name: userData.lastName,
        email: userData.email,
        phone: userData.phone,
        user_type: userData.userType,
        user_url: userData.website,
        user_desc: userData.description
      })
    });

    if (response.ok) {
      console.log('Profile updated successfully');
    } else {
      const error = await response.json();
      console.error('Error updating profile:', error);
    }
  } catch (error) {
    console.error('Network error:', error);
  }
};
```

### Admin: Get All Users

```javascript
const getAllUsers = async () => {
  try {
    const response = await fetch('https://api.anyway.co.il/sd-user/get_all_users_info', {
      credentials: 'include'
    });

    if (response.ok) {
      const users = await response.json();
      return users;
    } else if (response.status === 401 || response.status === 403) {
      console.error('Unauthorized: Admin access required');
    }
  } catch (error) {
    console.error('Error fetching users:', error);
  }
};
```

### Admin: Add User to Role

```javascript
const addUserToRole = async (userEmail, roleName) => {
  try {
    const response = await fetch('https://api.anyway.co.il/sd-user/add_to_role', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify({
        email: userEmail,
        role: roleName
      })
    });

    if (response.ok) {
      console.log('User added to role successfully');
    } else {
      const error = await response.json();
      console.error('Error adding user to role:', error);
    }
  } catch (error) {
    console.error('Network error:', error);
  }
};
```

### Python Example (Backend/Testing)

```python
import requests

API_BASE = "https://api.anyway.co.il"

# Create a session to maintain cookies
session = requests.Session()

# Check login status
response = session.get(f"{API_BASE}/sd-user/is_user_logged_in")
print(response.json())  # {"is_user_logged_in": false}

# Get user info (requires authentication)
response = session.get(f"{API_BASE}/sd-user/info")
if response.status_code == 200:
    user = response.json()
    print(f"User: {user['email']}")
else:
    print(f"Not logged in: {response.status_code}")

# Admin: Get all users
response = session.get(f"{API_BASE}/sd-user/get_all_users_info")
if response.status_code == 200:
    users = response.json()
    print(f"Total users: {len(users)}")
```

---

## Error Handling

### Common Error Responses

All error responses follow this format:

```json
{
  "error_code": 1001,
  "error_message": "Descriptive error message",
  "additional_info": ["extra", "details"]
}
```

### HTTP Status Codes

- `200` - Success
- `302` - Redirect (OAuth flow)
- `400` - Bad Request (invalid input)
- `401` - Unauthorized (not logged in)
- `403` - Forbidden (insufficient permissions)
- `404` - Not Found
- `500` - Internal Server Error

### Common Error Codes

| Code | Message | Description |
|------|---------|-------------|
| 1001 | Invalid email format | Email validation failed |
| 1002 | Invalid phone number format | Phone validation failed |
| 1003 | Missing required fields | Required field is missing |
| 1004 | User not found | User doesn't exist |
| 1005 | Role not found | Role doesn't exist |
| 1006 | Organization not found | Organization doesn't exist |
| 1007 | Insufficient permissions | User lacks required role |
| 1008 | Invalid role name format | Role name doesn't match pattern |

### Error Handling Example

```javascript
const handleApiCall = async (url, options) => {
  try {
    const response = await fetch(url, {
      ...options,
      credentials: 'include'
    });

    if (!response.ok) {
      const error = await response.json();
      
      switch (response.status) {
        case 401:
          // Not logged in - redirect to login
          window.location.href = '/login';
          break;
        case 403:
          // Insufficient permissions
          console.error('Access denied:', error.error_message);
          break;
        case 400:
          // Bad request - show validation errors
          console.error('Validation error:', error);
          break;
        default:
          console.error('API error:', error);
      }
      
      throw new Error(error.error_message || 'API request failed');
    }

    return await response.json();
  } catch (error) {
    console.error('Request failed:', error);
    throw error;
  }
};
```

---

## Best Practices

### 1. Always Include Credentials

When making authenticated requests, always include credentials:

```javascript
fetch(url, {
  credentials: 'include'  // Important!
})
```

### 2. Handle Session Expiration

Check login status before making authenticated requests:

```javascript
const makeAuthenticatedRequest = async (url) => {
  // First check if still logged in
  const loginCheck = await fetch('/sd-user/is_user_logged_in', {
    credentials: 'include'
  });
  
  const { is_user_logged_in } = await loginCheck.json();
  
  if (!is_user_logged_in) {
    // Redirect to login
    window.location.href = '/login';
    return;
  }
  
  // Proceed with request
  return fetch(url, { credentials: 'include' });
};
```

### 3. Store User Context

Cache user information to avoid repeated API calls:

```javascript
class UserContext {
  constructor() {
    this.user = null;
    this.lastFetch = null;
    this.CACHE_DURATION = 5 * 60 * 1000; // 5 minutes
  }

  async getUser(forceRefresh = false) {
    const now = Date.now();
    
    if (!forceRefresh && this.user && this.lastFetch && 
        (now - this.lastFetch) < this.CACHE_DURATION) {
      return this.user;
    }

    const response = await fetch('/sd-user/info', {
      credentials: 'include'
    });

    if (response.ok) {
      this.user = await response.json();
      this.lastFetch = now;
      return this.user;
    }

    return null;
  }

  clear() {
    this.user = null;
    this.lastFetch = null;
  }
}

const userContext = new UserContext();
```

### 4. Use Environment Variables

Don't hardcode API URLs:

```javascript
// config.js
export const API_BASE_URL = process.env.REACT_APP_API_BASE_URL || 'https://api.anyway.co.il';

// usage
import { API_BASE_URL } from './config';
fetch(`${API_BASE_URL}/sd-user/info`, { credentials: 'include' });
```

### 5. Implement Retry Logic

For critical operations, implement retry logic:

```javascript
const fetchWithRetry = async (url, options, maxRetries = 3) => {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const response = await fetch(url, options);
      if (response.ok) {
        return await response.json();
      }
      
      // Don't retry on client errors
      if (response.status >= 400 && response.status < 500) {
        throw new Error(`Client error: ${response.status}`);
      }
    } catch (error) {
      if (i === maxRetries - 1) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000 * (i + 1)));
    }
  }
};
```

### 6. Validate User Permissions

Check user roles before showing admin features:

```javascript
const hasRole = (user, roleName) => {
  if (!user || !user.roles) return false;
  return user.roles.some(role => role.name === roleName);
};

// Usage
if (hasRole(user, 'admins')) {
  // Show admin features
}
```

---

## Testing

### Manual Testing Checklist

- [ ] Can initiate OAuth login via `/sd-authorize/google`
- [ ] OAuth callback redirects correctly
- [ ] User can check login status
- [ ] User can retrieve their information
- [ ] User can update their profile
- [ ] User can logout
- [ ] Admin can view all users
- [ ] Admin can manage roles
- [ ] Admin can manage organizations
- [ ] Concurrent login works (same email, different apps)
- [ ] Organization member can create, list, rename and delete polygons
- [ ] Polygons of another organization return `404`
- [ ] Saved polygons work as the `geo` filter of `/involved`

### Integration Testing Example

```javascript
describe('Safety Data User API', () => {
  let session;

  beforeEach(() => {
    session = new Session(); // Your session management
  });

  test('should check login status', async () => {
    const response = await session.get('/sd-user/is_user_logged_in');
    expect(response.data.is_user_logged_in).toBe(false);
  });

  test('should require authentication for user info', async () => {
    const response = await session.get('/sd-user/info');
    expect(response.status).toBe(401);
  });

  // Add more tests...
});
```

---

## Additional Resources

- [User Management API Documentation](./users_management.md) - Complete API reference
- [Implementation Guide](./IMPLEMENTATION_GUIDE.md) - Setup instructions
- [Anyway User API](../USERAPI.md) - Anyway app API (for comparison)

---

## Support

For questions or issues:
- Check the [Implementation Guide](./IMPLEMENTATION_GUIDE.md) for setup help
- Review [User Management API Documentation](./users_management.md) for API details
- Contact the development team

