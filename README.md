# 拆开一副耳机，看声音从哪里来

**输入物品名称和型号，智能体联网查资料，用一份 Python 源码生成 30 秒三维拆解动画。**　[English](README.en.md)

[![头梁抬起，左右耳垫、驱动单元和网罩分层展开，再回到原位。](examples/headphones.gif)](examples/headphones.mp4)

**[观看完整示范 · 带声音](examples/headphones.mp4)**　·　[下载高清原片](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.1.0/headphones-1080p60.mp4)　·　[下载 Skill](https://github.com/zhouxingji66-tech/exploded-view/releases/download/v1.1.0/exploded-view.zip)

头梁抬起，两侧耳罩向外展开。镜头掠过网罩，在耳垫和驱动单元之间放慢，随后绕到另一侧，54 组部件依次扣回原位。

这是一个为产品拆解动画设计的 Agent Skill。也可以提供照片或装配图，智能体会据此重建零件、安排运动，交付一个可以继续修改的 `film.py`。几何、灯光、运镜、标注和立体声音轨都由代码生成。

## 先看它能做什么

| 画面 | 头戴式耳机示范 |
| --- | --- |
| 拆解与回装 | 54 组部件，有各自的旋转中心、位移和时序 |
| 镜头 | 高速环绕、振膜、音圈与网罩微距，中段连续减速后重新加速 |
| 画风 | 白底极细线稿、红色定位点、随部件移动的英文标注 |
| 输出 | 1920 × 1080，60 帧/秒，30 秒，H.264 视频和 AAC 立体声 |
| 片尾 | 默认无水印。可以自选署名，快门合拢后展开文字，停留 1.5 秒 |

## 用自己的物品做一支

下载上方的 Skill 压缩包，解压到目标项目的 `.agents/skills/` 里。确认文件位于 `.agents/skills/exploded-view/SKILL.md`。在支持 Agent Skills 的工具中重新打开项目，输入物品名称、品牌和型号即可。参考图可选。

> 用 $exploded-view 拆解头戴式耳机 Sony WH-1000XM4。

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
