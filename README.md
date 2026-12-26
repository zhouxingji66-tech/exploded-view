# 拆开一只表，看见时间怎么走

**一份 Python 源码，30 秒三维拆解动画。**　[English](README.en.md)

[![机械表从装配状态展开，表圈、指针、表盘、齿轮和后盖沿轴线分离，再逐一归位。](examples/watch.gif)](examples/watch.mp4)

**[观看完整示范 · 带声音](examples/watch.mp4)**　·　[下载高清原片](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.0.0/watch-1080p60.mp4)　·　[下载 Skill](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.0.0/exploded-view.zip)

表圈先离开表壳，指针悬在半空。镜头沿着表轴放慢，露出表盘背后的齿轮，再跟着一声轻响回到整表。

这是一个为产品拆解动画设计的 Agent Skill。把物品名称、照片或装配图交给编程智能体，它会根据参考重建零件、安排运动，交付一个可以继续修改的 `film.py`。几何、灯光、运镜、标注和立体声音轨都由代码生成。

## 先看它能做什么

| 画面 | 机械表示范 |
| --- | --- |
| 拆解与回装 | 8 组部件，有各自的旋转中心、位移和时序 |
| 镜头 | 高速环绕、齿轮微距，中段连续减速后重新加速 |
| 画风 | 白底极细线稿、红色定位点、随部件移动的英文标注 |
| 输出 | 1920 × 1080，60 帧/秒，30 秒，H.264 视频和 AAC 立体声 |
| 片尾 | 默认无水印。可以自选署名，快门合拢后展开文字，停留 1.5 秒 |

## 用自己的物品做一支

下载上方的 Skill 压缩包，解压到目标项目的 `.agents/skills/` 里。确认文件位于 `.agents/skills/exploded-view/SKILL.md`。在支持 Agent Skills 的工具中重新打开项目，附上参考图，试试下面的提示词。

> 用 $exploded-view 拆解这台便携固态硬盘。保留外壳的散热槽，让镜头跟着 USB-C 接口拉远，露出主板和芯片。不要片尾署名，只给我一个 Python 文件。

也可以通过支持 `gh skill` 的 GitHub CLI 安装。

```bash
gh skill install zhouxingji66-tech/exploded-view exploded-view
```

只有外观照片时，隐藏结构按概念示意处理。需要准确的间距、尺寸或装配关系时，请附上拆机图、剖面图或分件模型。这里的机械表用于展示动画效果，不能作为维修图纸。

## 直接运行机械表示范

下载并解压仓库源码，在仓库根目录用 [uv](https://docs.astral.sh/uv/) 运行下面的命令。示范脚本内置机械表模型，运行时无需调用模型服务。

```bash
uv run skills/exploded-view/assets/film.py --credit ""
```

输出文件是脚本同目录的 `film-1080p.mp4`。省略 `--credit` 可在交互式终端输入署名，直接回车跳过。也可以传入 `--credit "林川"`。中文署名需要本机安装相应字体。

- 推荐 Python 3.12，支持 3.10–3.14。运行需要 OpenGL 3.3，无桌面的 Linux 还需要 EGL。
- uv 会按脚本头部声明安装依赖。也可用 `python -m pip install numpy moderngl skia-python scipy imageio-ffmpeg` 安装，再用 Python 运行脚本。
- 想先检查镜头时，可在已安装依赖的环境中运行以下命令，生成 18 格预览并检查装配归位与片尾帧数。

```bash
python skills/exploded-view/scripts/check.py skills/exploded-view/assets/film.py frames.png
```

[查看建模约定](skills/exploded-view/SKILL.md) · [阅读示范源码](skills/exploded-view/assets/film.py)
