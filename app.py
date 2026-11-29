"""
ポート特定アプリ - 実行中プロセスの通信ポート一覧 (Windows / macOS / Linux)
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import threading
import time

# macOS のシステム Tk への deprecation 警告を抑止（tkinter 読み込み前に設定）
if sys.platform == "darwin":
    os.environ.setdefault("TK_SILENCE_DEPRECATION", "1")

import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from tkinter import ttk, messagebox
from typing import Optional

try:
    import psutil
except ImportError:
    print("psutil がインストールされていません。以下を実行してください:")
    print("  pip install -r requirements.txt")
    sys.exit(1)


PING_TIME_RE = re.compile(r"(?:time|時間)[=<>](\d+(?:\.\d+)?)\s*ms", re.IGNORECASE)
LATENCY_CACHE_TTL_SEC = 30
IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


@dataclass(frozen=True)
class PortEntry:
    uid: int
    pid: int
    process_name: str
    protocol: str
    local_addr: str
    local_port: int
    remote_addr: str
    remote_port: int
    status: str

    @property
    def latency_key(self) -> str:
        return f"{self.protocol}:{self.remote_addr}:{self.remote_port}"


@dataclass
class LatencyResult:
    value: str
    measured_at: float


def is_measurable_host(ip: str) -> bool:
    if ip in ("-", "*", "", "0.0.0.0", "::"):
        return False
    if ip in ("127.0.0.1", "::1", "localhost"):
        return False
    if ip.startswith("127.") or ip.startswith("fe80:"):
        return False
    return True


def _ping_command(ip: str, timeout_ms: int) -> list[str]:
    if IS_WINDOWS:
        return ["ping", "-n", "1", "-w", str(timeout_ms), ip]
    if IS_MACOS:
        # macOS (BSD) ping: -W is milliseconds
        return ["ping", "-c", "1", "-W", str(timeout_ms), ip]
    # Linux ping: -W is seconds
    return ["ping", "-c", "1", "-W", str(max(1, timeout_ms // 1000)), ip]


def measure_ping_ms(ip: str, timeout_ms: int = 1000) -> Optional[float]:
    try:
        kwargs: dict = {
            "capture_output": True,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "timeout": (timeout_ms / 1000) + 2,
        }
        if IS_WINDOWS:
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        proc = subprocess.run(_ping_command(ip, timeout_ms), **kwargs)
        output = proc.stdout + proc.stderr
        match = PING_TIME_RE.search(output)
        if match:
            return float(match.group(1))
        if "time<" in output.lower() or "時間<" in output:
            return 0.5
    except (subprocess.TimeoutExpired, OSError, ValueError):
        pass
    return None


def measure_tcp_ms(ip: str, port: int, timeout: float = 1.0) -> Optional[float]:
    if port <= 0:
        return None
    try:
        start = time.perf_counter()
        with socket.create_connection((ip, port), timeout=timeout):
            pass
        return (time.perf_counter() - start) * 1000
    except OSError:
        return None


def measure_entry_latency(entry: PortEntry) -> str:
    if not is_measurable_host(entry.remote_addr):
        if entry.remote_addr in ("127.0.0.1", "::1", "localhost"):
            return "<1 ms"
        return "-"

    if entry.protocol == "TCP" and entry.remote_port > 0:
        tcp_ms = measure_tcp_ms(entry.remote_addr, entry.remote_port)
        if tcp_ms is not None:
            return f"{tcp_ms:.0f} ms"

    ping_ms = measure_ping_ms(entry.remote_addr)
    if ping_ms is not None:
        return f"{ping_ms:.0f} ms"

    return "不通"


def format_address(addr) -> tuple[str, int]:
    if not addr:
        return "-", 0
    ip, port = addr
    if ip in ("0.0.0.0", "::", ""):
        ip = "*"
    return ip, port


def _append_entry(
    entries: list[PortEntry],
    uid: int,
    pid: int,
    process_name: str,
    conn,
) -> int:
    local_ip, local_port = format_address(conn.laddr)
    remote_ip, remote_port = format_address(conn.raddr)
    protocol = "TCP" if conn.type.name == "SOCK_STREAM" else "UDP"
    status = conn.status if conn.status else "-"

    entries.append(
        PortEntry(
            uid=uid,
            pid=pid,
            process_name=process_name,
            protocol=protocol,
            local_addr=local_ip,
            local_port=local_port,
            remote_addr=remote_ip,
            remote_port=remote_port,
            status=status,
        )
    )
    return uid + 1


def collect_via_net_connections() -> list[PortEntry]:
    """システム全体の接続テーブルから取得 (Windows や root 実行時に有効)。"""
    entries: list[PortEntry] = []
    proc_cache: dict[int, str] = {}
    uid = 0

    for conn in psutil.net_connections(kind="inet"):
        pid = conn.pid
        if pid is None or pid == 0:
            continue

        if pid not in proc_cache:
            try:
                proc_cache[pid] = psutil.Process(pid).name()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                proc_cache[pid] = "(アクセス不可)"

        uid = _append_entry(entries, uid, pid, proc_cache[pid], conn)

    return entries


def collect_via_processes() -> list[PortEntry]:
    """プロセス単位で接続を収集 (macOS で root 無しでも自ユーザー分を取得しやすい)。"""
    entries: list[PortEntry] = []
    uid = 0

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pid = proc.info["pid"]
            name = proc.info["name"] or f"pid:{pid}"
            if hasattr(proc, "net_connections"):
                connections = proc.net_connections(kind="inet")
            else:
                connections = proc.connections(kind="inet")
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

        for conn in connections:
            uid = _append_entry(entries, uid, pid, name, conn)

    return entries


def collect_port_entries() -> list[PortEntry]:
    # macOS と通常権限の Linux では、全体テーブルから PID を解決できない。
    # Linux の root 実行時と Windows は全体テーブルの方が網羅的。
    if IS_MACOS or (IS_LINUX and os.geteuid() != 0):
        entries = collect_via_processes()
    else:
        try:
            entries = collect_via_net_connections()
        except psutil.AccessDenied:
            entries = collect_via_processes()
        if not entries and IS_LINUX:
            entries = collect_via_processes()

    entries.sort(key=lambda e: (e.process_name.lower(), e.local_port, e.remote_port))
    return entries


class PortMonitorApp:
    REFRESH_INTERVAL_MS = 3000
    LATENCY_WORKERS = 12

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("ポート特定アプリ")
        self.root.geometry("1200x650")
        self.root.minsize(900, 500)

        self.all_entries: list[PortEntry] = []
        self.auto_refresh = tk.BooleanVar(value=False)
        self.measure_on_refresh = tk.BooleanVar(value=False)
        self._refresh_job: Optional[str] = None
        self._latency_cache: dict[str, LatencyResult] = {}
        self._latency_lock = threading.Lock()
        self._measuring = False
        self._row_entries: dict[str, PortEntry] = {}

        self._build_ui()
        self.refresh_data()

    def _build_ui(self) -> None:
        style = ttk.Style()
        if IS_WINDOWS and "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            # macOS の aqua は PanedWindow が不安定なことがあるため clam を優先
            style.theme_use("clam")

        toolbar = ttk.Frame(self.root, padding=(8, 8, 8, 4))
        toolbar.pack(fill=tk.X)

        ttk.Label(toolbar, text="プロセス名で検索:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.apply_filter())
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=30)
        search_entry.pack(side=tk.LEFT, padx=(6, 12))

        ttk.Button(toolbar, text="更新", command=self.refresh_data).pack(side=tk.LEFT)
        self.measure_btn = ttk.Button(toolbar, text="遅延測定", command=self.measure_latencies)
        self.measure_btn.pack(side=tk.LEFT, padx=(6, 0))
        ttk.Checkbutton(
            toolbar,
            text="自動更新 (3秒)",
            variable=self.auto_refresh,
            command=self.toggle_auto_refresh,
        ).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Checkbutton(
            toolbar,
            text="更新時に遅延も測定",
            variable=self.measure_on_refresh,
        ).pack(side=tk.LEFT, padx=(8, 0))

        self.status_label = ttk.Label(toolbar, text="")
        self.status_label.pack(side=tk.RIGHT)

        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        left_frame = ttk.LabelFrame(paned, text="プロセス一覧", padding=4)
        paned.add(left_frame, weight=1)

        self.process_tree = ttk.Treeview(
            left_frame,
            columns=("name", "pid", "ports"),
            show="headings",
            selectmode="browse",
        )
        self.process_tree.heading("name", text="プロセス名")
        self.process_tree.heading("pid", text="PID")
        self.process_tree.heading("ports", text="ポート数")
        self.process_tree.column("name", width=160, anchor=tk.W)
        self.process_tree.column("pid", width=70, anchor=tk.CENTER)
        self.process_tree.column("ports", width=70, anchor=tk.CENTER)

        proc_scroll = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.process_tree.yview)
        self.process_tree.configure(yscrollcommand=proc_scroll.set)
        self.process_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        proc_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.process_tree.insert("", tk.END, iid="__all__", values=("すべて", "", ""))
        self.process_tree.bind("<<TreeviewSelect>>", lambda _: self.apply_filter())

        right_frame = ttk.LabelFrame(paned, text="通信ポート一覧", padding=4)
        paned.add(right_frame, weight=3)

        columns = ("pid", "process", "protocol", "local", "remote", "status", "latency")
        self.port_tree = ttk.Treeview(right_frame, columns=columns, show="headings")
        headings = {
            "pid": ("PID", 70),
            "process": ("プロセス名", 130),
            "protocol": ("プロトコル", 70),
            "local": ("ローカル", 160),
            "remote": ("リモート", 160),
            "status": ("状態", 90),
            "latency": ("遅延", 80),
        }
        for col, (text, width) in headings.items():
            self.port_tree.heading(col, text=text)
            anchor = tk.CENTER if col in ("pid", "protocol", "status", "latency") else tk.W
            self.port_tree.column(col, width=width, anchor=anchor)

        port_scroll_y = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.port_tree.yview)
        port_scroll_x = ttk.Scrollbar(right_frame, orient=tk.HORIZONTAL, command=self.port_tree.xview)
        self.port_tree.configure(yscrollcommand=port_scroll_y.set, xscrollcommand=port_scroll_x.set)

        self.port_tree.grid(row=0, column=0, sticky="nsew")
        port_scroll_y.grid(row=0, column=1, sticky="ns")
        port_scroll_x.grid(row=1, column=0, sticky="ew")
        right_frame.rowconfigure(0, weight=1)
        right_frame.columnconfigure(0, weight=1)

        if IS_MACOS:
            note = (
                "※ macOS では通常権限だと自分のプロセス中心の表示になります。"
                " 全プロセスを見る場合は sudo で起動してください。"
                " GUI には brew の python / python-tk（Tk 8.6+）を推奨します。"
            )
        elif IS_LINUX:
            note = (
                "※ Linux では通常権限だと自分のプロセス中心の表示になります。"
                " 全プロセスを見る場合は sudo で起動してください。"
                " ICMP は ping コマンドが必要です。"
            )
        else:
            note = (
                "※ 遅延は TCP接続時間 / ping (ICMP) で測定。"
                " ICMPが遮断されている先は「不通」になる場合があります。"
                " 一部のシステムプロセスは管理者権限が必要な場合があります。"
            )
        footer = ttk.Label(self.root, text=note, padding=(8, 0, 8, 8))
        footer.pack(fill=tk.X)

        self.root.after_idle(lambda: self._init_sash(paned))

    def _init_sash(self, paned: ttk.PanedWindow) -> None:
        try:
            self.root.update_idletasks()
            width = paned.winfo_width()
            if width > 1:
                paned.sashpos(0, max(260, width // 4))
        except tk.TclError:
            pass

    def _get_cached_latency(self, entry: PortEntry) -> str:
        with self._latency_lock:
            cached = self._latency_cache.get(entry.latency_key)
            if cached and (time.time() - cached.measured_at) < LATENCY_CACHE_TTL_SEC:
                return cached.value
        return "-"

    def _set_cached_latency(self, key: str, value: str) -> None:
        with self._latency_lock:
            self._latency_cache[key] = LatencyResult(value=value, measured_at=time.time())

    def refresh_data(self) -> None:
        try:
            self.all_entries = collect_port_entries()
        except psutil.AccessDenied:
            messagebox.showwarning(
                "権限エラー",
                "ネットワーク情報の取得に失敗しました。\n"
                "管理者 / sudo で実行すると、より多くの情報を取得できます。",
            )
            return
        except Exception as exc:
            messagebox.showerror("エラー", f"データ取得に失敗しました:\n{exc}")
            return

        self._rebuild_process_list()
        self.apply_filter()
        count = len(self.all_entries)
        if count == 0:
            tip = (
                "接続が 0 件です。sudo python3 app.py を試してください。"
                if IS_MACOS or IS_LINUX
                else "接続が 0 件です。管理者権限で実行すると増えることがあります。"
            )
            self.status_label.config(text=tip)
        else:
            self.status_label.config(text=f"最終更新: {self._now_text()}  |  {count} 件")
        if self.measure_on_refresh.get():
            self.measure_latencies()

    def measure_latencies(self) -> None:
        if self._measuring:
            return

        targets = self._filtered_entries()
        measurable = [
            e
            for e in targets
            if is_measurable_host(e.remote_addr)
            or e.remote_addr in ("127.0.0.1", "::1", "localhost")
        ]
        unique_keys: dict[str, PortEntry] = {}
        for entry in measurable:
            unique_keys.setdefault(entry.latency_key, entry)

        if not unique_keys:
            self.status_label.config(text="遅延測定対象の接続がありません")
            return

        self._measuring = True
        self.measure_btn.config(state=tk.DISABLED)
        self.status_label.config(text=f"遅延測定中... 0/{len(unique_keys)}")

        for key in unique_keys:
            self._update_row_latency_by_key(key, "測定中...")

        def worker() -> None:
            done = 0
            try:
                with ThreadPoolExecutor(max_workers=self.LATENCY_WORKERS) as executor:
                    futures = {
                        executor.submit(measure_entry_latency, entry): key
                        for key, entry in unique_keys.items()
                    }
                    for future in as_completed(futures):
                        key = futures[future]
                        try:
                            value = future.result()
                        except Exception:
                            value = "エラー"
                        self._set_cached_latency(key, value)
                        done += 1
                        self.root.after(0, lambda d=done, t=len(unique_keys): self._on_latency_progress(d, t))
            finally:
                self.root.after(0, self._finish_latency_measure)

        threading.Thread(target=worker, daemon=True).start()

    def _on_latency_progress(self, done: int, total: int) -> None:
        self.status_label.config(text=f"遅延測定中... {done}/{total}")
        self.apply_filter()

    def _finish_latency_measure(self) -> None:
        self._measuring = False
        self.measure_btn.config(state=tk.NORMAL)
        self.apply_filter()
        shown = len(self._filtered_entries())
        self.status_label.config(text=f"遅延測定完了  |  表示: {shown} 件  |  {self._now_text()}")

    def _filtered_entries(self) -> list[PortEntry]:
        query = self.search_var.get().strip().lower()
        selected = self.process_tree.selection()
        selected_pid: Optional[int] = None

        if selected and selected[0] != "__all__":
            try:
                selected_pid = int(selected[0].split(":")[0])
            except ValueError:
                selected_pid = None

        result: list[PortEntry] = []
        for entry in self.all_entries:
            if selected_pid is not None and entry.pid != selected_pid:
                continue
            if query and query not in entry.process_name.lower():
                continue
            result.append(entry)
        return result

    def _row_iid(self, entry: PortEntry) -> str:
        return f"port-{entry.uid}"

    def _update_row_latency_by_key(self, latency_key: str, latency: str) -> None:
        for iid, entry in self._row_entries.items():
            if entry.latency_key != latency_key:
                continue
            if not self.port_tree.exists(iid):
                continue
            values = list(self.port_tree.item(iid, "values"))
            if len(values) >= 7:
                values[6] = latency
                self.port_tree.item(iid, values=values)

    def _now_text(self) -> str:
        from datetime import datetime

        return datetime.now().strftime("%H:%M:%S")

    def _rebuild_process_list(self) -> None:
        previous = self.process_tree.selection()
        for item in self.process_tree.get_children():
            if item != "__all__":
                self.process_tree.delete(item)

        proc_ports: dict[tuple[int, str], int] = {}
        for entry in self.all_entries:
            key = (entry.pid, entry.process_name)
            proc_ports[key] = proc_ports.get(key, 0) + 1

        for (pid, name), count in sorted(proc_ports.items(), key=lambda x: x[0][1].lower()):
            iid = f"{pid}:{name}"
            self.process_tree.insert("", tk.END, iid=iid, values=(name, pid, count))

        if previous and self.process_tree.exists(previous[0]):
            self.process_tree.selection_set(previous[0])
        else:
            self.process_tree.selection_set("__all__")

    def apply_filter(self) -> None:
        for item in self.port_tree.get_children():
            self.port_tree.delete(item)
        self._row_entries = {}

        shown = 0
        for entry in self._filtered_entries():
            local = f"{entry.local_addr}:{entry.local_port}" if entry.local_port else entry.local_addr
            remote = (
                f"{entry.remote_addr}:{entry.remote_port}"
                if entry.remote_port
                else (entry.remote_addr if entry.remote_addr != "-" else "-")
            )
            latency = self._get_cached_latency(entry)
            iid = self._row_iid(entry)
            self._row_entries[iid] = entry

            self.port_tree.insert(
                "",
                tk.END,
                iid=iid,
                values=(
                    entry.pid,
                    entry.process_name,
                    entry.protocol,
                    local,
                    remote,
                    entry.status,
                    latency,
                ),
            )
            shown += 1

        query = self.search_var.get().strip().lower()
        base = f"表示: {shown} 件"
        if query:
            base += f"  (検索: {query})"
        if not self._measuring:
            self.status_label.config(text=f"{base}  |  最終更新: {self._now_text()}")

    def toggle_auto_refresh(self) -> None:
        if self.auto_refresh.get():
            self._schedule_refresh()
        elif self._refresh_job:
            self.root.after_cancel(self._refresh_job)
            self._refresh_job = None

    def _schedule_refresh(self) -> None:
        if not self.auto_refresh.get():
            return
        self.refresh_data()
        self._refresh_job = self.root.after(self.REFRESH_INTERVAL_MS, self._schedule_refresh)


def main() -> None:
    if sys.platform not in ("win32", "darwin", "linux"):
        print(f"未検証の OS です: {sys.platform}")
        print("Windows / macOS 向けに開発されていますが、起動は試行します。")

    if IS_MACOS and float(tk.TkVersion) < 8.6:
        print(
            "警告: Tk "
            f"{tk.TkVersion} を使用中です。"
            " GUI が空表示になる場合は次を実行してください:\n"
            "  brew install python python-tk\n"
            "  ./run.sh"
        )

    root = tk.Tk()
    PortMonitorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
