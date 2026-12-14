"""Parallel theme writes (review fix): Claude makes tool calls in parallel, and the first
themes have no rows a row lock could hold. Real transactions, real threads."""

import threading

import pytest
from django.db import connection

from filaments import services
from filaments.models import Filament, Tag, Theme
from schemas import FilamentCreate

pytestmark = pytest.mark.django_db(transaction=True)

THREADS = 4


def _run_in_parallel(work) -> list[str]:
    failures: list[str] = []
    barrier = threading.Barrier(THREADS)

    def run(i):
        try:
            barrier.wait()
            work(i)
        except Exception as exc:  # any error is a failure of the test
            failures.append(f"{type(exc).__name__}: {exc}")
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(i,)) for i in range(THREADS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return failures


def test_parallel_first_themes_all_succeed():
    for _ in range(3):  # a race shows up in almost every round without the lock
        Theme.objects.all().delete()
        Tag.objects.all().delete()
        Filament.all_objects.all().delete()
        services.create_filament(
            FilamentCreate(title="N", body="B", tags=[f"t{i}" for i in range(THREADS)]),
            source=Filament.Source.CLAUDE,
        )

        failures = _run_in_parallel(lambda i: services.assign_theme([f"t{i}"], f"New {i}"))

        assert failures == []
        assert sorted(Theme.objects.values_list("slot", flat=True)) == list(range(THREADS))


def test_parallel_moves_into_and_out_of_one_theme():
    services.create_filament(
        FilamentCreate(title="N", body="B", tags=["a-tag", "b-tag", "c-tag", "d-tag"]),
        source=Filament.Source.CLAUDE,
    )
    services.assign_theme(["a-tag"], "Night")

    def work(i):
        if i == 0:
            services.assign_theme(["a-tag"], None, loose=True)  # empties Night
        else:
            services.assign_theme([("b-tag", "c-tag", "d-tag")[i - 1]], "Night")

    assert _run_in_parallel(work) == []
    night = set(Tag.objects.filter(theme__name="Night").values_list("name", flat=True))
    assert night == {"b-tag", "c-tag", "d-tag"}
