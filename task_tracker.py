import json
import os
from datetime import datetime

TASK_FILE = "tasks.json"

def load_tasks():
    if os.path.exists(TASK_FILE):
        with open(TASK_FILE, "r") as f:
            return json.load(f)
    return {
        "todo": [],
        "in_progress": [],
        "done": [
            "Create MASTERPLAN.md, feature_list.md, task_tracker.py, dependencies.txt",
            "Create SQLite database for Download History",
            "Build History UI tab in main.py",
            "Implement Audio (MP3) extraction feature",
            "Update core_engine.py for True Pause/Resume",
            "Add Batch/Playlist download support",
            "Implement System Tray and Notifications",
            "Add Settings panel for user preferences"
        ],
        "deferred_to_future": [
            "Install FFmpeg and ensure it is working",
            "Add Dark/Light theme toggle"
        ]
    }

def save_tasks(tasks):
    with open(TASK_FILE, "w") as f:
        json.dump(tasks, f, indent=4)

def show_tasks():
    tasks = load_tasks()
    print("\\n" + "="*40)
    print("🚀 POWERFUL DOWNLOADER TASK TRACKER 🚀")
    print("="*40)
    
    print("\\n🔴 TODO (Baki Kaj):")
    if not tasks["todo"]:
        print("  - None")
    for i, task in enumerate(tasks["todo"]):
        print(f"  [{i+1}] {task}")
        
    print("\\n🟡 IN PROGRESS (Kaj Cholche):")
    if not tasks["in_progress"]:
        print("  - None")
    for i, task in enumerate(tasks["in_progress"]):
        print(f"  [{i+1}] {task}")
        
    print("\\n🟢 DONE (Kaj Shesh):")
    if not tasks["done"]:
        print("  - None")
    for i, task in enumerate(tasks["done"]):
        print(f"  [{i+1}] {task}")
        
    print("\\n🟣 DEFERRED (Vobisshoter Jonno):")
    if "deferred_to_future" not in tasks or not tasks["deferred_to_future"]:
        print("  - None")
    else:
        for i, task in enumerate(tasks["deferred_to_future"]):
            print(f"  [{i+1}] {task}")
            
    print("\\n" + "="*40 + "\\n")

if __name__ == "__main__":
    show_tasks()
    print("Ei script-ti run kore apni jekono shomoy project-er obostha dekhte parben!")
