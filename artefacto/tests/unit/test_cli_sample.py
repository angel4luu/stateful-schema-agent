"""`arnes sample` escribe la muestra y, si ya existe, comprueba que la nueva selección es idéntica
(T040: SC-005, US3-3).
"""

import json

from schema_agent import cli
from schema_agent.data import sample as sample_mod


def test_sample_writes_then_checks_and_fails_on_difference(tmp_path, monkeypatch, sparc_root, capsys):
    monkeypatch.setattr(sample_mod, "MUESTRAS", tmp_path / "resultados" / "muestras")
    args = ["sample", "--split", "train", "--n", "4", "--seed", "2026"]
    assert cli.main(args) == 0
    assert "escrita" in capsys.readouterr().out
    assert cli.main(args) == 0
    assert "idéntica" in capsys.readouterr().out
    path = tmp_path / "resultados" / "muestras" / "train_s2026_n4.json"
    data = json.loads(path.read_text())
    data["dialogues"].reverse()
    path.write_text(json.dumps(data))
    assert cli.main(args) == 2
    assert "no coincide" in capsys.readouterr().err
