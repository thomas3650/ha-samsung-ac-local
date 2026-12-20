"""Tests for the Samsung AC Local coordinator."""

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.samsung_ac_local.api import (
    ACStatus,
    SamsungACConnectionError,
    SamsungACRequestError,
)
from custom_components.samsung_ac_local.const import LOGGER, FanMode, Power
from custom_components.samsung_ac_local.coordinator import (
    DEFAULT_POLL_INTERVAL,
    SamsungACCoordinator,
)

CUSTOM_POLL_INTERVAL = 60


@pytest.fixture
def coordinator(
    hass: HomeAssistant,
    mock_client: MagicMock,
) -> SamsungACCoordinator:
    """Return a SamsungACCoordinator with a mocked client."""
    return SamsungACCoordinator(hass, mock_client)


async def test_successful_update(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
    mock_client: MagicMock,
    mock_status: ACStatus,
) -> None:
    """Successful poll passes coordinator.data to get_status and returns status."""
    mock_executor = AsyncMock(return_value=mock_status)
    with patch.object(hass, "async_add_executor_job", mock_executor):
        result = await coordinator._async_update_data()

    mock_executor.assert_called_once_with(mock_client.get_status, None)
    assert result is mock_status
    assert result.current_temperature == mock_status.current_temperature
    assert result.target_temperature == mock_status.target_temperature

    # Subsequent poll passes previous coordinator.data to get_status.
    coordinator.data = mock_status
    mock_executor.reset_mock()
    with patch.object(hass, "async_add_executor_job", mock_executor):
        result = await coordinator._async_update_data()

    mock_executor.assert_called_once_with(mock_client.get_status, mock_status)
    assert result is mock_status


async def test_update_connection_error(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
) -> None:
    """SamsungACConnectionError raises UpdateFailed."""
    mock_executor = AsyncMock(
        side_effect=SamsungACConnectionError("Connection lost"),
    )
    with (
        patch.object(hass, "async_add_executor_job", mock_executor),
        pytest.raises(UpdateFailed, match="Error communicating with AC"),
    ):
        await coordinator._async_update_data()


async def test_update_request_error(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
) -> None:
    """SamsungACRequestError raises UpdateFailed."""
    mock_executor = AsyncMock(
        side_effect=SamsungACRequestError("Bad response"),
    )
    with (
        patch.object(hass, "async_add_executor_job", mock_executor),
        pytest.raises(UpdateFailed, match="Error communicating with AC"),
    ):
        await coordinator._async_update_data()


async def test_optimistic_update(
    coordinator: SamsungACCoordinator,
    mock_status: ACStatus,
) -> None:
    """async_update_optimistic replaces fields and notifies listeners."""
    coordinator.async_set_updated_data(mock_status)
    assert coordinator.data.target_temperature == mock_status.target_temperature
    assert coordinator.data.power is Power.ON

    coordinator.async_update_optimistic(target_temperature=25.0, power=Power.OFF)

    assert coordinator.data.target_temperature != mock_status.target_temperature
    assert coordinator.data.power is Power.OFF
    # Unchanged fields remain intact.
    assert coordinator.data.current_temperature == mock_status.current_temperature
    assert coordinator.data.fan_mode is FanMode.AUTO


async def test_default_poll_interval(
    coordinator: SamsungACCoordinator,
) -> None:
    """Coordinator uses the default poll interval."""
    assert coordinator.update_interval is not None
    assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL


async def test_custom_poll_interval(
    hass: HomeAssistant,
    mock_client: MagicMock,
) -> None:
    """Custom poll interval is applied."""
    coord = SamsungACCoordinator(hass, mock_client, poll_interval=CUSTOM_POLL_INTERVAL)

    assert coord.update_interval is not None
    assert coord.update_interval.total_seconds() == CUSTOM_POLL_INTERVAL


async def test_coordinator_name(
    coordinator: SamsungACCoordinator,
    mock_client: MagicMock,
) -> None:
    """Coordinator name includes the client host."""
    assert mock_client.host in coordinator.name


