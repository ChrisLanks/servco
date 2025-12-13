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
    
    mock_session.get.return_value.__aenter__.return_value = mock_response_get
    mock_session.post.return_value.__aenter__.return_value = mock_response_post
    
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
    
    mock_session.get.return_value.__aenter__.return_value = mock_response_get
    mock_session.post.return_value.__aenter__.return_value = mock_response_post
    
    api = ServcoAPI("test@example.com", "wrongpass", mock_session)
    
    with pytest.raises(ServcoAuthenticationError):
        await api.login()


@pytest.mark.asyncio
async def test_login_network_error(mock_session):
    """Test login with network error."""
    mock_session.get.side_effect = ClientError("Network error")
    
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
    
    mock_session.get.return_value.__aenter__.return_value = mock_response
    
    result = await api.get_tank_data()
    
    assert "tanks" in result
    mock_session.get.assert_called_once()


@pytest.mark.asyncio
async def test_get_tank_data_session_expired(mock_session):
    """Test getting tank data when session expires."""
    api = ServcoAPI("test@example.com", "testpass", mock_session)
    
    # First request returns 302 (redirect to login)
    mock_response_redirect = AsyncMock()
    mock_response_redirect.status = 302
    
    # After login, second request succeeds
    mock_response_success = AsyncMock()
    mock_response_success.status = 200
    mock_response_success.cookies = MagicMock()
    mock_response_success.text = AsyncMock(
        return_value="<html><body>Oil Tank\n275 gal.\n93%</body></html>"
    )
    
    # Mock login
    mock_response_get = AsyncMock()
    mock_response_get.status = 200
    mock_response_get.cookies = MagicMock()
    mock_response_get.text = AsyncMock(
        return_value='<input name="__RequestVerificationToken" value="test-token">'
    )
    
    mock_response_post = AsyncMock()
    mock_response_post.status = 302
    mock_response_post.headers = {"Location": "/"}
    mock_response_post.cookies = MagicMock()
    
    mock_session.get.side_effect = [
        mock_response_redirect.__aenter__.return_value,
        mock_response_get.__aenter__.return_value,
        mock_response_success.__aenter__.return_value,
    ]
    mock_session.post.return_value.__aenter__.return_value = mock_response_post
    
    result = await api.get_tank_data()
    
    assert "tanks" in result

