def test_paquete_importa():
    import schema_agent

    assert schema_agent.__doc__


def test_sparc_presente(sparc_root):
    assert (sparc_root / "tables.json").is_file()
