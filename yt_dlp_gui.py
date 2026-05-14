import os
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


class YtDlpGui:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("YouTube Downloader (yt-dlp)")
        self.root.geometry("780x520")
        self.root.minsize(700, 460)

        self.base_dir = os.path.abspath(os.path.dirname(__file__))
        self.yt_dlp_path = os.path.join(self.base_dir, "yt-dlp.exe")
        self.ffmpeg_path = os.path.join(self.base_dir, "ffmpeg.exe")

        self.log_queue: "queue.Queue[str]" = queue.Queue()
        self.download_thread: threading.Thread | None = None
        self.process: subprocess.Popen | None = None

        self.url_var = tk.StringVar()
        self.output_var = tk.StringVar(value=self.base_dir)
        self.status_var = tk.StringVar(value="Ready")

        self._build_ui()
        self._check_binary_files()
        self._poll_log_queue()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="YouTube URL:").pack(anchor=tk.W)
        url_entry = ttk.Entry(frame, textvariable=self.url_var, width=100)
        url_entry.pack(fill=tk.X, pady=(4, 12))
        url_entry.focus_set()

        ttk.Label(frame, text="Output Folder:").pack(anchor=tk.W)
        output_row = ttk.Frame(frame)
        output_row.pack(fill=tk.X, pady=(4, 12))

        output_entry = ttk.Entry(output_row, textvariable=self.output_var)
        output_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(output_row, text="Browse...", command=self._choose_output_dir).pack(
            side=tk.LEFT, padx=(8, 0)
        )

        btn_row = ttk.Frame(frame)
        btn_row.pack(fill=tk.X, pady=(0, 8))

        self.download_btn = ttk.Button(
            btn_row, text="Download", command=self._start_download
        )
        self.download_btn.pack(side=tk.LEFT)

        self.stop_btn = ttk.Button(
            btn_row, text="Stop", command=self._stop_download, state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(
            frame,
            text="Args: -f bv[ext=mp4]+ba[ext=m4a]  --embed-metadata  --merge-output-format mp4",
        ).pack(anchor=tk.W, pady=(0, 6))

        self.log_text = tk.Text(frame, wrap=tk.WORD, height=18)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        status_bar = ttk.Label(
            frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W
        )
        status_bar.pack(fill=tk.X, pady=(10, 0))

    def _check_binary_files(self) -> None:
        missing = []
        if not os.path.isfile(self.yt_dlp_path):
            missing.append("yt-dlp.exe")
        if not os.path.isfile(self.ffmpeg_path):
            missing.append("ffmpeg.exe")

        if missing:
            self._append_log(
                f"Missing file(s): {', '.join(missing)}\nPlace them in: {self.base_dir}\n"
            )
            self.status_var.set("Missing executable file")
            self.download_btn.config(state=tk.DISABLED)
        else:
            self._append_log(f"Found yt-dlp: {self.yt_dlp_path}")
            self._append_log(f"Found ffmpeg: {self.ffmpeg_path}")

    def _choose_output_dir(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.output_var.get() or self.base_dir)
        if folder:
            self.output_var.set(folder)

    def _start_download(self) -> None:
        if self.download_thread and self.download_thread.is_alive():
            messagebox.showinfo("Info", "A download is already running.")
            return

        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Warning", "Please enter a YouTube URL.")
            return

        output_dir = self.output_var.get().strip()
        if not output_dir or not os.path.isdir(output_dir):
            messagebox.showwarning("Warning", "Output folder is invalid.")
            return

        if not os.path.isfile(self.yt_dlp_path) or not os.path.isfile(self.ffmpeg_path):
            messagebox.showerror("Error", "yt-dlp.exe or ffmpeg.exe was not found.")
            return

        self.download_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status_var.set("Downloading...")

        self.download_thread = threading.Thread(
            target=self._download_worker, args=(url, output_dir), daemon=True
        )
        self.download_thread.start()

    def _download_worker(self, url: str, output_dir: str) -> None:
        command = [
            self.yt_dlp_path,
            "-f",
            "bv[ext=mp4]+ba[ext=m4a]",
            "--embed-metadata",
            "--merge-output-format",
            "mp4",
            "--ffmpeg-location",
            self.ffmpeg_path,
            "-P",
            output_dir,
            url,
        ]

        self.log_queue.put("Command:")
        self.log_queue.put(" ".join(f'"{item}"' if " " in item else item for item in command))
        self.log_queue.put("")

        try:
            self.process = subprocess.Popen(
                command,
                cwd=self.base_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

            assert self.process.stdout is not None
            for line in self.process.stdout:
                self.log_queue.put(line.rstrip("\n"))

            return_code = self.process.wait()
            if return_code == 0:
                self.log_queue.put("\nDownload completed.")
                self.status_var.set("Done")
            else:
                self.log_queue.put(f"\nDownload failed, exit code: {return_code}")
                self.status_var.set("Failed")
        except Exception as exc:
            self.log_queue.put(f"\nError: {exc}")
            self.status_var.set("Error")
        finally:
            self.process = None
            self.root.after(0, self._finish_download_state)

    def _finish_download_state(self) -> None:
        self.download_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

    def _stop_download(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self._append_log("Stop requested...")
            self.status_var.set("Stopping...")
        else:
            self._append_log("No running download task.")

    def _append_log(self, text: str) -> None:
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)

    def _poll_log_queue(self) -> None:
        while not self.log_queue.empty():
            message = self.log_queue.get_nowait()
            self._append_log(message)
        self.root.after(120, self._poll_log_queue)


def main() -> None:
    root = tk.Tk()
    YtDlpGui(root)
    root.mainloop()


if __name__ == "__main__":
    main()
