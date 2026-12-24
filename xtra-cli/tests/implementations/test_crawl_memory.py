from __future__ import annotations

from implementations.crawl_memory import memory_text

MIB = 1024 * 1024


def test_a_reading_is_the_memory_now_and_the_peak(tmp_path) -> None:
    (tmp_path / "memory.current").write_text(f"{242 * MIB}\n")
    (tmp_path / "memory.peak").write_text(f"{255 * MIB}\n")
    assert memory_text(tmp_path) == "242Mi (peak 255Mi)"


def test_an_older_kernel_has_no_peak(tmp_path) -> None:
    (tmp_path / "memory.current").write_text(str(MIB))
    assert memory_text(tmp_path) == "1Mi (peak unknown)"


def test_a_file_without_a_number_is_unknown(tmp_path) -> None:
    (tmp_path / "memory.current").write_text("max\n")
    assert memory_text(tmp_path) == "unknown (peak unknown)"


def test_a_machine_without_cgroups_is_unknown(tmp_path) -> None:
    assert memory_text(tmp_path / "missing") == "unknown (peak unknown)"
