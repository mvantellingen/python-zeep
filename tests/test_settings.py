import asyncio
import threading

import pytest

from zeep import settings as settings_module
from zeep.settings import Settings


def test_settings_set_context_raw_response():
    settings = Settings()

    assert settings.raw_response is False
    with settings(raw_response=True):
        assert settings.raw_response is True

        with settings():
            # Check that raw_response is not changed by default value
            assert settings.raw_response is True
    # Check that the original value returned
    assert settings.raw_response is False


def test_settings_set_context_with_exception():
    settings = Settings()

    assert settings.raw_response is False
    try:
        with settings(raw_response=True):
            assert settings.raw_response is True
            raise RuntimeError
    except RuntimeError:
        pass
    # Check that the original value returned
    assert settings.raw_response is False


def test_settings_nested_context_with_same_value():
    settings = Settings()

    with settings(strict=False):
        with settings(strict=False):
            assert settings.strict is False
        assert settings.strict is False
    assert settings.strict is True


def test_settings_assignment_after_context():
    settings = Settings()

    with settings(strict=False):
        pass
    settings.strict = False
    assert settings.strict is False


def test_settings_context_with_unknown_option():
    settings = Settings()

    with pytest.raises(AttributeError):
        with settings(strict=False, unknown=True):
            pass
    assert settings.strict is True


def test_settings_context_other_instance():
    settings, other = Settings(), Settings()

    with settings(strict=False):
        assert other.strict is True
        with other(raw_response=True):
            assert settings.raw_response is False
            assert settings.strict is False
        assert settings.strict is False


def test_settings_context_cleanup():
    settings = Settings()

    with settings(strict=False):
        pass
    assert not settings_module._overrides.get()


def test_settings_context_other_thread():
    settings = Settings()
    opened, checked = threading.Event(), threading.Event()

    def override():
        with settings(strict=False):
            opened.set()
            checked.wait(5)

    thread = threading.Thread(target=override)
    thread.start()
    try:
        assert opened.wait(5)
        assert settings.strict is True
    finally:
        checked.set()
        thread.join()


@pytest.mark.requests
@pytest.mark.asyncio
async def test_settings_context_overlapping_tasks():
    settings = Settings()
    a_opened, b_opened, a_closed = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def task_a():
        with settings(extra_http_headers={"Authorization": "A"}):
            a_opened.set()
            await b_opened.wait()
            assert settings.extra_http_headers == {"Authorization": "A"}
        a_closed.set()

    async def task_b():
        await a_opened.wait()
        assert settings.extra_http_headers is None
        with settings(extra_http_headers={"Authorization": "B"}):
            b_opened.set()
            await a_closed.wait()
            assert settings.extra_http_headers == {"Authorization": "B"}
        assert settings.extra_http_headers is None

    await asyncio.wait_for(asyncio.gather(task_a(), task_b()), 5)
    assert settings.extra_http_headers is None


@pytest.mark.requests
@pytest.mark.asyncio
async def test_settings_context_inherited_by_new_tasks():
    settings = Settings()

    async def get_strict():
        return settings.strict

    with settings(strict=False):
        assert await asyncio.gather(get_strict(), get_strict()) == [False, False]


@pytest.mark.requests
@pytest.mark.asyncio
async def test_settings_context_closed_in_other_task():
    settings = Settings()
    context = settings(strict=False)

    async def open_context():
        context.__enter__()

    async def close_context():
        with settings(raw_response=True):
            context.__exit__(None, None, None)
            assert settings.raw_response is True

    await asyncio.create_task(open_context())
    assert settings.strict is True
    await asyncio.create_task(close_context())
    assert settings.strict is True
