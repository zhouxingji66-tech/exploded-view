# Exploded View

**输入名称和型号，生成一支可以自己改的三维线稿拆解动画。**　[English](README.en.md)

[![45 秒无声预览，耳机、游戏手柄、发动机、跑鞋和机械表依次拆开](examples/film-45s.webp)](https://github.com/zhouxingji66-tech/exploded-view/raw/refs/tags/v1.2.0/examples/exploded-view-45s.mp4)

**[下载有声宣传片 · 45 秒](https://github.com/zhouxingji66-tech/exploded-view/raw/refs/tags/v1.2.0/examples/exploded-view-45s.mp4)**　·　[下载高清原片 · 1080p](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.2.0/exploded-view-45s-1080p.mp4)　·　[下载最新版 Skill](https://github.com/zhouxingji66-tech/exploded-view/releases/latest/download/exploded-view.zip)

从一副耳机的音圈，到一枚机械表的齿轮，镜头跟着零件分离、转动，再回到原位。宣传片用五款概念模型演示从查资料到导出动画的过程，配英文旁白和中文字幕。压缩包内置头戴式耳机示例。

## 选节奏，读懂每个部件

| 选项 | 效果 |
| --- | --- |
| 30 秒 | 默认速度，快速看完整体结构 |
| 45 秒 | 以正常速度的 2/3 播放，方便跟随运镜 |
| 60 秒 | 半速拆装，留出时间阅读标注 |
| 中文或英文 | 引线跟着部件移动，标出名称和功能 |

动画、标注和音效共用时间轴，三档均为 1920 × 1080、60 fps。语言和时长可以在给智能体的指令里指定，也可在运行脚本时选择。

## 拆开一副耳机

[![头梁抬起，左右耳垫、驱动单元和网罩分层展开，再回到原位。](examples/headphones.gif)](examples/headphones.mp4)

[观看 30 秒耳机示范](examples/headphones.mp4)　·　[下载旧版耳机示范原片](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.1.0/headphones-1080p60.mp4)

头梁抬起，两侧耳罩向外展开。镜头掠过网罩，在耳垫和驱动单元之间放慢，随后绕到另一侧，54 组部件依次扣回原位。

这是一个为产品拆解动画设计的 Agent Skill。也可以提供照片或装配图，智能体会据此重建零件、安排运动，交付一个可以继续修改的 `film.py`。几何、灯光、运镜、标注和立体声音轨都由代码生成。

## 先看它能做什么

| 画面 | 头戴式耳机示范 |
| --- | --- |
| 拆解与回装 | 54 组部件，有各自的旋转中心、位移和时序 |
| 镜头 | 高速环绕、振膜、音圈与网罩微距，中段连续减速后重新加速 |
| 画风 | 白底极细线稿、红色定位点、随部件移动的中文或英文标注 |
| 输出 | 1920 × 1080，60 帧/秒，30、45 或 60 秒，H.264 视频和 AAC 立体声 |
| 片尾 | 默认无水印。可以自选署名，快门合拢后展开文字，在 30 秒版中停留 1.5 秒 |

## 用自己的物品做一支

下载上方的 Skill 压缩包，解压到目标项目的 `.agents/skills/` 里。确认文件位于 `.agents/skills/exploded-view/SKILL.md`。在支持 Agent Skills 的工具中重新打开项目，输入物品名称、品牌和型号即可。参考图可选。

> 用 $exploded-view 拆解头戴式耳机 Sony WH-1000XM4，45 秒，中文标注。

智能体会先查厂商说明和同型号拆机资料，再安排分层、特写与回装。比如这款耳机的[官方部件说明](https://helpguide.sony.net/mdr/wh1000xm4/v1/en/contents/TP0002752814.html)、[左侧主板](https://www.ifixit.com/Guide/Sony+WH-1000XM4+Motherboard+Replacement/167572)和[右侧触控排线](https://www.ifixit.com/Guide/Sony+WH-1000XM4+Touch+Sensor+Replacement/167571)分别提供了不同的建模依据。

联网检索发生在生成源码时，需要智能体有网络权限。内附的 [iFixit 查询脚本](skills/exploded-view/scripts/research.py) 可按型号查维修指南。生成的影片脚本可离线渲染。未查证的内部结构会标为推断。**本页影片是通用动圈耳机的概念拆解，含原理分层，与上述型号示例分开。**

也可以通过支持 `gh skill` 的 GitHub CLI 安装。

```bash
gh skill install zhouxingji66-tech/exploded-view exploded-view
```

只有外观照片时，隐藏结构按概念示意处理。需要准确的间距、尺寸或装配关系时，请附上拆机图、剖面图或分件模型。这里的头戴式耳机用于展示动画效果，不能作为维修图纸。

## 直接运行头戴式耳机示范

下载并解压仓库源码，在仓库根目录用 [uv](https://docs.astral.sh/uv/) 运行下面的命令。示范脚本内置头戴式耳机模型，运行时无需调用模型服务。

```bash
uv run skills/exploded-view/assets/film.py --duration 45 --lang zh --credit ""
```

上例会在脚本旁生成 `film-1080p-45s-zh.mp4`。将 `--duration` 设为 `30`、`45` 或 `60`，将 `--lang` 设为 `zh` 或 `en`。用 `--credit "你的名字"` 自选署名，传入空字符串则留白。省略参数时，可在交互式终端按提示选择。中文标注或署名需要系统中文字体，例如 Noto Sans CJK SC。

- 推荐 Python 3.12，支持 3.10–3.14。运行需要 OpenGL 3.3，无桌面的 Linux 还需要 EGL。
- uv 会按脚本头部声明安装依赖。也可用 `python -m pip install numpy moderngl skia-python scipy imageio-ffmpeg` 安装，再用 Python 运行脚本。
- 想先检查镜头时，可在已安装依赖的环境中运行以下命令，生成 18 格预览并检查装配归位与片尾帧数。

```bash
python skills/exploded-view/scripts/check.py skills/exploded-view/assets/film.py frames.png
```

[查看建模约定](skills/exploded-view/SKILL.md) · [阅读示范源码](skills/exploded-view/assets/film.py)
