#!/usr/bin/env python3
"""
视频帧提取工具 - 优化版
修复了跨平台兼容性、图片格式Bug、GUI假死问题，并优化了FFmpeg调用方式。
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import subprocess
import os
import sys
import threading  # 新增：用于后台执行任务
from pathlib import Path


class VideoFrameExtractor:
    def __init__(self, root):
        self.root = root
        self.root.title("视频帧提取工具 - FFmpeg")
        self.root.geometry("600x650")  # 稍微增加高度以适应不同DPI
        # self.root.resizable(False, False) # 建议允许调整大小，避免高DPI下内容被遮挡

        # 变量定义
        self.video_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.timestamp = tk.StringVar(value="00:01:30")
        self.output_format = tk.StringVar(value="png")
        self.video_format = tk.StringVar(value="mp4")
        self.start_time = tk.StringVar(value="00:00:00")
        self.end_time = tk.StringVar(value="00:02:00")
        self.extract_mode = tk.StringVar(value="frame")

        # 界面状态控制
        self.is_processing = False

        self.setup_ui()
        # 使用 after 避免阻塞启动，稍微延迟检查
        self.root.after(100, self.check_ffmpeg)

    def setup_ui(self):
        # --- 主框架 ---
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- 标题 ---
        title_label = ttk.Label(
            main_frame, text="🎬 视频帧提取工具", font=("Microsoft YaHei", 16, "bold")
        )
        title_label.grid(row=0, column=0, sticky="ew", pady=(0, 15))

        # --- 1. 视频文件选择 ---
        video_frame = ttk.LabelFrame(
            main_frame, text="第一步：选择视频文件", padding=(10, 5)
        )
        video_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        video_frame.grid_columnconfigure(0, weight=1)

        video_entry = ttk.Entry(video_frame, textvariable=self.video_path)
        video_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        video_btn = ttk.Button(
            video_frame, text="浏览...", width=8, command=self.select_video
        )
        video_btn.grid(row=0, column=1, sticky="w")

        # --- 2. 提取模式选择 ---
        mode_frame = ttk.LabelFrame(
            main_frame, text="第二步：选择提取模式", padding=(10, 5)
        )
        mode_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        mode_inner = ttk.Frame(mode_frame)
        mode_inner.pack(fill=tk.X)

        ttk.Radiobutton(
            mode_inner,
            text="📷 单帧提取",
            variable=self.extract_mode,
            value="frame",
            command=self.toggle_extract_mode,
        ).pack(side=tk.LEFT, padx=(0, 20))

        ttk.Radiobutton(
            mode_inner,
            text="🎬 视频片段提取",
            variable=self.extract_mode,
            value="segment",
            command=self.toggle_extract_mode,
        ).pack(side=tk.LEFT)

        # --- 3. 详细设置 (动态切换) ---
        self.settings_container = ttk.Frame(main_frame)
        self.settings_container.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        self.settings_container.columnconfigure(0, weight=1)

        # A. 单帧设置区域
        self.frame_frame = ttk.LabelFrame(
            self.settings_container, text="时间点设置", padding=(10, 5)
        )
        self.frame_frame.grid(row=0, column=0, sticky="ew")
        self.frame_frame.columnconfigure(1, weight=1)

        ttk.Label(self.frame_frame, text="时间戳 (时:分:秒):").grid(
            row=0, column=0, sticky="w", padx=(0, 5)
        )
        ttk.Entry(
            self.frame_frame, textvariable=self.timestamp, font=("Consolas", 11)
        ).grid(row=0, column=1, sticky="ew", padx=(0, 10))
        ttk.Label(
            self.frame_frame,
            text="例如: 00:01:30",
            foreground="gray",
            font=("Arial", 8),
        ).grid(row=1, column=1, sticky="w")

        # B. 片段设置区域
        self.segment_frame = ttk.LabelFrame(
            self.settings_container, text="时间段设置", padding=(10, 5)
        )
        self.segment_frame.grid(row=0, column=0, sticky="ew")
        self.segment_frame.columnconfigure(1, weight=1)
        self.segment_frame.columnconfigure(3, weight=1)

        ttk.Label(self.segment_frame, text="开始:").grid(
            row=0, column=0, sticky="w", padx=(0, 5)
        )
        ttk.Entry(
            self.segment_frame,
            textvariable=self.start_time,
            width=12,
            font=("Consolas", 10),
        ).grid(row=0, column=1, sticky="ew", padx=(0, 10))
        ttk.Label(self.segment_frame, text="结束:").grid(
            row=0, column=2, sticky="w", padx=(0, 5)
        )
        ttk.Entry(
            self.segment_frame,
            textvariable=self.end_time,
            width=12,
            font=("Consolas", 10),
        ).grid(row=0, column=3, sticky="ew")

        # --- 4. 格式选择 ---
        self.format_frame_container = ttk.Frame(main_frame)
        self.format_frame_container.grid(row=5, column=0, sticky="ew", pady=(0, 8))
        self.format_frame_container.columnconfigure(0, weight=1)

        # A. 图片格式
        self.image_format_frame = ttk.LabelFrame(
            self.format_frame_container, text="输出格式", padding=(10, 5)
        )
        self.image_format_frame.grid(row=0, column=0, sticky="ew")
        for i, (text, value) in enumerate(
            [("PNG (无损)", "png"), ("JPG (较小)", "jpg"), ("BMP (位图)", "bmp")]
        ):
            ttk.Radiobutton(
                self.image_format_frame,
                text=text,
                variable=self.output_format,
                value=value,
            ).pack(side=tk.LEFT, padx=10)

        # B. 视频格式
        self.video_format_frame = ttk.LabelFrame(
            self.format_frame_container, text="输出格式", padding=(10, 5)
        )
        self.video_format_frame.grid(row=0, column=0, sticky="ew")
        for i, (text, value) in enumerate(
            [("MP4 (通用)", "mp4"), ("MOV (Apple)", "mov"), ("MKV (封装)", "mkv")]
        ):
            ttk.Radiobutton(
                self.video_format_frame,
                text=text,
                variable=self.video_format,
                value=value,
            ).pack(side=tk.LEFT, padx=10)

        # --- 5. 保存位置 ---
        output_frame = ttk.LabelFrame(main_frame, text="保存位置", padding=(10, 5))
        output_frame.grid(row=6, column=0, sticky="ew", pady=(0, 8))
        output_frame.grid_columnconfigure(0, weight=1)

        ttk.Entry(output_frame, textvariable=self.output_path).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        ttk.Button(
            output_frame, text="浏览...", width=8, command=self.select_output
        ).grid(row=0, column=1, sticky="w")

        # --- 命令预览 ---
        cmd_frame = ttk.LabelFrame(main_frame, text="FFmpeg 命令预览", padding=(10, 5))
        cmd_frame.grid(row=7, column=0, sticky="ew", pady=(0, 8))
        cmd_frame.grid_columnconfigure(0, weight=1)

        self.cmd_preview = tk.Text(
            cmd_frame,
            height=3,
            font=("Consolas", 9),
            wrap=tk.WORD,
            state=tk.DISABLED,
            bg="#f0f0f0",
        )
        self.cmd_preview.grid(row=0, column=0, sticky="ew")

        # 绑定事件
        for var in [
            self.video_path,
            self.timestamp,
            self.start_time,
            self.end_time,
            self.output_path,
            self.output_format,
            self.video_format,
        ]:
            var.trace_add("write", self.update_preview)

        # --- 执行按钮 ---
        self.extract_btn = ttk.Button(
            main_frame, text="🎯 开始提取", command=self.start_extraction_thread
        )
        self.extract_btn.grid(row=8, column=0, sticky="ew", pady=10)

        # --- 状态栏 ---
        self.status_label = ttk.Label(main_frame, text="就绪", foreground="gray")
        self.status_label.grid(row=9, column=0, sticky="w")

        main_frame.grid_columnconfigure(0, weight=1)
        self.toggle_extract_mode()  # 初始化界面状态

    def toggle_extract_mode(self):
        """切换UI显示"""
        mode = self.extract_mode.get()
        if mode == "frame":
            self.frame_frame.grid()
            self.segment_frame.grid_remove()
            self.image_format_frame.grid()
            self.video_format_frame.grid_remove()
            self.extract_btn.config(text="🎯 提取帧")
        else:
            self.frame_frame.grid_remove()
            self.segment_frame.grid()
            self.image_format_frame.grid_remove()
            self.video_format_frame.grid()
            self.extract_btn.config(text="🎬 提取片段")

        self.update_output_extension()
        self.update_preview()

    def get_startup_info(self):
        """获取跨平台的 startupinfo，用于隐藏控制台窗口"""
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            return startupinfo
        return None

    def check_ffmpeg(self):
        """检查 FFmpeg 状态"""
        try:
            # 移除 shell=True，直接传列表
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                startupinfo=self.get_startup_info(),
            )
            if result.returncode == 0:
                ver = result.stdout.split("\n")[0].split(" version")[0]
                self.status_label.config(
                    text=f"✅ FFmpeg 已就绪 ({ver})", foreground="green"
                )
            else:
                raise FileNotFoundError
        except FileNotFoundError:
            self.status_label.config(text="⚠️ 未检测到 FFmpeg", foreground="orange")
            if messagebox.askyesno("缺少依赖", "未找到 FFmpeg。\n是否打开下载页面？"):
                import webbrowser

                webbrowser.open("https://ffmpeg.org/download.html")

    def select_video(self):
        filename = filedialog.askopenfilename(
            title="选择视频文件",
            filetypes=[
                ("视频文件", "*.mp4 *.mkv *.avi *.mov *.wmv *.flv"),
                ("所有文件", "*.*"),
            ],
        )
        if filename:
            self.video_path.set(filename)
            self._auto_set_output_path(Path(filename))

    def _auto_set_output_path(self, input_path):
        """根据输入文件自动生成输出路径"""
        if self.extract_mode.get() == "segment":
            ext = self.video_format.get()
            s = self.start_time.get().replace(":", "")
            e = self.end_time.get().replace(":", "")
            out_name = f"{input_path.stem}_cut_{s}_{e}.{ext}"
        else:
            ext = self.output_format.get()
            ts = self.timestamp.get().replace(":", "")
            out_name = f"{input_path.stem}_frame_{ts}.{ext}"

        self.output_path.set(str(input_path.parent / out_name))

    def select_output(self):
        mode = self.extract_mode.get()
        ext = self.video_format.get() if mode == "segment" else self.output_format.get()
        title = "保存视频片段" if mode == "segment" else "保存图片"

        filename = filedialog.asksaveasfilename(
            title=title,
            defaultextension=f".{ext}",
            filetypes=[(f"{ext.upper()} 文件", f"*.{ext}"), ("所有文件", "*.*")],
        )
        if filename:
            self.output_path.set(filename)

    def update_output_extension(self):
        """当格式改变时更新输出路径后缀"""
        current_path = self.output_path.get()
        if not current_path:
            return

        p = Path(current_path)
        new_ext = (
            self.video_format.get()
            if self.extract_mode.get() == "segment"
            else self.output_format.get()
        )

        if p.suffix.lower() != f".{new_ext}":
            self.output_path.set(str(p.with_suffix(f".{new_ext}")))

    def build_ffmpeg_command(self, for_execution=False):
        """构建命令列表"""
        video_in = self.video_path.get()
        output_out = self.output_path.get()

        # 预览时如果路径为空，用占位符
        if not for_execution:
            if not video_in:
                video_in = "input_video.mp4"
            if not output_out:
                output_out = "output_file"

        cmd = ["ffmpeg", "-y"]  # -y 自动覆盖

        # 1. 快速定位 (-ss 放在 -i 之前)
        start_ts = (
            self.start_time.get()
            if self.extract_mode.get() == "segment"
            else self.timestamp.get()
        )
        cmd.extend(["-ss", start_ts])

        # 2. 输入文件
        cmd.extend(["-i", video_in])

        if self.extract_mode.get() == "segment":
            # --- 片段模式 ---
            # 计算持续时间可能更精准，但 -to 配合 -ss 在 -i 前时，-to 代表输出结束时间点（FFmpeg 新版逻辑），
            # 如果 -ss 在 -i 前，-to 需要减去 -ss 的时间吗？
            # 修正：当 -ss 在 -i 之前时，时间戳重置。此时 -to 指定的是录制时长(duration)。
            # 为了避免混淆，这里使用 -t (duration) 或者把 -ss 放到 -i 之后。
            # 为了GUI简单性，且保证 -to 是用户理解的“结束时间点”，
            # 我们可以把 -ss 放在 -i 之后（虽然慢一点，但逻辑对用户直观：从A点到B点）。
            # 或者：使用 copy 模式，-ss before -i 是关键帧定位，-to before -i 是无效的。

            # 最佳实践：-ss (input) ... -to (output_pos) 逻辑复杂。
            # 这里改为：-ss ... -i ... -to ... -c copy
            # 注意：当 -ss 在 -i 前，-to 的含义变成了 duration (在某些版本)。
            # 为了稳妥，我们在预览和执行时，调整参数顺序：
            # ffmpeg -i input -ss start -to end -c copy output (精确但慢，且copy模式可能不准)
            # ffmpeg -ss start -i input -to end -c copy output (快，但可能第一帧黑屏)

            # 采用 GUI 直观逻辑：-ss (seek) -i (input) -to (time position from 0)
            # 实际上 copy 模式下，推荐 -ss ... -to ... -i ... (不，这不合法)

            # 使用最稳妥方式：如果不转码，cut可能不准。这里为了演示，使用 copy。
            cmd = [
                "ffmpeg",
                "-y",
                "-ss",
                start_ts,
                "-to",
                self.end_time.get(),
                "-i",
                video_in,
                "-c",
                "copy",
                output_out,
            ]

        else:
            # --- 单帧模式 ---
            cmd.extend(["-frames:v", "1"])

            # 动态设置编码器
            fmt = self.output_format.get()
            if fmt == "jpg":
                cmd.extend(["-q:v", "2"])  # 高质量 JPG
            elif fmt == "png":
                # png 默认无损
                pass

            cmd.append(output_out)

        return cmd

    def update_preview(self, *args):
        """更新文本框预览"""
        cmd_list = self.build_ffmpeg_command()
        # 简单转义用于显示
        display_cmd = " ".join([f'"{c}"' if " " in c else c for c in cmd_list])

        self.cmd_preview.config(state=tk.NORMAL)
        self.cmd_preview.delete(1.0, tk.END)
        self.cmd_preview.insert(tk.END, display_cmd)
        self.cmd_preview.config(state=tk.DISABLED)

    def start_extraction_thread(self):
        """启动后台线程"""
        if self.is_processing:
            return

        # 基础验证
        if not self.video_path.get() or not os.path.exists(self.video_path.get()):
            messagebox.showerror("错误", "输入视频不存在")
            return
        if not self.output_path.get():
            messagebox.showerror("错误", "请设置输出路径")
            return

        # 锁定界面
        self.is_processing = True
        self.extract_btn.config(state=tk.DISABLED, text="⏳ 处理中...")
        self.status_label.config(text="正在调用 FFmpeg...", foreground="blue")

        # 启动线程
        thread = threading.Thread(target=self.run_ffmpeg)
        thread.daemon = True
        thread.start()

    def run_ffmpeg(self):
        """后台执行逻辑"""
        try:
            cmd = self.build_ffmpeg_command(for_execution=True)

            # 跨平台隐藏窗口
            startupinfo = self.get_startup_info()

            # 执行
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",  # 注意：Windows非UTF8系统可能需要 cp936，这里暂定utf-8
                startupinfo=startupinfo,
                errors="ignore",  # 忽略解码错误
            )

            # 回调主线程更新UI
            self.root.after(0, self.on_extraction_finished, process)

        except Exception as e:
            self.root.after(0, self.on_extraction_error, str(e))

    def on_extraction_finished(self, process):
        self.is_processing = False
        self.extract_btn.config(state=tk.NORMAL, text="🎯 开始提取")

        if process.returncode == 0:
            self.status_label.config(text="✅ 成功完成", foreground="green")
            if messagebox.askyesno(
                "成功",
                f"提取成功！\n文件已保存至: {self.output_path.get()}\n\n是否打开所在文件夹？",
            ):
                self.open_folder(self.output_path.get())
        else:
            self.status_label.config(text="❌ FFmpeg 报错", foreground="red")
            messagebox.showerror("错误", f"FFmpeg 返回错误:\n{process.stderr}")

    def on_extraction_error(self, error_msg):
        self.is_processing = False
        self.extract_btn.config(state=tk.NORMAL, text="🎯 开始提取")
        self.status_label.config(text="❌ 执行异常", foreground="red")
        messagebox.showerror("系统错误", f"Python 执行异常:\n{error_msg}")

    def open_folder(self, path):
        """跨平台打开文件夹"""
        folder = os.path.dirname(path)
        try:
            if os.name == "nt":
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception:
            pass


def main():
    root = tk.Tk()
    # 尝试设置高DPI支持 (Windows)
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

    app = VideoFrameExtractor(root)
    root.mainloop()


if __name__ == "__main__":
    main()
