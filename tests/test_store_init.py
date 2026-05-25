from juku.store import Store


def test_init_creates_tables(tmp_path):
    db_path = tmp_path / "state.db"
    store = Store(db_path)
    store.init_schema()
    names = store.table_names()
    assert {"courses", "concepts", "concept_state"} <= set(names)
    store.close()


def test_init_schema_is_idempotent(tmp_path):
    db_path = tmp_path / "state.db"
    store = Store(db_path)
    store.init_schema()
    store.init_schema()
    assert {"courses", "concepts", "concept_state"} <= set(store.table_names())
    store.close()