async def test_backoff_on_consecutive_failures_and_reset(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
    mock_status: ACStatus,
) -> None:
    """Consecutive failures exponentially back off up to 300s and reset on success."""
    expected_intervals = [60, 120, 240, 300, 300]
    failing_executor = AsyncMock(
        side_effect=SamsungACRequestError("No responses received"),
    )
    with patch.object(hass, "async_add_executor_job", failing_executor):
        for expected_seconds in expected_intervals:
            with pytest.raises(UpdateFailed, match="Error communicating with AC"):
                await coordinator._async_update_data()
            assert coordinator.update_interval is not None
            assert coordinator.update_interval.total_seconds() == expected_seconds

    succeeding_executor = AsyncMock(return_value=mock_status)
    with patch.object(hass, "async_add_executor_job", succeeding_executor):
        result = await coordinator._async_update_data()

    assert result is mock_status
    assert coordinator.update_interval is not None
    assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL


async def test_backoff_never_shortens_large_poll_interval(
    hass: HomeAssistant,
    mock_client: MagicMock,
) -> None:
    """A configured poll interval above MAX_BACKOFF_INTERVAL is not shortened."""
    large_interval = 600
    coord = SamsungACCoordinator(hass, mock_client, poll_interval=large_interval)
    failing_executor = AsyncMock(
        side_effect=SamsungACConnectionError("Connection lost"),
    )
    with (
        patch.object(hass, "async_add_executor_job", failing_executor),
        pytest.raises(UpdateFailed, match="Error communicating with AC"),
    ):
        await coord._async_update_data()

    assert coord.update_interval is not None
    assert coord.update_interval.total_seconds() == large_interval


async def test_single_transient_failure_keeps_previous_data_and_interval(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
    mock_status: ACStatus,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One transient poll failure keeps previous data, base interval, and logs DEBUG."""
    coordinator.data = mock_status
    failing_executor = AsyncMock(
        side_effect=SamsungACRequestError("No responses received"),
    )

    with (
        patch.object(hass, "async_add_executor_job", failing_executor),
        caplog.at_level(logging.DEBUG, logger=LOGGER.name),
    ):
        result = await coordinator._async_update_data()

    assert result is mock_status
    assert coordinator.update_interval is not None
    assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert [r for r in caplog.records if r.levelno == logging.DEBUG]


async def test_second_consecutive_failure_raises_update_failed_and_backs_off(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
    mock_status: ACStatus,
) -> None:
    """Second consecutive failure raises UpdateFailed and starts exponential backoff."""
    coordinator.data = mock_status
    failing_executor = AsyncMock(
        side_effect=SamsungACRequestError("No responses received"),
    )

    with patch.object(hass, "async_add_executor_job", failing_executor):
        # 1st failure: tolerated, keeps previous data and 30s interval.
        result = await coordinator._async_update_data()
        assert result is mock_status
        assert coordinator.update_interval is not None
        assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL

        # 2nd+ failures raise UpdateFailed and back off 60 -> 120 -> 240 -> 300.
        for expected_seconds in (60, 120, 240, 300):
            with pytest.raises(UpdateFailed, match="Error communicating with AC"):
                await coordinator._async_update_data()
            assert coordinator.update_interval is not None
            assert coordinator.update_interval.total_seconds() == expected_seconds

    # Recovery resets consecutive failure counter and restores 30s interval.
    succeeding_executor = AsyncMock(return_value=mock_status)
    with patch.object(hass, "async_add_executor_job", succeeding_executor):
        result = await coordinator._async_update_data()

    assert result is mock_status
    assert coordinator._consecutive_failures == 0
    assert coordinator.update_interval is not None
    assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL

    # After recovery, a fresh single transient failure is tolerated again.
    with patch.object(hass, "async_add_executor_job", failing_executor):
        result = await coordinator._async_update_data()
    assert result is mock_status
    assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL


async def test_initial_refresh_failure_raises_immediately(
    hass: HomeAssistant,
    coordinator: SamsungACCoordinator,
) -> None:
    """When coordinator.data is None, the very first failure raises UpdateFailed."""
    assert coordinator.data is None
    failing_executor = AsyncMock(
        side_effect=SamsungACRequestError("No responses received"),
    )

    with (
        patch.object(hass, "async_add_executor_job", failing_executor),
        pytest.raises(UpdateFailed, match="Error communicating with AC"),
    ):
        await coordinator._async_update_data()

    assert coordinator.update_interval is not None
    assert coordinator.update_interval.total_seconds() == DEFAULT_POLL_INTERVAL * 2
