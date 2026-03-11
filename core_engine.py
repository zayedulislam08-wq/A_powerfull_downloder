import os
import time
import requests
import concurrent.futures
import threading
import re
from urllib.parse import urlparse, unquote

class FastDownloader:
    def __init__(self, url, num_connections=8, save_path=".", progress_callback=None, finished_callback=None, error_callback=None, speed_limit_bytes=0, proxy=None):
        self.url = url
        self.num_connections = num_connections
        self.save_path = save_path
        self.file_size = 0
        self.file_name = self._get_file_name()
        self.support_resume = False
        self.progress_callback = progress_callback
        self.finished_callback = finished_callback
        self.error_callback = error_callback
        self.downloaded_bytes = 0
        self._cancel = False
        # Speed limit in bytes/sec (0 = unlimited)
        self.speed_limit_bytes = speed_limit_bytes
        self._speed_window_start = time.time()
        self._speed_window_bytes = 0
        # Proxy dict for requests
        self.proxies = {"http": proxy, "https": proxy} if proxy else None
        self._lock = threading.Lock()
        
    def cancel(self):
        self._cancel = True

    def _get_file_name(self):
        parsed_url = urlparse(self.url)
        name = unquote(os.path.basename(parsed_url.path))
        if not name:
            name = "downloaded_file"
        # Sanitize for Windows/Linux filesystems
        name = re.sub(r'[\\/*?:"<>|]', '_', name)
        return os.path.join(self.save_path, name)

    def _get_file_info(self):
        try:
            response = requests.head(self.url, allow_redirects=True, timeout=10, proxies=self.proxies)
            if response.status_code == 200:
                self.file_size = int(response.headers.get('content-length', 0))
                if response.headers.get('accept-ranges') == 'bytes':
                    self.support_resume = True
            return self.file_size
        except Exception as e:
            if self.error_callback:
                self.error_callback(f"Failed to fetch file info: {e}")
            return 0

    def _download_chunk(self, start, end, chunk_index):
        chunk_file = f"{self.file_name}.part{chunk_index}"
        existing_size = os.path.getsize(chunk_file) if os.path.exists(chunk_file) else 0
        new_start = start + existing_size
        
        if new_start > end:
            # Chunk already downloaded fully
            self.downloaded_bytes += existing_size
            if self.progress_callback:
                self.progress_callback(self.downloaded_bytes, self.file_size)
            return chunk_file

        headers = {'Range': f'bytes={new_start}-{end}'}
        mode = "ab" if existing_size > 0 else "wb"
        
        try:
            response = requests.get(self.url, headers=headers, stream=True, timeout=10, proxies=self.proxies)
            
            # Add existing size to total before loop
            with self._lock:
                self.downloaded_bytes += existing_size
                current_bytes = self.downloaded_bytes
            
            if self.progress_callback:
                self.progress_callback(current_bytes, self.file_size)
                
            with open(chunk_file, mode) as f:
                for data in response.iter_content(chunk_size=8192):
                    if self._cancel:
                        break
                    f.write(data)
                    with self._lock:
                        self.downloaded_bytes += len(data)
                        current_bytes = self.downloaded_bytes
                    if self.progress_callback:
                        self.progress_callback(current_bytes, self.file_size)
                    self._throttle(len(data))
            return chunk_file
        except Exception as e:
            if self.error_callback:
                self.error_callback(f"Error in chunk {chunk_index}: {e}")
            return None

    def _throttle(self, bytes_written):
        """Sleep if needed to respect speed_limit_bytes per second."""
        if self.speed_limit_bytes <= 0:
            return
        self._speed_window_bytes += bytes_written
        elapsed = time.time() - self._speed_window_start
        if elapsed > 0:
            current_speed = self._speed_window_bytes / elapsed
            if current_speed > self.speed_limit_bytes:
                sleep_time = (self._speed_window_bytes / self.speed_limit_bytes) - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)
        # Reset window every second
        if time.time() - self._speed_window_start >= 1.0:
            self._speed_window_start = time.time()
            self._speed_window_bytes = 0

    def _merge_chunks(self, chunk_files):
        try:
            with open(self.file_name, "wb") as outfile:
                for chunk_file in chunk_files:
                    if not chunk_file or not os.path.exists(chunk_file):
                        continue
                    with open(chunk_file, "rb") as infile:
                        outfile.write(infile.read())
                    os.remove(chunk_file)
            if self.finished_callback and not self._cancel:
                self.finished_callback(self.file_name)
        except Exception as e:
            if self.error_callback:
                self.error_callback(f"Error merging files: {e}")

    def download(self):
        self._get_file_info()
        self.downloaded_bytes = 0 # reset counter
        
        if self.file_size == 0 or not self.support_resume:
            self._download_single()
            return

        chunk_size = self.file_size // self.num_connections
        futures = []
        chunk_files = []

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.num_connections) as executor:
            for i in range(self.num_connections):
                start = i * chunk_size
                end = start + chunk_size - 1 if i < self.num_connections - 1 else self.file_size - 1
                
                future = executor.submit(self._download_chunk, start, end, i)
                futures.append(future)
                chunk_files.append(f"{self.file_name}.part{i}")

            concurrent.futures.wait(futures)

        if not self._cancel:
            # Check if all chunks are fully downloaded
            all_complete = True
            for i, chunk_file in enumerate(chunk_files):
                if not os.path.exists(chunk_file):
                    all_complete = False
                    break
                    
            if all_complete:
                self._merge_chunks(chunk_files)

    def _download_single(self):
        mode = "ab" if os.path.exists(self.file_name) and self.support_resume else "wb"
        existing_size = os.path.getsize(self.file_name) if os.path.exists(self.file_name) and self.support_resume else 0
        
        headers = {}
        if existing_size > 0:
            headers['Range'] = f'bytes={existing_size}-'
            self.downloaded_bytes = existing_size
            
        try:
            response = requests.get(self.url, headers=headers, stream=True, timeout=10, proxies=self.proxies)
            
            if self.file_size == 0:
                total_size = int(response.headers.get('content-length', 0))
                if total_size > 0:
                    self.file_size = total_size + existing_size
                
            with open(self.file_name, mode) as f:
                for data in response.iter_content(chunk_size=8192):
                    if self._cancel:
                        break
                    f.write(data)
                    with self._lock:
                        self.downloaded_bytes += len(data)
                        current_bytes = self.downloaded_bytes
                    if self.progress_callback:
                        self.progress_callback(current_bytes, self.file_size)
                    self._throttle(len(data))
            if self.finished_callback and not self._cancel:
                self.finished_callback(self.file_name)
        except Exception as e:
            if self.error_callback:
                self.error_callback(f"Error downloading: {e}")
