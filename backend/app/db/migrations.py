from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def add_message_visualizations_column(engine: Engine) -> None:
    """Upgrade databases created by the first classroom step."""
    with engine.begin() as connection:
        columns = {column["name"] for column in inspect(connection).get_columns("messages")}
        if "visualizations" not in columns:
            connection.execute(text("ALTER TABLE messages ADD COLUMN visualizations JSON"))
