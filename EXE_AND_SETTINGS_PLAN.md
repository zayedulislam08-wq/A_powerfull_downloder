# App Finalization & EXE Deployment Plan (অ্যাপ ফাইনাল এবং EXE করার প্ল্যান)

## ১. Background Run Control (সেটিংসে ব্যাকগ্রাউন্ড রান কন্ট্রোল)
বর্তমানে অ্যাপটিতে "Minimize to System Tray" অপশন আছে, তবে এটিকে আরও স্পেসিফিক এবং ইউজার-ফ্রেন্ডলি করা হবে।
*   **Update Toggle Name:** সেটিংসের টেক্সট পরিবর্তন করে "Keep running in background when window is closed" করা হবে, যাতে ইউজার সহজেই বুঝতে পারে।
*   **Run on Startup (New):** সেটিংসে নতুন একটি অপশন যোগ করা হবে "Start with Windows (in Background)"। এটি অন থাকলে পিসি অন হওয়ার সাথে সাথেই অ্যাপটি ব্যাকগ্রাউন্ডে চালু হয়ে থাকবে।

## ২. Additional Settings to Add (সেটিংসে আরও যা যা যোগ করা হবে)
ভবিষ্যতে অ্যাপটিকে আরও প্রফেশনাল করার জন্য সেটিংসে নিচের ফিচারগুলো যুক্ত করার প্ল্যান:
*   **Theme / Appearance:** Dark Mode এবং Light Mode টগল করার অপশন।
*   **Speed Limiter:** ডাউনলোড স্পিড লিমিট করার অপশন (যেমন: Max 2 MB/s), যাতে ডাউনলোডের সময় ইন্টারনেট স্লো না হয়ে যায়।
*   **Default Video Preferences:** ডিফল্ট ফরম্যাট (MP4/MKV) এবং ডিফল্ট রেজোলিউশন (যেমন: Always 1080p) সেট করে রাখার অপশন।
*   **Auto-Retry on Fail:** ইন্টারনেট কানেকশন চলে গেলে বা ডাউনলোড ফেইল হলে স্বয়ংক্রিয়ভাবে কতবার রিট্রাই করবে তার অপশন।
*   **Proxy Settings:** ব্লকড ওয়েবসাইট থেকে ডাউনলোড করার জন্য Custom HTTP/HTTPS Proxy সেট করার অপশন।
*   **History Management:** অ্যাপ বন্ধ করার সময় অটোমেটিক ডাউনলোড হিস্ট্রি ক্লিয়ার করার অপশন।

## ৩. EXE Packaging & Installer Preparation (অ্যাপটিকে .exe ইনস্টলার হিসেবে তৈরি করার ধাপ)
পাইথন স্ক্রিপ্টকে একটি প্রফেশনাল উইন্ডোজ সফটওয়্যার (Installable .exe) বানানোর জন্য আমরা নিচের ধাপগুলো অনুসরণ করব:

### Step 3.1: Bundle with PyInstaller (স্ট্যান্ডঅ্যালোন EXE তৈরি)
*   **PyInstaller** ব্যবহার করে `main.py`, `core_engine.py` এবং সমস্ত ডিপেন্ডেন্সি (PyQt6, yt-dlp) একসাথে প্যাকেজ করা হবে।
*   **Command:** `pyinstaller --noconfirm --onedir --windowed --icon=app_icon.ico --name="PowerfulDownloader" main.py`
    *   `--windowed`: এটি দিলে সফটওয়্যার চালুর সময় পেছনে কালো টার্মিনাল/CMD ওপেন হবে না।
    *   `--icon`: অ্যাপের জন্য একটি সুন্দর আইকন সেট করা হবে।

### Step 3.2: Include FFmpeg (ভিডিও এবং অডিও মার্জ করার টুল)
*   যেহেতু YouTube থেকে High Quality ভিডিও এবং অডিও আলাদা ডাউনলোড হয়ে একসাথে মার্জ হয়, তাই `ffmpeg.exe` সফটওয়্যারটি অ্যাপের সাথে বিল্ট-ইন দিয়ে দেওয়া হবে, যাতে ইউজারের পিসিতে আলাদাভাবে ইন্সটল করতে না হয়।

### Step 3.3: Create Setup Installer with Inno Setup (ইন্সটলার তৈরি)
*   শুধুমাত্র ফাইল না দিয়ে, প্রফেশনাল সফটওয়্যারের মতো `Next > Next > Install` সেটআপ ফাইল বানানোর জন্য **Inno Setup** ব্যবহার করা হবে।
*   **Inno Setup যা যা করবে:**
    *   সফটওয়্যারটি `C:\Program Files\Powerful Downloader` ফোল্ডারে ইন্সটল করবে।
    *   ডেস্কটপে শর্টকাট (Desktop Icon) তৈরি করবে।
    *   স্টার্ট মেনুতে আইকন অ্যাড করবে।
    *   পিসি থেকে অ্যাপটি ডিলিট করার জন্য Uninstaller তৈরি করবে।

## ৪. Next Steps (আমাদের পরবর্তী কাজ)
1. **আইকন তৈরি:** অ্যাপের জন্য একটি প্রফেশনাল `.ico` ফাইল তৈরি করা বা ডাউনলোড করা।
2. **সেটিংস আপডেট:** `main.py` ফাইলে নতুন সেটিংস অপশনগুলো কোড করা।
3. **কোড বিল্ড:** PyInstaller দিয়ে অ্যাপটি `.exe` ফাইলে কনভার্ট করা।
4. **ইন্সটলার তৈরি:** Inno Setup দিয়ে ফাইনাল `Setup.exe` ফাইল রিলিজ করা।
