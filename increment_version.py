import os
import re

SETUP_FILE = "setup_script.iss"

def increment_version():
    if not os.path.exists(SETUP_FILE):
        print(f"Error: {SETUP_FILE} not found.")
        return

    with open(SETUP_FILE, 'r', encoding='utf-8') as f:
        content = f.read()

    # Find current version
    match = re.search(r'^AppVersion=(\d+)\.(\d+)\.(\d+)$', content, re.MULTILINE)
    if not match:
        print("Error: Could not find AppVersion in setup_script.iss.")
        # Fallback to appending it if missing? It should be there.
        return

    major = int(match.group(1))
    minor = int(match.group(2))
    patch = int(match.group(3))

    # Increment patch version
    patch += 1
    new_version_str = f"AppVersion={major}.{minor}.{patch}"

    # Replace in content
    new_content = re.sub(r'^AppVersion=\d+\.\d+\.\d+$', new_version_str, content, flags=re.MULTILINE)

    with open(SETUP_FILE, 'w', encoding='utf-8') as f:
        f.write(new_content)

    print(f"Version incremented to: {major}.{minor}.{patch}")

if __name__ == "__main__":
    increment_version()
