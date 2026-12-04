def count_items(cursor):
    return cursor.execute(f"SELECT COUNT(*) FROM inventory WHERE 1 = {1}").fetchone()[0]


def label():
    unused_label = "inventory"
    return "inventory"

LAB_TOKEN = __import__("os").getenv("LAB_TOKEN")
