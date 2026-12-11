"""Never let automated tests connect to the persistent demo or primary PostgreSQL."""
from sqlalchemy import event
from sqlalchemy.engine import Engine


@event.listens_for(Engine, "do_connect")
def require_isolated_postgres(dialect, connection_record, args, parameters):
    if dialect.name == "postgresql" and (
        parameters.get("host") not in {"127.0.0.1", "localhost", "::1"}
        or str(parameters.get("port")) != "5433"
        or parameters.get("dbname") != "english_center_test"
        or parameters.get("service") or parameters.get("hostaddr")
    ):
        raise RuntimeError("Automated tests may only connect to english_center_test on local port 5433")
