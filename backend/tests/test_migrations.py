from sqlalchemy import create_engine, inspect, text

from app.db.migrations import add_message_visualizations_column


def test_existing_message_table_gains_visualizations_column():
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE messages (id INTEGER PRIMARY KEY, content TEXT NOT NULL)"))
        connection.execute(text("INSERT INTO messages (content) VALUES ('Older answer')"))

    add_message_visualizations_column(engine)
    add_message_visualizations_column(engine)

    with engine.connect() as connection:
        assert "visualizations" in {column["name"] for column in inspect(connection).get_columns("messages")}
        assert connection.execute(text("SELECT content FROM messages WHERE id = 1")).scalar_one() == "Older answer"
