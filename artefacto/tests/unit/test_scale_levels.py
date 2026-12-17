"""T003 (005, R1): niveles de ampliación y resolución de la raíz de datos."""

from enum import StrEnum

import pytest

from schema_agent.data.sparc import DEFAULT_ROOT
from schema_agent.paths import ARTEFACTO
from schema_agent.scale.levels import Level, data_root, total_tables


class TestLevel:
    def test_is_strenum_with_four_values(self):
        assert issubclass(Level, StrEnum)
        assert [lv.value for lv in Level] == ["original", "n20", "n50", "n100"]

    @pytest.mark.parametrize(("level", "total"), [(Level.n20, 20), (Level.n50, 50), (Level.n100, 100)])
    def test_total_tables(self, level, total):
        assert total_tables(level) == total

    def test_original_has_no_total(self):
        assert total_tables(Level.original) is None

    def test_data_root_original_is_sparc_copy(self):
        assert data_root(Level.original) == DEFAULT_ROOT

    def test_data_root_enlarged(self):
        assert data_root(Level.n100) == ARTEFACTO.parent / "datos_externos" / "sparc_ampliado" / "n100"

    def test_unknown_level_is_error(self):
        with pytest.raises(ValueError):
            Level("n30")
        with pytest.raises(ValueError):
            data_root("n30")
