# 小蕾米 Codex 宠物

这个项目把 Little-Remielle 的透明 GIF 动画转换成 Codex Desktop 自定义 Pets 使用的动态 WebP 图集。图集完整保留原动画的 RGBA 帧，不使用补帧、色键抠图、模糊或有损压缩。左右移动、跳跃和失败暂时复用待机动画，后续可独立替换。

默认构建 9.6 秒无缝循环并优先使用 30ms 一帧（约 33 FPS、320 帧）；如果无损文件超过 128 MiB，构建器会自动尝试 40ms、50ms。Codex 仍按固定 8×9 图集读取，但每个空间格在同一时刻显示相同姿势，因此不会再被内置的 4–8 个空间帧限制流畅度。

## 已确认的状态映射

| Codex 状态 | 来源 |
| --- | --- |
| idle（包括正在输入但尚未发送） | 待机.gif |
| running-right | 触摸弹跳.gif |
| running-left | 触摸弹跳.gif |
| waving | 开心.gif |
| jumping | 触摸弹跳.gif |
| failed | 写代码（报错）.gif |
| waiting | 期待.gif |
| running（Codex 文案：Thinking） | 写代码.gif |
| review（Codex 文案：Ready） | 思考.gif |

## 重新构建

需要 Python 3.11+ 和 Pillow：

```powershell
python -m pip install -e .
python scripts/build_pet.py --source-dir "D:\桌宠\assets\source" --project-root "D:\桌宠"
```

构建成功后，检查 `qa\contact-sheet.png`、`qa\previews\` 和 `qa\report.json`。安装器会拒绝静态 WebP，避免误装回低帧版。

## 安装到 Codex

```powershell
python scripts/install_pet.py --package-dir "D:\桌宠\codex-pet"
```

安装完成后重启 Codex，在“设置 → 外观 → Pets”中选择“小蕾米”。

## 授权

本项目及衍生美术遵循 CC BY-NC-SA 4.0，仅限非商业使用。完整归属信息见 `ATTRIBUTION.md`。
