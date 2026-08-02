from pathlib import Path
import json

from PIL import Image, ImageDraw


def create_transparent_gif(path: Path) -> Path:
    frames: list[Image.Image] = []
    for index, x in enumerate((2, 8, 14)):
        frame = Image.new("RGBA", (24, 32), (0, 0, 0, 0))
        draw = ImageDraw.Draw(frame)
        draw.rectangle((x, 8, x + 7, 27), fill=(255, 64 + index * 32, 160, 255))
        frames.append(frame)

    frames[0].save(
        path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=[100, 200, 300],
        loop=0,
        disposal=2,
        transparency=0,
    )
    return path


def create_source_directory(root: Path) -> Path:
    source_dir = root / "source"
    source_dir.mkdir()
    source_names = {
        "待机.gif",
        "触摸弹跳.gif",
        "开心.gif",
        "写代码（报错）.gif",
        "期待.gif",
        "写代码.gif",
        "思考.gif",
    }
    for source_name in source_names:
        create_transparent_gif(source_dir / source_name)
    return source_dir


def create_state_map(root: Path) -> Path:
    mapping_path = root / "state-map.json"
    mapping_path.write_text(
        json.dumps(
            {
                "states": {
                    "idle": "待机.gif",
                    "running-right": "触摸弹跳.gif",
                    "running-left": "触摸弹跳.gif",
                    "waving": "开心.gif",
                    "jumping": "触摸弹跳.gif",
                    "failed": "写代码（报错）.gif",
                    "waiting": "期待.gif",
                    "running": "写代码.gif",
                    "review": "思考.gif",
                },
                "placeholders": [],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return mapping_path
