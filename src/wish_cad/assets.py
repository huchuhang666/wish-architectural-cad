"""The small, offline asset catalog included in the Python package."""

from pathlib import Path

DIRECTORY = Path(__file__).with_name("data")
FURNITURE = {
    "ph:Shelf_01": ("Shelf_01.skp", "木书架", (1003, 257, 2080)),
    "ph:round_wooden_table_01": ("round_wooden_table_01.skp", "圆阅读桌", (1399, 1399, 1005)),
    "ph:wooden_stool_01": ("wooden_stool_01.skp", "木凳", (425, 442, 437)),
}
FLOOR = ("WoodFloor066A.jpg", "#C8A680", (2000, 2000))
TEXTURES = {"wood_floor_light": FLOOR, "acg:WoodFloor066A": FLOOR}
