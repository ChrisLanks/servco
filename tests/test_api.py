"""Tests for API client."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp import ClientError

from custom_components.servco.api import (
    ServcoAPI,
    ServcoAPIError,
    ServcoAuthenticationError,
)


@pytest.fixture
def mock_session():
    """Create a mock aiohttp session."""
    session = AsyncMock()
    session.cookie_jar = MagicMock()
    return session


@pytest.mark.asyncio
async def test_login_success(mock_session):
    """Test successful login."""
    # Mock the GET request for login page
    mock_response_get = AsyncMock()
    mock_response_get.status = 200
    mock_response_get.cookies = MagicMock()
    mock_response_get.text = AsyncMock(
        return_value='<input name="__RequestVerificationToken" value="test-token">'
    )

    # Mock the POST request for login
    mock_response_post = AsyncMock()
    mock_response_post.status = 302
    mock_response_post.headers = {"Location": "/"}
    mock_response_post.cookies = MagicMock()

    # Set up async context managers
    # aiohttp.ClientSession.get() returns an async context manager, not a coroutine
    mock_get_context = MagicMock()
    mock_get_context.__aenter__ = AsyncMock(return_value=mock_response_get)
    mock_get_context.__aexit__ = AsyncMock(return_value=False)
    # Make get() return the context manager directly (not a coroutine)
    mock_session.get = MagicMock(return_value=mock_get_context)

    mock_post_context = MagicMock()
    mock_post_context.__aenter__ = AsyncMock(return_value=mock_response_post)
    mock_post_context.__aexit__ = AsyncMock(return_value=False)
    mock_session.post = MagicMock(return_value=mock_post_context)

    api = ServcoAPI("test@example.com", "testpass", mock_session)
    result = await api.login()

    assert result is True
    mock_session.get.assert_called_once()
    mock_session.post.assert_called_once()


@pytest.mark.asyncio
async def test_login_failure_invalid_credentials(mock_session):
    """Test login failure with invalid credentials."""
    mock_response_get = AsyncMock()
    mock_response_get.status = 200
    mock_response_get.cookies = MagicMock()
    mock_response_get.text = AsyncMock(
        return_value='<input name="__RequestVerificationToken" value="test-token">'
    )

    mock_response_post = AsyncMock()
    mock_response_post.status = 200
    mock_response_post.text = AsyncMock(return_value="Log In")

    # Set up async context managers
    # aiohttp.ClientSession.get() returns an async context manager, not a coroutine
    mock_get_context = MagicMock()
    mock_get_context.__aenter__ = AsyncMock(return_value=mock_response_get)
    mock_get_context.__aexit__ = AsyncMock(return_value=False)
    # Make get() return the context manager directly (not a coroutine)
    mock_session.get = MagicMock(return_value=mock_get_context)

    mock_post_context = MagicMock()
    mock_post_context.__aenter__ = AsyncMock(return_value=mock_response_post)
    mock_post_context.__aexit__ = AsyncMock(return_value=False)
    mock_session.post = MagicMock(return_value=mock_post_context)

    api = ServcoAPI("test@example.com", "wrongpass", mock_session)

    with pytest.raises(ServcoAuthenticationError):
        await api.login()


@pytest.mark.asyncio
async def test_login_network_error(mock_session):
    """Test login with network error."""
    # Make get() raise ClientError directly
    mock_session.get = MagicMock(side_effect=ClientError("Network error"))

    api = ServcoAPI("test@example.com", "testpass", mock_session)

    with pytest.raises(ServcoAPIError):
        await api.login()


@pytest.mark.asyncio
async def test_get_tank_data_with_cookies(mock_session):
    """Test getting tank data using cookies."""
    cookies = {".AspNet.ApplicationCookie": "test-cookie"}
    api = ServcoAPI(None, None, mock_session, cookies=cookies)

    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.cookies = MagicMock()
    mock_response.text = AsyncMock(
        return_value="<html><body>Oil Tank\n275 gal.\n93%\nApproximately 231 gallons</body></html>"
    )

    # Set up async context manager
    mock_get_context = MagicMock()
    mock_get_context.__aenter__ = AsyncMock(return_value=mock_response)
    mock_get_context.__aexit__ = AsyncMock(return_value=False)
    mock_session.get = MagicMock(return_value=mock_get_context)

    result = await api.get_tank_data()

    assert "tanks" in result
    mock_session.get.assert_called_once()


@pytest.mark.asyncio
async def test_get_tank_data_session_expired(mock_session):
    """Test getting tank data when session expires."""
    # Add a fake auth cookie so get_tank_data() doesn't call login() initially
    # Create a mock cookie object
    mock_cookie = MagicMock()
    mock_cookie.key = ".AspNet.ApplicationCookie"
    mock_cookie.value = "fake-cookie"

    # Make cookie_jar iterable and return the mock cookie
    # This makes get_tank_data() think we have a cookie, so it won't call login() initially
    mock_session.cookie_jar.__iter__ = MagicMock(return_value=iter([mock_cookie]))

    # Create API with email/password (not cookies), so _use_cookies is False
    # This means get_tank_data() will check for auth cookie before making request
    api = ServcoAPI("test@example.com", "testpass", mock_session, cookies=None)

    # First request returns 302 (redirect to login - session expired)
    mock_response_redirect = AsyncMock()
    mock_response_redirect.status = 302
    mock_response_redirect.headers = {"Location": "/Account/Login"}

    # After login, second request succeeds
    mock_response_success = AsyncMock()
    mock_response_success.status = 200
    mock_response_success.cookies = MagicMock()
    mock_response_success.text = AsyncMock(
        return_value="<html><body>Oil Tank\n275 gal.\n93%</body></html>"
    )

    # Mock login response - must be a fresh instance to avoid conflicts
    # The HTML format must match test_login_success exactly
    mock_response_login = AsyncMock()
    mock_response_login.status = 200
    mock_response_login.cookies = MagicMock()
    # Use AsyncMock exactly like test_login_success - this format works there
    mock_response_login.text = AsyncMock(
        return_value='<input name="__RequestVerificationToken" value="test-token">'
    )

    mock_response_post = AsyncMock()
    mock_response_post.status = 302
    mock_response_post.headers = {"Location": "/"}
    mock_response_post.cookies = MagicMock()

    # Set up async context managers for multiple get calls
    # Order: 1) get_tank_data() gets 302, 2) login() gets login page (200), 3) get_tank_data() retry gets success (200)
    mock_get_context_redirect = MagicMock()
    mock_get_context_redirect.__aenter__ = AsyncMock(
        return_value=mock_response_redirect
    )
    mock_get_context_redirect.__aexit__ = AsyncMock(return_value=False)

    mock_get_context_login = MagicMock()
    mock_get_context_login.__aenter__ = AsyncMock(return_value=mock_response_login)
    mock_get_context_login.__aexit__ = AsyncMock(return_value=False)

    mock_get_context_success = MagicMock()
    mock_get_context_success.__aenter__ = AsyncMock(return_value=mock_response_success)
    mock_get_context_success.__aexit__ = AsyncMock(return_value=False)

    # The order matters for GET requests:
    # 1. get_tank_data() -> GET /Tank -> 302 redirect (mock_get_context_redirect)
    # 2. login() -> GET /Account/Login -> login page HTML (mock_get_context_login)
    # 3. get_tank_data() retry -> GET /Tank -> tank data HTML (mock_get_context_success)
    # The POST request in login() uses mock_session.post, which is separate
    # CRITICAL: The side_effect list must match the exact order of GET requests
    mock_session.get = MagicMock(
        side_effect=[
            mock_get_context_redirect,  # 1. First get_tank_data() -> GET /Tank -> 302
            mock_get_context_login,  # 2. login() -> GET /Account/Login -> login page
            mock_get_context_success,  # 3. Second get_tank_data() -> GET /Tank -> success
        ]
    )

    mock_post_context = MagicMock()
    mock_post_context.__aenter__ = AsyncMock(return_value=mock_response_post)
    mock_post_context.__aexit__ = AsyncMock(return_value=False)
    mock_session.post = MagicMock(return_value=mock_post_context)

    result = await api.get_tank_data()

    assert "tanks" in result
